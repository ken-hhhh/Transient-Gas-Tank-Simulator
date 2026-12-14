"""Instrumented equipment elevation and piping diagram for both tank models."""

from html import escape
import json
from pathlib import Path
from string import Template

from receiver_flow import receiver_dimensions


_VIEW = Template(Path(__file__).with_name("rig_view.html").read_text(encoding="utf-8"))
_FLOW_DETAIL = """<figure class="flow-detail">
<img data-flow-detail alt="Axial section of the receiver showing local gas speed and motion">
<figcaption><span>INLET →</span><span>Axial section · physical aspect ratio</span><span>→ OUTLET</span></figcaption>
<div class="speed-key" aria-label="Modeled mean gas speed in meters per second"><b>Mean speed · m/s</b><div><i></i><div><span>0</span><span>0.03</span><span>0.3</span><span>3</span><span>30</span><span>300+</span></div></div></div>
</figure>"""


def port_state(inlet, outlet, inlet_open, outlet_open):
    """Actual mass flux in kg/s and mechanical opening as fractions, independently."""
    return dict(in_kg_s=inlet, out_kg_s=outlet, in_open=inlet_open, out_open=outlet_open)


def render_rig(initial, gas, volume, *, cng_field="", flow_frames=None, heater=None,
               outlet_label="Outlet", boundary="", reservoirs=None):
    length, diameter = receiver_dimensions(volume)
    if cng_field:
        from cng_jet import LENGTH_M, CYLINDER_RADIUS_M
        length, diameter = LENGTH_M, 2 * CYLINDER_RADIUS_M
    config = dict(initial=initial, gas=gas, volume_l=volume * 1000,
                  length=length, diameter=diameter, cng=bool(cng_field),
                  outlet=outlet_label, heater=heater, boundary=boundary, reservoirs=reservoirs)
    view_label = "Velocity field" if cng_field else "Flow detail"
    return _VIEW.substitute(
        config=json.dumps(config).replace("<", "\\u003c"), gas=escape(gas),
        capacity=f"{volume * 1000:g} L", outlet=escape(outlet_label),
        flow_frames=json.dumps(flow_frames or []), field=cng_field or _FLOW_DETAIL,
        field_button=f'<button type="button" data-view="velocity">{view_label}</button>',
    )
