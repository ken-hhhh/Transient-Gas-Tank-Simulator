"""A single Streamlit view for configuring, watching, and scoring a CNG fill."""

from dataclasses import dataclass
from itertools import accumulate
import json
import math
from pathlib import Path

import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from cng_fill_model import (
    HOLD_SECONDS, MAX_CUTOFF_MPA, PRESSURE_LIMIT_MPA, START_PRESSURE_MPA, START_TEMP_C, VOLUME_M3, SUPPLY_PRESSURE_MPA,
    FillSettings, simulate_cng_fill,
)
from cng_jet import CYLINDER_RADIUS_M, INLET_DIAMETER_M, LENGTH_M, build_field, inlet_speed
from rig_view import render_rig, port_state
from web_animation import TANK_DISPLAY_STYLE, playback_controls


REFERENCE = "https://www.mdpi.com/2076-3417/10/21/7555#sec5-applsci-10-07555"
CUTAWAY = Path(__file__).with_name("cng_cutaway.html").read_text(encoding="utf-8")
JET_REFERENCE = "https://turbulence-online.com/Publications/Papers/HCG94.pdf"
# The pressure event is located numerically, so tolerate up to 10 Pa at the setpoint.
PRESSURE_TOLERANCE_MPA = 1e-5
JET_STATIONS = build_field()
DISPLAY_FIELD = [
    [round(station.radius / CYLINDER_RADIUS_M, 6),
     [round(speed, 6) for speed in station.axial],
     [round(speed, 6) for speed in station.radial]]
    for station in JET_STATIONS
]
THEMES = {
    "Beginner": ("Build pressure", "#63c8ef", ["#275a83", "#4f9aca", "#b0ddf5"]),
    "Intermediate": ("Control temperature", "#ffb479", ["#32576d", "#649db7", "#ffc18b"]),
    "Advanced": ("Balance gas use and pressure", "#bfabff", ["#514785", "#8a7ed4", "#d2c1ff"]),
}


@dataclass(frozen=True)
class Goal:
    field: str
    label: str
    unit: str
    target: float
    points: int

    @property
    def minimum(self):
        return self.field in ("cutoff", "held")

    @property
    def requirement(self):
        return f"{'≥' if self.minimum else '≤'} {self.target:g} {self.unit}"

    def points_for(self, measured):
        passed = measured + 1e-7 >= self.target if self.minimum else measured <= self.target + 1e-7
        return self.points if passed else 0


GOALS = {
    "Beginner": (
        Goal("cutoff", "Pressure at shutoff", "MPa", 20.5, 50),
        Goal("time", "Fill time", "s", 120, 20),
        Goal("peak", "Peak gas temperature", "°C", 41, 30),
    ),
    "Intermediate": (
        Goal("cutoff", "Pressure at shutoff", "MPa", 20.5, 50),
        Goal("peak", "Peak gas temperature", "°C", 35, 30),
        Goal("time", "Fill time", "s", 115, 20),
    ),
    "Advanced": (
        Goal("held", "Pressure after hold", "MPa", 20.2, 45),
        Goal("peak", "Peak gas temperature", "°C", 34, 25),
        Goal("mass", "Gas added", "kg", 10.5, 20),
        Goal("time", "Fill time", "s", 115, 10),
    ),
}


def evaluate_fill(run, level, index=None, peak=None):
    """Use the same scoring thresholds during playback and for the final result."""
    if index is None:
        index = len(run.states) - 1
    current = run.states[index]
    cutoff = run.states[min(index, run.cutoff_index)]
    fill_completed = len(run.states) > 1 and index >= run.cutoff_index
    run_completed = fill_completed and index == len(run.states) - 1
    if peak is None:
        peak = max(state.temperature_c for state in run.states[:min(index, run.cutoff_index) + 1])
    measurements = dict(cutoff=cutoff.pressure_mpa, held=current.pressure_mpa, peak=peak,
                        mass=cutoff.mass_kg - run.states[0].mass_kg, time=cutoff.time_s)
    result = []
    for goal in GOALS[level]:
        value = measurements[goal.field]
        complete = run_completed if goal.field == "held" else fill_completed
        if complete:
            points = goal.points_for(value)
        elif goal.minimum:
            progress = (value - START_PRESSURE_MPA) / (goal.target - START_PRESSURE_MPA)
            points = min(goal.points - 1, round(goal.points * min(1, max(progress, 0))))
        else:
            points = 0
        result.append((goal, value, points))
    return result


