"""Display the two thermodynamic states and an animated axial cutaway."""

from html import escape
import json
from math import sqrt
from pathlib import Path
from string import Template


_ASSETS = Path(__file__).parent


def _duct(stations):
    # Plot the computed radius at each station using a common radial scale.
    scale = 78 / sqrt(max(s.area_cm2 for s in stations))
    spacing = 720 / (len(stations) - 1)
    profile = [(90 + i*spacing, scale * sqrt(s.area_cm2), s.speed) for i, s in enumerate(stations)]
    profile = [(10, *profile[0][1:]), *profile, (890, *profile[-1][1:])]
    upper = " ".join(f"{x},{150-r:.2f}" for x, r, _ in profile)
    lower = " ".join(f"{x},{150+r:.2f}" for x, r, _ in reversed(profile))
    shape = f"M{upper} L{lower}Z"
    walls = []
    for sign in (-1, 1):
        inside = " ".join(f"{x},{150+sign*r:.2f}" for x, r, _ in profile)
        outside = " ".join(f"{x},{150+sign*(r+15):.2f}" for x, r, _ in reversed(profile))
        walls.append(f'<path d="M{inside} L{outside}Z" fill="url(#metal)" stroke="#a6c0c9"/>')
    for x, radius, _ in (profile[1], profile[-2]):
        for sign in (-1, 1):
            y = 150 + sign * (radius + 11)
            walls.append(f'<use href="#flange" x="{x}" y="{y:.2f}"/>')
    return shape, "".join(walls), profile


def _cutaway(kind, result):
    if result.stations:
        return _duct(result.stations)
    if kind == "Turbine":
        # Hub and blade rows are drawn on top of the annular flow passage.
        return ("M10 106H175C330 106 475 62 668 62H890V238H668C475 238 330 194 175 194H10Z",
                '<use href="#turbine"/>', [(10,44,1), (175,44,1), (350,56,1),
                                          (530,80,1), (668,88,1), (890,88,1)])
    # The browser adjusts the gate and streamline profile together on each click.
    return ("M10 138H890V246H10Z",
            (_ASSETS / "throttle.svg").read_text(encoding="utf-8"), [])


def _output(value):
    # Small mass flows can produce only a few watts.
    return f"{value:,.2f}" if value >= 1 else f"{value:.4f}"


def _outcome(kind, inlet, result, options):
    if kind == "Turbine":
        return ("Shaft power", _output(result.shaft_power), "kW",
                f"Each kilogram delivers {-result.delta_h:.2f} kJ. "
                "Double the mass flow at these settings to double the power.")
    if kind == "Nozzle":
        v2 = result.stations[-1].speed
        if result.choked:
            note = (f"Choked at Mach 1. The back pressure is {inlet.pressure * options['pressure_ratio']:.2f} kPa. "
                    "Lowering it further leaves the exit speed and pressure at their sonic limits.")
        else:
            note = "The gas expands and accelerates. Lower the back pressure to approach Mach 1 at the exit."
        return ("Exit speed", f"{v2:,.1f}", "m/s", note)
    if kind == "Diffuser":
        return ("Pressure rise", f"{result.outlet_pressure - inlet.pressure:,.2f}", "kPa",
                "The expanding passage slows subsonic gas. Static pressure and temperature rise as kinetic energy falls.")
    change = result.outlet_temperature - inlet.temperature
    if options["real_gas"]:
        note = "The gas keeps its enthalpy through the restriction. CoolProp calculates how its temperature responds to the pressure drop."
    else:
        note = "Ideal-gas enthalpy depends only on temperature. The pressure drops at constant temperature. Select Real gas to compare."
    return "Temperature change", f"{change:+.3f}", "K", note


def _state(pressure, temperature, station):
    rows = [("Pressure · abs", f"{pressure:,.2f}", "kPa"), ("Temperature", f"{temperature:,.2f}", "K")]
    if station:
        rows.extend([("Speed", f"{station.speed:,.1f}", "m/s"), ("Mach", f"{station.mach:.2f}", "")])
    return "".join(f'<div><dt>{label}</dt><dd>{value} <small>{unit}</small></dd></div>'
                   for label, value, unit in rows)


def render_device(kind, inlet, result, options, *, operating_time=10):
    shape, equipment, profile = _cutaway(kind, result)
    title, number, unit, note = _outcome(kind, inlet, result, options)
    total_work = ""
    if kind == "Turbine":
        work_kj = result.shaft_power * operating_time
        total_work = (f'<dl><dt>Total shaft work in {operating_time} s</dt>'
                      f'<dd>{_output(work_kj)} <small>kJ</small></dd></dl>')
    first = result.stations[0] if result.stations else None
    last = result.stations[-1] if result.stations else None
    label = {"Turbine": "Shaft power output", "Throttle": "",
             "Nozzle": "Sonic exit" if result.choked else "Subsonic expansion",
             "Diffuser": "Pressure recovery"}[kind]
    status = f"{inlet.mass_flow:.3f} kg/s · Steady flow"
    controls = flow_reading = ""
    if kind == "Throttle":
        status = '<span id="status">Constant enthalpy</span>'
        flow_reading = ('<dl class="rate"><dt>Mass flow</dt>'
                        '<dd><span id="flow"></span> <small>kg/s</small></dd></dl>')
        controls = (
            '<button type="button" id="less" aria-label="Decrease valve opening by 5%" '
            'title="Close by 5%">−</button>'
            '<button type="button" id="more" aria-label="Increase valve opening by 5%" '
            'title="Open by 5%">+</button>'
        )
        caption = (
            '<div class="adjust"><label for="opening">Valve opening</label>'
            '<input type="range" id="opening" min="0" max="100" step="5" value="50">'
            '<output for="opening" id="percent">50%</output></div>'
        )
    elif first:
        caption = f"Flow area {first.area_cm2:.3g} → {last.area_cm2:.3g} cm² · Motion scaled to local speed"
    else:
        caption = "Illustrative flow path · Motion shown at reduced speed"
    template = Template((_ASSETS / "device_view.html").read_text(encoding="utf-8"))
    return template.substitute(
        kind=escape(kind), gas=escape(inlet.gas), status=status, flow_reading=flow_reading,
        controls=controls, capacity=json.dumps(inlet.mass_flow),
        model="Real gas" if options.get("real_gas") else "Ideal gas",
        shape=shape, equipment=equipment, profile=json.dumps(profile), label=label,
        duct=json.dumps(bool(result.stations)),
        inlet=_state(inlet.pressure, inlet.temperature, first),
        outlet=_state(result.outlet_pressure, result.outlet_temperature, last),
        title=title, number=number, unit=unit, note=note, caption=caption, total_work=total_work,
        delta_h=f"{result.delta_h:+.2f}", delta_ke=f"{result.delta_ke:+.2f}",
        work=f"{result.shaft_power / inlet.mass_flow:.2f}",
        delta_s=f"{max(0., result.delta_s) * 1000:.2f}",
    )
