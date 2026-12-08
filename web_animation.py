"""Responsive tank display with Plotly for the vessel and HTML for its instruments."""

import json
import math
import random
from html import escape

import plotly.graph_objects as go
from tank_instruments import INSTRUMENT_STYLE, render_instrument


def _draw_heater(fig, active):
    # The heater is mounted against the outside of the tank, between the feet.
    rim = "#bd7c38" if active else "#657e90"
    element = "#ffbc60" if active else "#7793a5"
    fig.add_shape(
        name="Heater housing",
        type="path",
        path="M 4.40,1.25 L 7.60,1.25 L 7.60,0.72 L 7.38,0.53 "
             "L 4.62,0.53 L 4.40,0.72 Z",
        fillcolor="#442b1b" if active else "#152938",
        line=dict(color=rim, width=2),
    )
    fig.add_shape(
        name="Heating element",
        type="path",
        path="M 4.71,0.89 L 4.98,0.89 L 5.17,1.01 L 5.36,0.77 L 5.55,1.01 "
             "L 5.74,0.77 L 5.93,1.01 L 6.12,0.77 L 6.31,1.01 L 6.50,0.77 "
             "L 6.69,1.01 L 6.88,0.89 L 7.29,0.89",
        line=dict(color=element, width=2),
    )


def _heat_flow(time, power):
    x, y = [], []
    for column, center in enumerate((5.10, 6.00, 6.90)):
        rise = (time * (0.65 + 0.28 * power) + column * 0.26) % 1
        height = 1.38 + 0.93 * rise
        x.extend((center - 0.16, center, center + 0.16, None))
        y.extend((height, height + 0.15, height, None))
    return go.Scatter(name="Heat into the tank", x=x, y=y, mode="lines", hoverinfo="skip",
                      line=dict(color="#ffbc60", width=2))


def _tank_figure(time_history, mass_history, temperature_history, m_in, m_out,
                 indices, heater_power):
    max_mass = max(mass_history)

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

    for x, rate in ((1.17, m_in), (10.83, m_out)):
        if rate == 0:
            fig.add_annotation(x=x, y=3, text="<b>X</b>", showarrow=False,
                               font=dict(color="#fda4af", size=17))

    if heater_power is not None:
        _draw_heater(fig, active=heater_power > 0)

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
        layers = [gas, pipe_trace(m_in, 0.48, 2.68, "#69e5ee", t),
                  pipe_trace(m_out, 9.32, 11.52, "#ffb16b", t)]
        if heater_power:
            layers.append(_heat_flow(t, heater_power))
        return layers

    fig.add_traces(traces(0))
    fig.update_layout(
        autosize=True, margin=dict(t=4, b=4, l=4, r=4, pad=0),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        showlegend=False,
        xaxis=dict(range=[0, 12], visible=False, fixedrange=True, constrain="domain"),
        yaxis=dict(range=[0.15, 5.15], visible=False, fixedrange=True,
                   scaleanchor="x", constrain="domain"),
    )
    if len(indices) > 1:
        trace_indices = list(range(len(fig.data)))
        fig.frames = [go.Frame(name=str(i), data=traces(i), traces=trace_indices) for i in indices]
    return fig