def grade_fill(run, level, index=None, peak=None, peak_pressure=None):
    """Report the first relevant unmet constraint using only the elapsed states."""
    if index is None:
        index = len(run.states) - 1
    if peak_pressure is None:
        peak_pressure = max(state.pressure_mpa for state in run.states[:index + 1])
    goals = evaluate_fill(run, level, index, peak)
    points = sum(goal_points for _, _, goal_points in goals)
    if peak_pressure > PRESSURE_LIMIT_MPA + PRESSURE_TOLERANCE_MPA:
        return 0, f"Tank pressure exceeded {PRESSURE_LIMIT_MPA:.2f} MPa", goals

    filling_finished = len(run.states) > 1 and index >= run.cutoff_index
    hold_finished = filling_finished and index == len(run.states) - 1
    for goal, measured, earned in goals:
        complete = hold_finished if goal.field == "held" else filling_finished
        if goal.minimum and complete and not earned:
            return points, f"{goal.label} below {goal.target:g} {goal.unit}", goals
        if not goal.minimum and measured > goal.target + 1e-7:
            return points, f"{goal.label} exceeded {goal.target:g} {goal.unit}", goals
    return points, "", goals


def fill_chart(samples, cutoff, accent):
    times = [state.time_s for state in samples]
    pressures = [state.pressure_mpa for state in samples]
    temperatures = [state.temperature_c for state in samples]
    flow = [state.flow_g_s for state in samples]

    def traces(index):
        return [
            go.Scatter(x=times[:index + 1], y=values[:index + 1], name=label,
                       mode="lines+markers" if index == 0 else mode,
                       line=dict(color=color, width=2.5, shape=shape), marker=dict(size=5))
            for values, label, color, mode, shape in (
                (pressures, "Pressure", accent, "lines", "linear"),
                (temperatures, "Gas temperature", "#f6a362", "lines", "linear"),
                (flow, "Inlet mass flow", "#74d8bd", "lines", "hv"),
            )
        ]

    figure = make_subplots(rows=2, cols=1, shared_xaxes=True,
                           specs=[[{"secondary_y": True}], [{}]],
                           row_heights=[0.63, 0.37], vertical_spacing=0.15)
    for trace, row, secondary in zip(traces(0), (1, 1, 2), (False, True, False)):
        figure.add_trace(trace, row=row, col=1, secondary_y=secondary if row == 1 else None)
    figure.update_layout(
        margin=dict(t=38, l=49, r=45, b=35), height=290,
        legend=dict(orientation="h", x=0, y=1.14, font=dict(size=11)),
        hovermode="x unified", font=dict(color="#cfdfeb", size=11),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    )
    figure.update_xaxes(range=[0, times[-1] or 180], gridcolor="#233849", fixedrange=True)
    figure.update_xaxes(title_text="Simulation time (s)", row=2, col=1)
    figure.update_yaxes(title_text="MPa", range=[0, max(24, max(pressures) + 0.5)],
                        row=1, col=1, secondary_y=False,
                        gridcolor="#233849", fixedrange=True)
    figure.update_yaxes(title_text="°C", range=[min(-10, min(temperatures) - 4),
                                               max(50, max(temperatures) + 5)],
                        row=1, col=1, secondary_y=True, showgrid=False, fixedrange=True)
    figure.update_yaxes(title_text="g/s", range=[0, max(180, max(flow) * 1.05)],
                        row=2, col=1, gridcolor="#233849", fixedrange=True)
    figure.add_hline(y=PRESSURE_LIMIT_MPA, row=1, col=1,
                     line=dict(color="#df8790", width=1, dash="dash"))
    if len(samples) > 1:
        figure.add_vline(x=cutoff, line=dict(color="#718397", width=1, dash="dot"))
        figure.frames = [go.Frame(name=str(i), traces=[0, 1, 2], data=traces(i))
                         for i in range(len(samples))]
    return figure


