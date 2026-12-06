"""Streamlit controls and a field viewer for the compressed natural gas fill."""

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from cng_solver import (
    GRID_SIZE, INLET_RADIUS, INITIAL_PRESSURE, INITIAL_TEMPERATURE, TANK_LENGTH,
    TANK_RADIUS, simulate_cng_tank, tank_radius_at,
)
from web_animation import TANK_DISPLAY_STYLE, playback_controls


NVIDIA_REFERENCE = "https://docs.nvidia.com/physicsnemo/26.08/physicsnemo/examples/cfd/transient_conjugate_heat_transfer_tank_fill/README.html"
NIST_REFERENCE = "https://webbook.nist.gov/cgi/cbook.cgi?Name=methane&cTG=on"
FIELDS = {
    "Velocity magnitude": ("speed", "m/s", 0.0, 1.0),
    "Absolute pressure": ("pressure", "kPa", INITIAL_PRESSURE / 1000, 1.0),
    "Temperature": ("temperature", "K", INITIAL_TEMPERATURE, 1.0),
}


def wireframe():
    """Draw the tank and inlet around the numerical slice."""
    xs, ys, zs = [], [], []

    def add_line(x, y, z):
        xs.extend([*x, None])
        ys.extend([*y, None])
        zs.extend([*z, None])

    tank_x = np.linspace(0, TANK_LENGTH, 80)
    radii = tank_radius_at(tank_x)
    angles = np.linspace(0, 2 * np.pi, 65)
    for azimuth in np.arange(0, 2 * np.pi, np.pi / 4):
        add_line(tank_x, radii * np.cos(azimuth), radii * np.sin(azimuth))
    for station in (0.0, 0.23, TANK_LENGTH / 2, TANK_LENGTH - 0.23, TANK_LENGTH):
        radius = tank_radius_at(station)
        add_line(np.full_like(angles, station), radius * np.cos(angles), radius * np.sin(angles))
    for station in (-0.12, 0.0):
        add_line(np.full_like(angles, station),
                 INLET_RADIUS * np.cos(angles), INLET_RADIUS * np.sin(angles))
    for azimuth in np.arange(0, 2 * np.pi, np.pi / 2):
        add_line([-0.12, 0.0], [INLET_RADIUS * np.cos(azimuth)] * 2,
                 [INLET_RADIUS * np.sin(azimuth)] * 2)

    return go.Scatter3d(
        x=xs, y=ys, z=zs, mode="lines",
        line=dict(color="#739db7", width=3), opacity=0.58, hoverinfo="skip",
        showlegend=False,
    )


def field_figure(run, field_name):
    field, units, baseline, padding = FIELDS[field_name]
    values = [getattr(frame, field).T.astype(np.float32) for frame in run.frames]
    lower = min(baseline, *(float(np.nanmin(data)) for data in values))
    upper = max(lower + padding, *(float(np.nanmax(data)) for data in values))
    x, y = np.meshgrid(run.x_m, run.y_m)
    plane = np.where(np.isfinite(values[0]), 0.0, np.nan)
    section = go.Surface(
        x=x, y=y, z=plane, surfacecolor=values[0], colorscale="Turbo",
        cmin=lower, cmax=upper,
        colorbar=dict(title=units, len=0.74, thickness=13, outlinewidth=0),
        lighting=dict(ambient=1.0, diffuse=0.0, specular=0.0),
        hovertemplate=(
            "x %{x:.2f} m<br>y %{y:.2f} m<br>"
            + field_name + " %{surfacecolor:.2f} " + units + "<extra></extra>"
        ),
    )
    figure = go.Figure(data=[section, wireframe()])
    figure.update_layout(
        autosize=True, margin=dict(l=0, r=0, t=0, b=0),
        paper_bgcolor="rgba(0,0,0,0)", font=dict(color="#d6e6f0", size=12),
        scene=dict(
            bgcolor="rgba(0,0,0,0)", aspectmode="data",
            xaxis=dict(visible=False, range=[-0.17, TANK_LENGTH + 0.05]),
            yaxis=dict(visible=False, range=[-TANK_RADIUS, TANK_RADIUS]),
            zaxis=dict(visible=False, range=[-TANK_RADIUS, TANK_RADIUS]),
            camera=dict(eye=dict(x=-0.85, y=-1.48, z=1.12)),
            annotations=[dict(x=-0.11, y=0, z=0.09, text="Inlet", showarrow=False)],
            uirevision="tank-camera",
        ),
    )
    if len(values) > 1:
        figure.frames = [
            go.Frame(name=str(i), traces=[0], data=[go.Surface(surfacecolor=data)])
            for i, data in enumerate(values)
        ]
    return figure