TANK_DISPLAY_STYLE = """
<style>
    :root { color-scheme: dark; }
    * { box-sizing: border-box; }
    body { margin: 0; }
    .tank-display {
        background: #0a1824;
        border: 1px solid #284253;
        border-radius: 12px;
        color: #edf5fa;
        display: grid;
        font: 14px/1.4 system-ui, sans-serif;
        gap: 12px;
        padding: 15px 17px;
    }
    .tank-display h2 { font-size: 17px; line-height: 1.25; margin: 0; }
    .tank-display p, .tank-display dl, .tank-display dd { margin: 0; }
    .tank-display dt, .tank-display .muted { color: #adc3d1; }
    .tank-display dd, .tank-display strong { font-variant-numeric: tabular-nums; }
    .tank-head {
        align-items: center;
        display: flex;
        flex-wrap: wrap;
        gap: 8px 24px;
        justify-content: space-between;
    }
    .tank-score { display: flex; flex-wrap: wrap; gap: 4px 10px; align-items: baseline; }
    .tank-score strong { color: #8eecce; font-size: 18px; }
    .tank-score[data-status="failed"] strong { color: #fda4af; }
    .tank-main {
        display: grid;
        grid-template-columns: minmax(185px, .8fr) minmax(0, 2fr);
        grid-template-areas: "state vessel";
        gap: 12px;
    }
    .tank-state {
        grid-area: state;
        align-content: center;
        background: #102333;
        border-radius: 8px;
        display: grid;
        gap: 10px 12px;
        padding: 13px;
    }
    .tank-state-values {
        display: grid;
        gap: 10px 12px;
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .tank-state dt, .tank-ports dt { font-size: 12px; }
    .tank-state dd {
        font-size: clamp(14px, 2.2vw, 18px);
        font-weight: 650;
        overflow-wrap: anywhere;
    }
    .tank-vessel { grid-area: vessel; min-width: 0; }
    .tank-ports {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(85px, 1fr));
        gap: 5px 10px;
        text-align: center;
    }
    .tank-ports dd { font-weight: 650; overflow-wrap: anywhere; }
    .tank-ports .inlet dd { color: #69e5ee; }
    .tank-ports .outlet dd { color: #ffb16b; }
    .tank-ports .heater dd { color: #adc3d1; }
    .tank-ports .heater-active dd { color: #ffbc60; }
    .tank-plot { height: clamp(130px, 24vw, 180px); }
    .tank-playback {
        align-items: center;
        border-top: 1px solid #284253;
        display: grid;
        grid-template-columns: auto minmax(0, 1fr);
        gap: 10px 16px;
        padding-top: 10px;
    }
    .tank-buttons { display: flex; gap: 6px; }
    .tank-buttons button {
        background: #163449;
        border: 1px solid #43647a;
        border-radius: 5px;
        color: #edf5fa;
        cursor: pointer;
        font: inherit;
        min-height: 36px;
        min-width: 68px;
        padding: 4px 8px;
    }
    .tank-buttons button:enabled:hover { background: #244b64; }
    .tank-buttons button:disabled { color: #9bb2c1; background: #102333; cursor: default; }
    .tank-display :focus-visible { outline: 2px solid #69e5ee; outline-offset: 3px; }
    .tank-time { display: flex; flex-wrap: wrap; gap: 2px 10px; justify-content: space-between; }
    .tank-playback input { accent-color: #69e5ee; display: block; margin: 4px 0; width: 100%; }
    .tank-balances { border-top: 1px solid #284253; padding-top: 8px; }
    .tank-balances summary { cursor: pointer; width: fit-content; }
    .balance-columns { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; margin-top: 10px; }
    .balance-columns h3 { font: inherit; font-weight: 650; margin: 0 0 5px; }
    .balance-columns dl div {
        display: flex;
        flex-wrap: wrap;
        justify-content: space-between;
        gap: 2px 10px;
        padding: 3px 0;
    }
    @media (max-width: 535px) {
        .tank-display { gap: 10px; padding: 12px; }
        .tank-main { grid-template-columns: minmax(0, 1fr); grid-template-areas: "vessel" "state"; }
        .tank-state { padding: 10px 12px; }
        .tank-playback, .balance-columns { grid-template-columns: minmax(0, 1fr); }
    }
</style>
"""


_IFRAME_SIZE_SCRIPT = """
<script>
(() => {
    const panel = document.querySelector(".tank-display");
    if (!panel || window.parent === window || window.origin === "null") return;

    function reportPanelSize() {
        const bounds = panel.getBoundingClientRect();
        window.parent.postMessage({
            type: "streamlit:iframe:setSize",
            width: Math.ceil(bounds.width),
            height: Math.ceil(bounds.height),
        }, window.origin);
    }

    // Streamlit's iframe measures the full document, which can keep the old
    // height when the balances close. Measure just the tank panel instead.
    const observer = new ResizeObserver(() => requestAnimationFrame(reportPanelSize));
    observer.observe(panel);
})();
</script>
"""


