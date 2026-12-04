"""Mission gauges drawn from the same simulated states as the tank."""

from dataclasses import dataclass
import math
from typing import Literal


@dataclass(frozen=True)
class MissionInstrument:
    kind: Literal["pressure", "temperature", "energy", "gas"]
    upper: float
    lower: float | None = None

    @classmethod
    def target_band(cls, kind, target, tolerance):
        return cls(kind, upper=target + tolerance, lower=target - tolerance)


_SCALES = {
    "pressure": ("Pressure gauge", "kPa", 50),
    "temperature": ("Tank thermometer", "K", 25),
    "energy": ("Internal energy", "kJ", 5),
    "gas": ("Inlet gas budget", "g", 10),
}


def _dial(low, high, scale_max):
    arc = "M 16,64 A 52,52 0 0 1 120,64"
    return f"""
        <svg class="tank-dial" viewBox="0 0 136 78" aria-hidden="true">
            <path d="{arc}" fill="none" stroke="#345165" stroke-width="6"/>
            <path d="{arc}" fill="none" stroke="#4fc4a1" stroke-width="6" pathLength="100"
                  stroke-dasharray="{high - low:.4f} 100" stroke-dashoffset="{-low:.4f}"/>
            <line class="tank-needle" x1="68" y1="20" x2="68" y2="64"
                  stroke="currentColor" stroke-width="2.5" stroke-linecap="round"/>
            <circle cx="68" cy="64" r="4" fill="currentColor"/>
            <text x="16" y="76">0</text>
            <text x="120" y="76" text-anchor="end">{scale_max:g}</text>
        </svg>
    """


def _thermometer(scale_min, scale_max, limit):
    limit_y = 61 - 52 * limit / 100
    return f"""
        <svg class="tank-thermo" viewBox="0 0 90 78" aria-hidden="true">
            <rect x="23" y="5" width="15" height="59" rx="7.5"
                  fill="#173346" stroke="#547488" stroke-width="1.5"/>
            <rect class="tank-mercury" x="27" y="9" width="7" height="52"
                  rx="3" fill="currentColor"/>
            <circle cx="30.5" cy="65" r="9" fill="currentColor"/>
            <path d="M 21,{limit_y:.2f} H 44" stroke="#fbbf64" stroke-width="1.5"/>
            <text x="47" y="12">{scale_max:g}</text>
            <text x="47" y="72">{scale_min:g}</text>
        </svg>
    """


def _bar(scale_max, low, high, target_band):
    target_style = (f'left:{low:.4f}%; width:{high - low:.4f}%'
                    if target_band else f'left:{high:.4f}%; width:2px')
    return f"""
        <div class="tank-bar" aria-hidden="true">
            <div class="tank-bar-track">
                <div class="tank-bar-fill"></div>
                <div class="tank-bar-target" style="{target_style}"></div>
            </div>
            <div class="tank-bar-scale"><span>0</span><span>{scale_max:g}</span></div>
        </div>
    """


def render_instrument(instrument, values):
    """Return the visible instrument and its readouts at each animation frame."""
    title, unit, step = _SCALES[instrument.kind]
    limits = [instrument.upper, *values]
    scale_min = math.floor(min(250.0, *values) / step) * step if instrument.kind == "temperature" else 0
    scale_max = math.ceil((max(limits) + step * 0.2) / step) * step

    def percent(value):
        return 100.0 * min(1.0, max(0.0, (value - scale_min) / (scale_max - scale_min)))

    target_band = instrument.lower is not None
    low = percent(instrument.lower) if target_band else 0.0
    high = percent(instrument.upper)
    if instrument.kind == "pressure":
        graphic = _dial(low, high, scale_max)
    elif instrument.kind == "temperature":
        graphic = _thermometer(scale_min, scale_max, high)
    else:
        graphic = _bar(scale_max, low, high, target_band)

    if target_band:
        target = f"Target {instrument.lower:g}–{instrument.upper:g} {unit}"
    elif instrument.kind == "gas":
        target = f"Budget {instrument.upper:g} {unit}"
    else:
        target = f"Limit {instrument.upper:g} {unit}"

    readings = []
    precision = 1 if instrument.kind == "gas" else 2
    for value in values:
        position = percent(value)
        if value > instrument.upper + 1e-8:
            state, status = "above", "Over budget" if instrument.kind == "gas" else (
                "Above target" if target_band else "Above limit"
            )
        elif target_band and value < instrument.lower - 1e-8:
            state, status = "below", "Below target"
        else:
            state, status = "within", "In target band" if target_band else (
                "Within budget" if instrument.kind == "gas" else "Within limit"
            )
        readings.append(dict(
            instrument_value=f"{value:.{precision}f} {unit}",
            instrument_status=status,
            instrument_state=state,
            instrument_fraction=round(position / 100.0, 6),
            instrument_percent=round(position, 4),
            instrument_angle=round(1.8 * position - 90, 4),
        ))

    initial = readings[0]
    markup = f"""
        <section class="tank-instrument" aria-label="{title}" data-state="{initial['instrument_state']}"
                 style="--meter-level:{initial['instrument_percent']}%;
                        --meter-angle:{initial['instrument_angle']}deg;
                        --meter-fraction:{initial['instrument_fraction']}">
            <div class="instrument-heading">
                <span>{title}</span><strong data-reading="instrument_value">{initial['instrument_value']}</strong>
            </div>
            {graphic}
            <div class="instrument-foot">
                <span>{target}</span><span data-reading="instrument_status">{initial['instrument_status']}</span>
            </div>
        </section>
    """
    return markup, readings


INSTRUMENT_STYLE = """
<style>
    .tank-instrument {
        --meter-color: #74d7e6;
        border-top: 1px solid #2c495b;
        color: var(--meter-color);
        min-width: 0;
        padding-top: 8px;
    }
    .tank-instrument[data-state="within"] { --meter-color: #8eecce; }
    .tank-instrument[data-state="above"] { --meter-color: #ffb16b; }
    .instrument-heading, .instrument-foot {
        align-items: baseline;
        display: flex;
        flex-wrap: wrap;
        justify-content: space-between;
        gap: 2px 6px;
    }
    .instrument-heading span { color: #edf5fa; font-weight: 600; }
    .instrument-foot { color: #adc3d1; font-size: 11px; }
    .instrument-foot [data-reading="instrument_status"] { color: var(--meter-color); }
    .tank-dial, .tank-thermo { display: block; height: 60px; margin: 1px auto; }
    .tank-dial text, .tank-thermo text { font-size: 10px; fill: #adc3d1; }
    .tank-needle { transform-origin: 68px 64px; transform: rotate(var(--meter-angle)); }
    .tank-mercury { transform-origin: 30.5px 61px; transform: scaleY(var(--meter-fraction)); }
    .tank-bar { padding: 9px 0 2px; }
    .tank-bar-track { height: 10px; position: relative; background: #2c495b; border-radius: 4px; }
    .tank-bar-fill { height: 100%; width: var(--meter-level); background: currentColor; border-radius: 4px; }
    .tank-bar-target { position: absolute; inset-block: -3px; border: 1px solid #f7dc93; border-radius: 2px; }
    .tank-bar-scale { display: flex; justify-content: space-between; color: #adc3d1; font-size: 10px; }
</style>
"""