def cng_display(run, level, autoplay, run_id):
    _, accent, particles = THEMES[level]
    last = len(run.states) - 1
    stride = max(1, math.ceil(last / 78))
    overpressure_index = next(
        (i for i, state in enumerate(run.states)
         if state.pressure_mpa > PRESSURE_LIMIT_MPA + PRESSURE_TOLERANCE_MPA),
        last,
    )
    indices = sorted(set(range(0, last, stride)) | {run.cutoff_index, overpressure_index, last})
    samples = [run.states[index] for index in indices]
    peaks = list(accumulate((state.temperature_c for state in run.states), max))
    pressure_peaks = list(accumulate((state.pressure_mpa for state in run.states), max))
    readings = []
    for i, (index, state) in enumerate(zip(indices, samples)):
        holding = index >= run.cutoff_index
        phase = ("Ready" if not last else "Complete" if index == last else
                 run.stop_cause + " · Holding" if holding else "Filling")
        peak = peaks[min(index, run.cutoff_index)]
        points, warning, _ = grade_fill(run, level, index, peak, pressure_peaks[index])
        readings.append(dict(
            dial_fraction=state.pressure_mpa / 25,
            **port_state(state.flow_g_s / 1000, 0.0, float(state.flow_g_s > 0), 0.0),
            frame=str(i), time=f"{state.time_s:.2f} s", pressure=f"{state.pressure_mpa:.2f} MPa",
            temperature=f"{state.temperature_c:.1f} °C",
            mass=f"{state.mass_kg - run.states[0].mass_kg:.2f} kg", flow=f"{state.flow_g_s:g} g/s",
            points=f"{'Failed · ' if warning else ''}{points} / 100",
            warning=warning, status="failed" if warning else "active",
            phase=phase, density=min(1, state.mass_kg / 12),
            inlet_speed=inlet_speed(state.flow_g_s, state.mass_kg),
            pressure_fraction=state.pressure_mpa / 24,
            temp_fraction=max(0, min(1, (state.temperature_c + 10) / 80)),
        ))
    controls, playback_script = playback_controls(
        readings, run.states[-1].time_s, autoplay, playback_seconds=9,
    )
    chart = fill_chart(samples, run.states[run.cutoff_index].time_s, accent).to_html(
        full_html=False, auto_play=False, post_script=playback_script,
        div_id=f"cng-fill-{run_id}", config={"responsive": True, "displayModeBar": False},
    )
    initial = readings[0]
    scene = json.dumps(dict(
        particles=particles, initial=initial, sections=DISPLAY_FIELD,
        length=LENGTH_M, radius=CYLINDER_RADIUS_M, inletRadius=INLET_DIAMETER_M / 2,
    ), separators=(",", ":"))
    cutaway = CUTAWAY.replace("__CNG_SCENE__", scene)
    rig = render_rig(initial, "Methane", VOLUME_M3, cng_field=cutaway,
                     boundary="The flow controller follows the selected CNG fill schedule.",
                     reservoirs=(f"{SUPPLY_PRESSURE_MPA:g} MPa abs", ""))
    return f"""{TANK_DISPLAY_STYLE}
    <style>
        .cng-display {{ --accent: {accent}; overflow: hidden; }}
        .cng-metric-row {{
            display: grid; gap: 9px; grid-template-columns: repeat(4, minmax(0, 1fr));
            margin: 0; padding: 10px 12px; background: #132535; border-radius: 8px;
        }}
        .cng-metric-row dt {{ font-size: 11px; }}
        .cng-metric-row dd {{ font-size: clamp(13px, 2.6vw, 18px); font-weight: 650; white-space: nowrap; }}
        .cng-progress {{ margin-top: 6px; height: 4px; border-radius: 5px; background: #304556; }}
        .cng-progress i {{ display: block; width: var(--reading); height: 100%;
                           background: var(--accent); border-radius: inherit; }}
        .cng-display .tank-head {{ align-items: start; }}
        .cng-score {{ display: block; text-align: right; font-size: 12px; color: #cadce8; }}
        .cng-score strong {{ display: block; font-size: 20px; color: var(--accent); }}
        .cng-warning {{ display: none; max-width: 16rem; color: #fda4af;
                        align-items: baseline; justify-content: flex-end; gap: 5px; }}
        .cng-score[data-status="failed"] .cng-warning {{ display: inline-flex; }}
        @media (max-width: 430px) {{
            .cng-metric-row {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
        }}
    </style>
    <article class="tank-display cng-display">
        <header class="tank-head">
            <div><h2>CNG filling · {level}</h2><p class="muted" data-reading="phase">{initial["phase"]}</p></div>
            <div class="tank-score cng-score" data-status="{initial["status"]}">
                Engineering points
                <strong data-reading="points">{initial["points"]}</strong>
                <div class="cng-warning">
                    <span aria-hidden="true">⚠</span><span data-reading="warning">{initial["warning"]}</span>
                </div>
            </div>
        </header>
        {rig}
        <dl class="cng-metric-row" aria-label="Tank readings">
            <div><dt>Pressure (absolute)</dt><dd data-reading="pressure">{initial["pressure"]}</dd>
                 <div class="cng-progress"><i data-cng-meter="pressure_fraction" style="--reading:{initial["pressure_fraction"] * 100:.1f}%"></i></div></div>
            <div><dt>Gas temperature</dt><dd data-reading="temperature">{initial["temperature"]}</dd>
                 <div class="cng-progress"><i data-cng-meter="temp_fraction" style="--reading:{initial["temp_fraction"] * 100:.1f}%"></i></div></div>
            <div><dt>Gas added</dt><dd data-reading="mass">{initial["mass"]}</dd></div>
            <div><dt>Inlet mass flow</dt><dd data-reading="flow">{initial["flow"]}</dd></div>
        </dl>
        {controls}
        {chart}
    </article>
    """


