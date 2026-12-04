"""Plotly playback for the tank state, pipe flows, and mission score."""

import math
import random
from html import escape

import plotly.graph_objects as go


def create_tank_animation(time_history, mass_history, temperature_history, pressure_history,
                          m_in, m_out, C_p, T_in, energy_history, *, heater_power=None,
                          mission_duration=None, score_at_frame=None, mission_passed=None,
                          outlet_label="Outlet"):
    heat_rate = 0.0 if heater_power is None else heater_power
    max_mass = max(mass_history)
    final_index = len(time_history) - 1
    stride = max(1, math.ceil(final_index / 90))
    indices = list(range(0, final_index, stride)) + [final_index]
    playback_duration = time_history[-1] - time_history[0]
    frame_ms = max(35, min(200, round(1000 * playback_duration / max(1, len(indices) - 1))))

    rng = random.Random(42)
    particles = [(rng.random(), rng.uniform(-0.94, 0.94), rng.uniform(0, 6.28))
                 for _ in range(280)]
    flow_scale = max(0.02, m_in, m_out)

    fig = go.Figure()
    # Steel supports, pipe collars, and the curved cutaway wall.
    for x in (3.45, 8.55):
        fig.add_shape(type="rect", x0=x - 0.26, x1=x + 0.26, y0=0.97, y1=1.86,
                      fillcolor="#516579", line_color="#708499", layer="below")
        fig.add_shape(type="rect", x0=x - 0.55, x1=x + 0.55, y0=0.83, y1=0.99,
                      fillcolor="#31475b", line_color="#708499", layer="below")
    for x0, x1 in ((0.48, 2.65), (9.35, 11.52)):
        fig.add_shape(type="rect", x0=x0, x1=x1, y0=2.68, y1=3.32,
                      fillcolor="#4c667a", line_color="#8da8bc", layer="below")
        fig.add_shape(type="rect", x0=x0, x1=x1, y0=2.79, y1=3.21,
                      fillcolor="#102e40", line_width=0, layer="below")
    for x in (0.88, 2.06, 9.94, 11.12):
        fig.add_shape(type="rect", x0=x - 0.11, x1=x + 0.11, y0=2.57, y1=3.43,
                      fillcolor="#829cb0", line_color="#adc0cf", layer="below")

    shell = ("M 3.89,1.25 L 8.11,1.25 C 9.29,1.25 10.03,2.04 10.03,3 "
             "C 10.03,3.96 9.29,4.75 8.11,4.75 L 3.89,4.75 "
             "C 2.71,4.75 1.97,3.96 1.97,3 C 1.97,2.04 2.71,1.25 3.89,1.25 Z")
    chamber = ("M 3.89,1.52 L 8.11,1.52 C 9.13,1.52 9.76,2.18 9.76,3 "
               "C 9.76,3.82 9.13,4.48 8.11,4.48 L 3.89,4.48 "
               "C 2.87,4.48 2.24,3.82 2.24,3 C 2.24,2.18 2.87,1.52 3.89,1.52 Z")
    fig.add_shape(type="path", path=shell, fillcolor="#526b80",
                  line=dict(color="#96b0c4", width=2), layer="below")
    fig.add_shape(type="path", path=chamber, fillcolor="#0f283a",
                  line=dict(color="#253f54", width=2), layer="below")
    fig.add_shape(type="path",
                  path="M 2.49,4.21 Q 2.93,4.67 3.89,4.67 L 8.11,4.67 Q 9.07,4.67 9.51,4.21",
                  line=dict(color="#c0d6e4", width=2))
    for x in (3.89, 8.11):
        fig.add_shape(type="line", x0=x, x1=x, y0=1.55, y1=4.45,
                      line=dict(color="#34536a", width=1, dash="dot"), layer="below")

    def pipe_label(x, label, rate, color):
        fig.add_annotation(x=x, y=3.72, text=f"<b>{escape(label)}</b><br>"
                           f"{rate:.4f} kg/s", showarrow=False,
                           font=dict(color=color, size=13))
        if rate == 0:
            fig.add_annotation(x=x, y=3, text="<b>X</b>", showarrow=False,
                               font=dict(color="#fda4af", size=17))

    pipe_label(1.17, "Inlet", m_in, "#69e5ee")
    pipe_label(10.83, outlet_label, m_out, "#ffb16b")
    if heater_power is not None:
        heater_color = "#fbbf24" if heat_rate else "#94a3b8"
        fig.add_annotation(x=6, y=0.37, text=f"<b>Heater · {heat_rate:.2f} kW</b>",
                           showarrow=False, font=dict(color=heater_color, size=13))
        if heat_rate > 0:
            fig.add_annotation(x=6, y=1.3, ax=6, ay=0.65, axref="x", ayref="y",
                               showarrow=True, arrowhead=3, arrowcolor=heater_color)

    pipe_annotations = list(fig.layout.annotations)

    def pipe_trace(rate, left, right, color, time):
        # Both streams move left to right. The left pipe enters the vessel and the right exits.
        relative_rate = rate / flow_scale
        count = 0 if rate == 0 else max(3, round(30 * relative_rate ** 0.5))
        phases = [(j / count + time * (0.55 + 2.3 * relative_rate)) % 1 for j in range(count)]
        return go.Scatter(
            x=[left + (right - left) * phase for phase in phases],
            y=[3 + 0.13 * math.sin(j * 2.4) for j in range(count)],
            mode="markers", hoverinfo="skip",
            marker=dict(size=5 if rate else 0, color=color, symbol="triangle-right"),
        )

    def traces(i):
        t = time_history[i]
        count = max(1, round(280 * mass_history[i] / max_mass))
        temperature_color = max(0, min(1, (temperature_history[i] - 260) / 190))
        rgb = (round(76 + 179 * temperature_color), round(196 - 36 * temperature_color),
               round(251 - 159 * temperature_color))
        x, y = [], []
        for lateral, vertical, phase in particles[:count]:
            height_fraction = max(-0.95, min(0.95, vertical + 0.045 * math.sin(phase + t * 3.2)))
            span = 4.18 / 2 + 1.52 * math.sqrt(1 - height_fraction ** 2)
            width_fraction = lateral * 2 - 1 + 0.026 * math.cos(phase + t * 3.5)
            x.append(6 + span * max(-0.98, min(0.98, width_fraction)))
            y.append(3 + 1.37 * height_fraction)
        gas = go.Scatter(
            x=x, y=y, mode="markers", hoverinfo="skip",
            marker=dict(size=3.8, opacity=0.67, color=f"rgb{rgb}"),
        )
        return [gas, pipe_trace(m_in, 0.48, 2.68, "#69e5ee", t),
                pipe_trace(m_out, 9.32, 11.52, "#ffb16b", t)]

    def annotations(i):
        t = time_history[i]
        elapsed = t - time_history[0]
        m = mass_history[i]
        temperature = temperature_history[i]
        energy = energy_history[i]
        h_in = C_p * T_in
        h_out = C_p * temperature
        energy_in = m_in * h_in
        energy_out = m_out * h_out
        content = (
            f"<b>Tank state at {t:.2f} s</b><br>"
            f"Pressure: {pressure_history[i]:.2f} kPa<br>"
            f"Temperature: {temperature:.2f} K<br>"
            f"Gas mass: {m:.4f} kg<br>"
            f"Internal energy: {energy:.2f} kJ<br><br>"
            f"<b>Mass balance</b><br>"
            f"Net flow: {m_in - m_out:+.4f} kg/s<br>"
            f"Gas supplied: {m_in * elapsed * 1000:.1f} g<br>"
            f"Gas discharged: {m_out * elapsed * 1000:.1f} g<br>"
            f"Change in gas mass: {m - mass_history[0]:+.4f} kg<br><br>"
            f"<b>Energy balance</b><br>"
            f"Heat in: {heat_rate:.3f} kW<br>"
            f"Enthalpy in: {energy_in:.3f} kW<br>"
            f"Enthalpy out: {energy_out:.3f} kW<br>"
            f"Net rate: {heat_rate + energy_in - energy_out:+.3f} kW<br>"
            f"Change in internal energy: {energy - energy_history[0]:+.3f} kJ"
        )
        view = [*pipe_annotations, dict(xref="paper", yref="paper", x=0.015, y=0.94,
                                       xanchor="left", yanchor="top", align="left",
                                       showarrow=False, text=content,
                                       font=dict(color="#e6eef5", size=14))]
        if score_at_frame is not None and mission_duration is not None:
            remaining = max(0.0, mission_duration - elapsed)
            label = "Provisional score" if i < final_index else "Final score"
            result = "" if i < final_index else (" · Passed" if mission_passed else " · Failed")
            color = "#8eecce" if i < final_index or mission_passed else "#fda4af"
            view.append(dict(
                xref="paper", yref="paper", x=0.33, y=0.99, xanchor="left", yanchor="top",
                showarrow=False, align="left",
                text=f"<b>{label}: {score_at_frame(i):.1f}/100{result}</b><br>"
                     f"Mission time: {elapsed:.2f} / {mission_duration:g} s · {remaining:.2f} s left",
                font=dict(color=color, size=15),
            ))
        return view

    fig.add_traces(traces(0))
    fig.update_layout(
        height=560, margin=dict(t=28, b=94, l=18, r=18),
        paper_bgcolor="#0a1824", plot_bgcolor="#0a1824",
        showlegend=False, font=dict(color="#dce8f1"),
        xaxis=dict(domain=[0.32, 1.0], range=[0, 12], visible=False, fixedrange=True),
        yaxis=dict(range=[0, 5.4], domain=[0.08, 0.81], visible=False,
                   fixedrange=True, scaleanchor="x", constrain="domain"),
        annotations=annotations(0),
        updatemenus=[dict(
            type="buttons", direction="left", x=0.025, y=-0.05, xanchor="left", yanchor="top",
            bgcolor="#153147", bordercolor="#6e91a9", font=dict(color="#e6eef5"), showactive=False,
            buttons=[
                dict(label="Play", method="animate", args=[None, dict(
                    frame=dict(duration=frame_ms, redraw=True), transition=dict(duration=0),
                    fromcurrent=True, mode="immediate")]),
                dict(label="Pause", method="animate", args=[[None], dict(
                    frame=dict(duration=0, redraw=False), transition=dict(duration=0),
                    mode="immediate")]),
            ],
        )],
        sliders=[dict(
            x=0.32, len=0.67, y=-0.06, active=0, currentvalue=dict(prefix="Simulation time: ", suffix=" s"),
            steps=[dict(label=f"{time_history[i]:.2f}", method="animate",
                        args=[[str(i)], dict(mode="immediate", frame=dict(duration=0, redraw=True),
                                             transition=dict(duration=0))])
                   for i in indices],
        )],
    )
    fig.frames = [
        go.Frame(name=str(i), data=traces(i), traces=[0, 1, 2],
                 layout=go.Layout(annotations=annotations(i)))
        for i in indices
    ]
    return fig