_PLAYBACK_SCRIPT = """
function bindTankPlayback() {
    const graph = document.getElementById("{plot_id}");
    const panel = graph.closest(".tank-display");
    const timeline = panel.querySelector("input[type=range]");
    const playButton = panel.querySelector('[data-control="play"]');
    const pauseButton = panel.querySelector('[data-control="pause"]');
    const score = panel.querySelector(".tank-score");
    const instrument = panel.querySelector(".tank-instrument");
    const frameIndices = new Map(frameReadings.map((reading, index) => [reading.frame, index]));
    const fields = [...panel.querySelectorAll("[data-reading]")];
    let activeFrame = 0;
    let playbackRequest = 0;

    function showFrame(index) {
        activeFrame = index;
        const reading = frameReadings[index];
        timeline.value = index;
        timeline.setAttribute("aria-valuetext", reading.time);
        for (const field of fields) {
            field.textContent = reading[field.dataset.reading];
        }
        if (score) score.dataset.status = reading.status;
        panel.dispatchEvent(new CustomEvent("tank-frame-change", {detail: reading}));
        if (instrument) {
            instrument.dataset.state = reading.instrument_state;
            instrument.style.setProperty("--meter-level", reading.instrument_percent + "%");
            instrument.style.setProperty("--meter-angle", reading.instrument_angle + "deg");
            instrument.style.setProperty("--meter-fraction", reading.instrument_fraction);
        }
    }

    function setPlaying(playing) {
        playButton.disabled = playing;
        panel.dispatchEvent(new CustomEvent("tank-play-state", {detail: playing}));
        pauseButton.disabled = !playing;
        playButton.textContent = !playing && activeFrame === frameReadings.length - 1 ? "Replay" : "Play";
    }

    function animate(frameNames, delay) {
        return Plotly.animate(graph, frameNames, {
            mode: "immediate", transition: {duration: 0},
            frame: {duration: delay, redraw: true}
        });
    }

    function play() {
        const request = ++playbackRequest;
        const start = activeFrame === frameReadings.length - 1 ? 0 : activeFrame;
        setPlaying(true);
        animate(frameReadings.slice(start).map(reading => reading.frame), frameDuration)
            .catch(() => {})
            .finally(() => { if (request === playbackRequest) setPlaying(false); });
    }

    graph.on("plotly_animatingframe", event => {
        const index = frameIndices.get(event.name);
        if (index !== undefined) showFrame(index);
    });
    playButton.addEventListener("click", play);
    pauseButton.addEventListener("click", () => {
        ++playbackRequest;
        setPlaying(false);
        animate([null], 0).catch(() => {});
    });
    timeline.addEventListener("input", () => {
        ++playbackRequest;
        const index = Number(timeline.value);
        showFrame(index);
        setPlaying(false);
        animate([frameReadings[index].frame], 0).catch(() => {});
    });
    if (autoplay) play();
}

// Plotly can finish drawing before the browser has parsed the controls below it.
if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bindTankPlayback, {once: true});
} else {
    bindTankPlayback();
}
"""


def playback_controls(readings, elapsed, autoplay, *, time_unit="s", playback_seconds=None):
    """Build a timeline for the figure and readouts tied to its frames."""
    if len(readings) <= 1:
        return "", None
    initial = readings[0]
    duration = elapsed if playback_seconds is None else playback_seconds
    frame_ms = max(35, min(200, round(1000 * duration / (len(readings) - 1))))
    playback = f"""
    <div class="tank-playback">
        <div class="tank-buttons">
            <button type="button" data-control="play">Play</button>
            <button type="button" data-control="pause" disabled>Pause</button>
        </div>
        <div>
            <div class="tank-time">
                <label for="tank-timeline">Simulation time</label>
                <strong><span data-reading="time">{initial["time"]}</span> / {elapsed:.2f} {time_unit}</strong>
            </div>
            <input id="tank-timeline" type="range" min="0" max="{len(readings) - 1}"
                   step="1" value="0" aria-valuetext="{initial["time"]}">
        </div>
    </div>
    """
    # Give the chart and the readouts the same named frames, including after a seek.
    frame_payload = json.dumps(readings).replace("<", "\\u003c")
    script = (f"const frameReadings = {frame_payload};\n"
              f"const frameDuration = {frame_ms};\n"
              f"const autoplay = {json.dumps(autoplay)};\n" + _PLAYBACK_SCRIPT)
    return playback, script