def create_cng_display(run, *, field_name, autoplay, run_id):
    readings = [
        dict(frame=str(i), time=f"{1000 * frame.time_s:.2f} ms",
             speed=f"{np.nanmax(frame.speed):.1f} m/s",
             pressure=f"{np.nanmax(frame.pressure):.1f} kPa",
             mass=f"{1000 * frame.inlet_mass_kg:.2f} g")
        for i, frame in enumerate(run.frames)
    ]
    elapsed_ms = 1000 * run.frames[-1].time_s
    controls, script = playback_controls(
        readings, elapsed_ms, autoplay, time_unit="ms", playback_seconds=5.2,
    )
    chart = field_figure(run, field_name).to_html(
        full_html=False, auto_play=False, post_script=script, default_height="100%",
        div_id=f"cng-tank-{run_id}", config={"responsive": True, "displayModeBar": False},
    )
    initial = readings[0]
    metrics = "".join(
        f'<div><dt>{label}</dt><dd data-reading="{key}">{initial[key]}</dd></div>'
        for key, label in (("speed", "Peak slice speed"), ("pressure", "Peak slice pressure"),
                           ("mass", "Net mass through inlet"))
    )
    return f"""{TANK_DISPLAY_STYLE}
    <style>
        .cng-metrics {{
            display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
            gap: 10px 14px; padding: 11px 13px; background: #102333; border-radius: 8px;
        }}
        .cng-metrics dt {{ font-size: 12px; }}
        .cng-metrics dd {{ font-size: 16px; font-weight: 650; }}
        .cng-plot {{ height: clamp(255px, 46vw, 390px); }}
    </style>
    <article class="tank-display">
        <header class="tank-head"><h2>{field_name}</h2><p class="muted">Center slice</p></header>
        <dl class="cng-metrics" aria-label="Tank readings">{metrics}</dl>
        <div class="cng-plot" aria-label="Rotatable CFD cutaway">{chart}</div>
        {controls}
    </article>
    """


def show_cng_tank():
    with st.sidebar.form("cng_tank_parameters"):
        st.header("CNG tank controls")
        pressure_kpa = st.slider("Reservoir pressure [kPa absolute]", 100, 220, 165, 5)
        temperature_k = st.slider("Reservoir temperature [K]", 270, 340, 290, 5)
        duration_ms = st.slider("Simulation duration [ms]", 2, 12, 8)
        run_clicked = st.form_submit_button("Run CFD Simulation", type="primary")

    if run_clicked:
        with st.spinner("Solving the methane flow…"):
            run = simulate_cng_tank(
                inlet_pressure_kpa=pressure_kpa, inlet_temperature_k=temperature_k,
                duration_ms=duration_ms,
            )
        st.session_state.simulation_id += 1
        st.session_state.cng_result = (st.session_state.simulation_id, run)
    result = st.session_state.get("cng_result")
    field = st.sidebar.selectbox("Display field", list(FIELDS), key="cng_field")
    if result:
        run_id, run = result
    else:
        run_id, run = "preview", simulate_cng_tank(
            inlet_pressure_kpa=100, inlet_temperature_k=300, duration_ms=0,
        )

    display_key = (run_id, field)
    autoplay = result is not None and display_key != st.session_state.get("cng_display_key")
    st.session_state.cng_display_key = display_key
    st.subheader("Compressed Natural Gas CFD")
    st.caption("Transient methane fill. Drag to rotate the cutaway.")
    st.iframe(
        create_cng_display(run, field_name=field, autoplay=autoplay, run_id=run_id),
        alt="Compressed natural gas CFD cutaway and simulation timeline",
    )

    with st.expander("How the CFD model works"):
        mesh = " × ".join(str(count) for count in GRID_SIZE)
        st.write(
            f"The tank starts at {INITIAL_PRESSURE / 1000:g} kPa absolute and "
            f"{INITIAL_TEMPERATURE:g} K. A pressure reservoir feeds a {TANK_LENGTH:g} m "
            "rounded tank through one inlet. The solver represents natural gas as ideal "
            "methane with a constant heat-capacity ratio."
        )
        st.write(
            f"A {mesh} Cartesian mesh advances the three-dimensional compressible Euler "
            "equations with Rusanov fluxes and an adaptive time step. The tank walls are "
            "adiabatic. The cross-section shows the center plane of the numerical solution. "
            "Playback slows the first few milliseconds so the flow is visible."
        )
        st.markdown(f"[NVIDIA tank-filling reference]({NVIDIA_REFERENCE}) · "
                    f"[Methane properties in the NIST Chemistry WebBook]({NIST_REFERENCE})")
