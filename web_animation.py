"""Responsive tank display with Plotly for the vessel and HTML for its instruments."""

import json
from itertools import accumulate
from receiver_flow import receiver_frames, display_indices
from rig_view import render_rig, port_state
from html import escape

import plotly.graph_objects as go
from tank_instruments import INSTRUMENT_STYLE, render_instrument


def _history_chart(times, pressures, temperatures, indices):
    x = [times[i] for i in indices]
    p = [pressures[i] for i in indices]
    t = [temperatures[i] for i in indices]

    def traces(count):
        return [
            go.Scatter(name=label, x=x[:count], y=values[:count], yaxis=axis,
                       mode="lines+markers" if count == 1 else "lines",
                       marker=dict(size=4), line=dict(color=color, width=2.4))
            for label, values, axis, color in (
                ("Pressure", p, "y", "#79e4ca"), ("Temperature", t, "y2", "#ffc48a"))
        ]

    def axis(values, unit, color):
        low, high = min(values), max(values)
        margin = max((high-low)*0.1, abs(low)*0.015, 1.0)
        return dict(title=unit, range=[low-margin, high+margin], fixedrange=True,
                    color=color, gridcolor="#2c3f4c")

    fig = go.Figure(data=traces(1))
    fig.update_layout(
        height=192, margin=dict(t=12, b=41, l=58, r=62),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#adbeca",size=11), showlegend=False, hovermode="x unified",
        xaxis=dict(title="Simulation time (s)", range=[x[0], x[-1] if x[-1] > x[0] else x[0]+1], fixedrange=True, gridcolor="#263b47"),
        yaxis=axis(p, "Pressure (kPa)", "#79e4ca"),
        yaxis2=dict(**axis(t, "Temperature (K)", "#ffc48a"), overlaying="y", side="right", showgrid=False),
    )
    fig.frames = [go.Frame(name=str(i), data=traces(n+1), traces=[0,1]) for n,i in enumerate(indices)]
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
    .tank-strip {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));border-block:1px solid #344650;background:#132630;}
    .tank-strip div {padding:9px 12px;border-inline-end:1px solid #314650}
    .tank-strip dt {font-size:12px}
    .tank-strip dd {font:600 clamp(15px,2vw,23px) ui-monospace,Consolas,monospace}
    .tank-instrument {max-width:520px;width:100%}
    .tank-head h2 {font-size:20px;letter-spacing:-.035em}
    @media(max-width:540px){.tank-strip{grid-template-columns:repeat(2,minmax(0,1fr))}}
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
                        autoplay=False, run_id=None, instrument=None, volume=0.1,
                        port_history=None, valves=None, start_time=0.0, flow_frames=None):
    """Build a tank view whose readings and playback controls can reflow independently."""
    times, masses, energies, temperatures, pressures = histories
    final_index = len(times) - 1
    indices = display_indices(times)
    elapsed = times[-1] - times[0]
    has_score = score_at_frame is not None and mission_duration is not None
    heat_rate = 0.0 if heater_power is None else heater_power
    rates = port_history if port_history is not None else [(m_in, m_out)] * len(times)
    def transferred(side):
        return list(accumulate((rates[j][side] * (times[j+1] - times[j])
                                for j in range(final_index)), initial=0.0))
    supplied, discharged = transferred(0), transferred(1)
    dial_max = max(1, max(pressures), valves.supply_kpa if valves else pressures[0]) * 1.05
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
        inlet, outlet = rates[i]
        power_in = inlet * cp * inlet_temperature
        power_out = outlet * cp * temperatures[i]
        frame = dict(
            frame=str(i), flow_index=frame_number, time=f"{start_time + t:.2f} s",
            **port_state(inlet, outlet, valves.inlet_opening if valves else float(inlet > 0),
                         valves.outlet_opening if valves else float(outlet > 0 and outlet_label != "Outlet leak")),
            standby=preview, dial_fraction=pressures[i]/dial_max,
            power_in=f"{power_in:.3f} kW", net_flow=f"{inlet-outlet:+.4f} kg/s",
            pressure=f"{pressures[i]:.2f} kPa",
            temperature=f"{temperatures[i]:.2f} K",
            mass=f"{masses[i]:.4f} kg",
            energy=f"{energies[i]:.2f} kJ",
            supplied=f"{supplied[i] * 1000:.1f} g",
            discharged=f"{discharged[i] * 1000:.1f} g",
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
    boundary = (f"Supply {valves.supply_kpa:g} kPa abs. Discharge {valves.exhaust_kpa:g} kPa abs. "
                "Flow follows the pressure difference across the valve." if valves else
                "The submitted mass flow is prescribed for this run.")
    reservoirs = (f"{valves.supply_kpa:g} kPa abs", f"{valves.exhaust_kpa:g} kPa abs") if valves else None
    if flow_frames is None:
        flow_frames, _ = receiver_frames(times, masses, rates, volume, indices)
    rig = render_rig(initial, gas, volume, heater=heater_power, outlet_label=outlet_label,
                     boundary=boundary, reservoirs=reservoirs,
                     flow_frames=flow_frames)

    score_panel = ""
    if has_score:
        score_panel = (
            f'<div class="tank-score" data-status="{initial["status"]}">'
            f'<span class="muted" data-reading="score_label">{initial["score_label"]}</span>'
            f'<strong data-reading="score">{initial["score"]}</strong>'
            f'<span class="muted" data-reading="score_note">{initial["score_note"]}</span></div>'
        )

    playback, script = playback_controls(readings, start_time + elapsed, autoplay, playback_seconds=elapsed)

    plot = ""
    if final_index:
        fig = _history_chart([start_time + t for t in times], pressures, temperatures, indices)
        plot = fig.to_html(full_html=False, auto_play=False, post_script=script,
                           div_id=f"trends-{run_id}", config={"responsive": True, "displayModeBar": False})

    mass_balance = (
        metric("Net flow", "net_flow")
        + metric("Gas supplied", "supplied") + metric("Gas discharged", "discharged")
        + metric("Change in gas mass", "mass_change")
    )
    energy_balance = (
        metric("Heat input", value=f"{heat_rate:.3f} kW")
        + metric("Enthalpy in", "power_in")
        + metric("Enthalpy out", "power_out") + metric("Net energy rate", "net_power")
        + metric("Change in internal energy", "energy_change")
    )
    phase = "Ready" if preview else f"Interval {start_time:g}–{start_time+elapsed:g} s"
    return f"""{TANK_DISPLAY_STYLE}{INSTRUMENT_STYLE if instrument else ""}
    <article class="tank-display">
        <header class="tank-head">
            <div><h2>Receiver test bench</h2><p class="muted">{escape(gas)} · {phase}</p></div>
            {score_panel}
        </header>
        {rig}
        <dl class="tank-state-values tank-strip" aria-label="Tank readings">{tank_state}</dl>
        {instrument_markup}
        {playback}
        {plot}
        <details class="tank-balances">
            <summary>Mass and energy balances for this interval</summary>
            <div class="balance-columns">
                <section><h3>Mass balance</h3><dl>{mass_balance}</dl></section>
                <section><h3>Energy balance</h3><dl>{energy_balance}</dl></section>
            </div>
        </details>
    </article>
    {_IFRAME_SIZE_SCRIPT}
    """