def create_tank_display(histories, gas, m_in, m_out, cp, inlet_temperature, *,
                        heater_power=None, outlet_label="Outlet", preview=False,
                        mission_duration=None, score_at_frame=None, mission_passed=None,
                        autoplay=False, run_id=None, instrument=None):
    """Build a tank view whose readings and playback controls can reflow independently."""
    times, masses, energies, temperatures, pressures = histories
    final_index = len(times) - 1
    stride = max(1, math.ceil(final_index / 90))
    indices = list(range(0, final_index, stride)) + [final_index]
    elapsed = times[-1] - times[0]
    has_score = score_at_frame is not None and mission_duration is not None
    heat_rate = 0.0 if heater_power is None else heater_power
    power_in = m_in * cp * inlet_temperature
    instrument_markup = ""
    instrument_readings = []
    if instrument:
        states = {"pressure": pressures, "temperature": temperatures, "energy": energies}
        if instrument.kind == "gas":
            readings_for_meter = [m_in * (times[i] - times[0]) * 1000 for i in indices]
        else:
            readings_for_meter = [states[instrument.kind][i] for i in indices]
        instrument_markup, instrument_readings = render_instrument(instrument, readings_for_meter)

    readings = []
    for frame_number, i in enumerate(indices):
        t = times[i] - times[0]
        power_out = m_out * cp * temperatures[i]
        frame = dict(
            frame=str(i), time=f"{t:.2f} s",
            pressure=f"{pressures[i]:.2f} kPa",
            temperature=f"{temperatures[i]:.2f} K",
            mass=f"{masses[i]:.4f} kg",
            energy=f"{energies[i]:.2f} kJ",
            supplied=f"{m_in * t * 1000:.1f} g",
            discharged=f"{m_out * t * 1000:.1f} g",
            mass_change=f"{masses[i] - masses[0]:+.4f} kg",
            power_out=f"{power_out:.3f} kW",
            net_power=f"{heat_rate + power_in - power_out:+.3f} kW",
            energy_change=f"{energies[i] - energies[0]:+.3f} kJ",
        )
        if instrument_readings:
            frame.update(instrument_readings[frame_number])
        if has_score:
            final = i == final_index
            remaining = max(0.0, mission_duration - t)
            frame.update(
                score=f"{score_at_frame(i):.1f} / 100",
                score_label="Final score" if final else "Live score",
                score_note=("Passed" if mission_passed else "Failed") if final else f"{remaining:.2f} s left",
                status=("passed" if mission_passed else "failed") if final else "running",
            )
        readings.append(frame)

    initial = readings[0]

    def metric(label, key=None, value=None, css_class=""):
        binding = f' data-reading="{key}"' if key else ""
        shown = initial[key] if key else value
        return f'<div class="{css_class}"><dt>{escape(label)}</dt><dd{binding}>{escape(shown)}</dd></div>'

    tank_state = "".join(
        metric(label, key) for label, key in (
            ("Pressure", "pressure"), ("Temperature", "temperature"),
            ("Gas mass", "mass"), ("Internal energy", "energy"),
        )
    )
    ports = metric("Inlet", value=f"{m_in:.4f} kg/s", css_class="inlet")
    ports += metric(outlet_label, value=f"{m_out:.4f} kg/s", css_class="outlet")
    diagram_label = "Cutaway of the tank and its pipes"
    if heater_power is not None:
        heater_class = "heater heater-active" if heat_rate > 0 else "heater"
        ports += metric("Heater", value=f"{heat_rate:.2f} kW", css_class=heater_class)
        diagram_label = "Cutaway of the tank, its pipes, and the external heater"

    score_panel = ""
    if has_score:
        score_panel = (
            f'<div class="tank-score" data-status="{initial["status"]}">'
            f'<span class="muted" data-reading="score_label">{initial["score_label"]}</span>'
            f'<strong data-reading="score">{initial["score"]}</strong>'
            f'<span class="muted" data-reading="score_note">{initial["score_note"]}</span></div>'
        )

    playback, script = playback_controls(readings, elapsed, autoplay)

    fig = _tank_figure(times, masses, temperatures, m_in, m_out, indices, heater_power)
    # A new submission gets a fresh chart, even when the inputs are identical.
    chart_id = "tank-preview" if run_id is None else f"tank-run-{run_id}"
    plot = fig.to_html(full_html=False, auto_play=False, post_script=script,
                       div_id=chart_id,
                       default_height="100%", config={"responsive": True, "staticPlot": True})

    mass_balance = (
        metric("Net flow", value=f"{m_in - m_out:+.4f} kg/s")
        + metric("Gas supplied", "supplied") + metric("Gas discharged", "discharged")
        + metric("Change in gas mass", "mass_change")
    )
    energy_balance = (
        metric("Heat input", value=f"{heat_rate:.3f} kW")
        + metric("Enthalpy in", value=f"{power_in:.3f} kW")
        + metric("Enthalpy out", "power_out") + metric("Net energy rate", "net_power")
        + metric("Change in internal energy", "energy_change")
    )
    heading = "Ready to run" if preview else "Tank playback"
    subtitle = f"{escape(gas)} · Flow starts on launch" if preview else escape(gas)
    return f"""{TANK_DISPLAY_STYLE}{INSTRUMENT_STYLE if instrument else ""}
    <article class="tank-display">
        <header class="tank-head">
            <div><h2>{heading}</h2><p class="muted">{subtitle}</p></div>
            {score_panel}
        </header>
        <div class="tank-main">
            <div class="tank-state">
                <dl class="tank-state-values" aria-label="Tank readings">{tank_state}</dl>
                {instrument_markup}
            </div>
            <div class="tank-vessel">
                <dl class="tank-ports" aria-label="Inlet, outlet, and heater rates">{ports}</dl>
                <div class="tank-plot" role="img" aria-label="{diagram_label}">{plot}</div>
            </div>
        </div>
        {playback}
        <details class="tank-balances">
            <summary>Mass and energy balances</summary>
            <div class="balance-columns">
                <section><h3>Mass balance</h3><dl>{mass_balance}</dl></section>
                <section><h3>Energy balance</h3><dl>{energy_balance}</dl></section>
            </div>
        </details>
    </article>
    {_IFRAME_SIZE_SCRIPT}
    """
