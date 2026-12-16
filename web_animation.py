"""Responsive playback for the receiver and CNG filling challenges."""

import json
from html import escape
from itertools import accumulate
from pathlib import Path

from receiver_flow import receiver_frames, display_indices
from rig_view import render_rig, port_state
from tank_instruments import INSTRUMENT_STYLE, render_instrument


def result_charts(histories):
    """Draw the four result plots at screen resolution without starting Matplotlib."""
    times, *series = histories
    plots = []
    step = max(1, len(times) // 400)
    labels = ("Mass (kg)", "Internal energy (kJ)", "Temperature (K)", "Pressure (kPa)")
    for label, values in zip(labels, series):
        lo, hi = min(values), max(values)
        pad = max((hi-lo)*0.08, abs(lo)*0.001, 1e-6)
        lo, hi = lo-pad, hi+pad
        # Include both extremes of each bucket to preserve narrow peaks.
        indices = {0, len(times)-1}
        for i in range(0, len(times), step):
            window = range(i, min(i+step, len(times)))
            indices.update((min(window, key=values.__getitem__), max(window, key=values.__getitem__)))
        end = times[-1] or 1
        points = " ".join(f"{77+336*times[j]/end:.2f},{36+138*(hi-values[j])/(hi-lo):.2f}"
                          for j in sorted(indices))
        ticks = []
        for i in range(5):
            x, y = 77+84*i, 36+34.5*i
            ticks.append(f'<path stroke="currentColor" opacity=".15" d="M77 {y}h336 M{x} 36v138"/>'
                         f'<text x="{x}" y="193" text-anchor="middle">{i*end/4:.3g}</text>'
                         f'<text x="69" y="{y+4}" text-anchor="end">{hi-i*(hi-lo)/4:.5g}</text>')
        plots.append(f'<svg viewBox="0 0 446 226" role="img" aria-label="{label} versus time" '
                     f'style="width:100%;font:12px system-ui;fill:currentColor">'
                     f'<text x="77" y="19" font-size="15" font-weight="600">{label}</text>'
                     f'{"".join(ticks)}<text x="245" y="218" text-anchor="middle">Time (s)</text>'
                     f'<polyline points="{points}" fill="none" stroke="#299f90" stroke-width="2.5"/></svg>')
    return ('<style>body{margin:0;background:#0a1824;color:#d5e7ef}'
            '.tank-display{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;padding:10px}'
            '@media(max-width:680px){.tank-display{grid-template-columns:1fr}}</style>'
            '<div class="tank-display">' + "".join(plots) + "</div>" + _IFRAME_SIZE_SCRIPT)


_TREND_DRIVER = Path(__file__).with_name("tank_trends.js").read_text(encoding="utf-8")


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


def playback_controls(readings, series, autoplay, run_id, *, playback_seconds=None, cng=None):
    """Use one set of samples to drive the cutaway, instruments, and plots."""
    elapsed = series[-1][0]
    duration = min(20, elapsed - series[0][0]) if playback_seconds is None else playback_seconds
    controls = ""
    if len(readings) > 1:
        controls = f"""
        <div class="tank-playback">
            <div class="tank-buttons">
                <button type="button" data-control="play">Play</button>
                <button type="button" data-control="pause" disabled>Pause</button>
            </div>
            <div>
                <div class="tank-time">
                    <label for="tank-timeline">Simulation time</label>
                    <strong><span data-reading="time">{readings[0]["time"]}</span> / {elapsed:.2f} s</strong>
                </div>
                <input id="tank-timeline" type="range" min="0" max="{len(readings)-1}"
                       step="1" value="0" aria-valuetext="{readings[0]["time"]}">
            </div>
        </div>
        """
    payload = json.dumps(dict(frameReadings=readings, series=series, autoplay=autoplay,
                              duration=duration, cng=cng), separators=(",", ":")).replace("<", "\\u003c")
    label = "Pressure, temperature and inlet mass flow" if cng else "Pressure and temperature"
    plot = (f'<canvas id="receiver-trends" data-run="{escape(str(run_id))}" aria-label="{label} over time" '
            f'style="width:100%;height:{290 if cng else 192}px;min-width:0"></canvas>'
            f'<script>(()=>{{const config={payload};\n{_TREND_DRIVER}\n}})();</script>')
    return controls, plot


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

    playback = plot = ""
    if final_index:
        series = [[start_time + times[i], pressures[i], temperatures[i]] for i in indices]
        playback, plot = playback_controls(readings, series, autoplay, run_id)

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