def show_cng_fill_challenge():
    level = st.sidebar.radio("Difficulty", list(GOALS), horizontal=True, key="cng_fill_level")
    beginner = level == "Beginner"
    viewer = st.container()
    with st.sidebar:
        st.markdown(f"**{THEMES[level][0]}**")
        for goal in GOALS[level]:
            st.caption(f"{goal.label} {goal.requirement} · {goal.points} pts")
        st.caption(f"Tank pressure limit {PRESSURE_LIMIT_MPA:.2f} MPa absolute")
        with st.form(f"cng_settings_{level}"):
            submitted = st.form_submit_button("Run fill", type="primary", width="stretch")
            flow_help = ("A higher flow fills the tank faster and can raise the peak gas temperature."
                         if beginner else None)
            flow = st.slider("Inlet mass flow [g/s]", 45, 170, 90 if beginner else 110, 5,
                             help=flow_help)
            inlet_temp = 15
            cutoff = PRESSURE_LIMIT_MPA
            budget = 16.0
            staged = False
            if not beginner:
                inlet_temp = st.slider("Supply gas temperature [°C]", -5, 35, 15, 1)
            if level == "Advanced":
                cutoff = st.slider(
                    "Pressure to close inlet [MPa]", 17.0, MAX_CUTOFF_MPA, PRESSURE_LIMIT_MPA, 0.1,
                    help="The replay follows this setting. Crossing the tank pressure limit fails the attempt.",
                )
                budget = st.slider("Gas budget [kg]", 7.0, 16.0, 10.5, 0.1)
                staged = st.checkbox("Reduce flow near cutoff", value=False)

    attempts = st.session_state.setdefault("cng_model_attempts", {})
    if submitted:
        settings = FillSettings(flow, inlet_temp, cutoff, budget, staged)
        run = simulate_cng_fill(settings)
        st.session_state.simulation_id += 1
        attempts[level] = (st.session_state.simulation_id, run)
    if level in attempts:
        run_id, run = attempts[level]
    else:
        run_id, run = "preview", simulate_cng_fill(FillSettings(), preview=True)
    with viewer:
        st.iframe(cng_display(run, level, submitted, run_id),
                  alt="CNG tank animation, engineering points, and response graphs")
        if len(run.states) > 1:
            with st.expander("Attempt results"):
                points, warning, final = grade_fill(run, level)
                outcome = "Failed" if warning else "Passed"
                st.write(f"**{outcome} · {points}/100 points** · {run.stop_cause}")
                if warning:
                    st.warning(warning)
                    if max(state.pressure_mpa for state in run.states) > (
                        PRESSURE_LIMIT_MPA + PRESSURE_TOLERANCE_MPA
                    ):
                        st.caption("The pressure limit overrides the points earned below.")
                for goal, value, earned in final:
                    st.write(f"{goal.label} · {value:.2f} {goal.unit} · target "
                             f"{goal.requirement} · {earned}/{goal.points} pts")
        with st.expander("Tank model and published reference"):
            st.write(
                "The 70 L reference tank starts at 1.0 MPa absolute and −8 °C. "
                "The model integrates gas mass and energy, uses CoolProp for real-methane "
                f"properties, and tracks heat exchange with the wall during filling and a {HOLD_SECONDS:g} s hold."
            )
            st.write(
                "The reference experiment reports an end-of-fill gas temperature near 39 °C. "
                "The simulator uses its own flow settings and estimated heat-transfer coefficients."
            )
            st.write(
                "The cutaway uses a steady round-jet profile for each fill state. "
                f"It assumes a {INLET_DIAMETER_M * 1000:g} mm effective inlet diameter "
                "and uses the tank-average density to estimate inlet speed. "
                "A return flow balances the gas that the jet entrains inside the confined tank. "
                "Arrows indicate the mean circulation direction."
            )
            st.markdown(f"[Round-jet measurements and confinement discussion]({JET_REFERENCE})")
            st.markdown(f"[Published CNG reference case, Section 5]({REFERENCE})")
