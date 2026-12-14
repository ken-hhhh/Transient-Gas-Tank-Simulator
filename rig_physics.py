"""Boundary model for a rigid receiver fed by a constant-pressure reservoir."""

from dataclasses import dataclass
from math import pi, sqrt

BORE_M = 0.006
DISCHARGE_COEFFICIENT = 0.72


def orifice_flow(upstream, downstream, temperature, gas_constant, gamma, opening):
    """Forward kg/s through a check-isolated valve. Pressures in kPa, R in kJ/kg/K."""
    if opening == 0 or upstream - downstream <= upstream * 1e-12:
        return 0.0
    critical = (2 / (gamma + 1)) ** (gamma / (gamma - 1))
    ratio = max(downstream / upstream, critical)
    flux_factor = 2 * gamma / (gamma - 1) * ratio ** (2 / gamma) * (1 - ratio ** ((gamma - 1) / gamma))
    area = opening * pi * BORE_M**2 / 4
    return DISCHARGE_COEFFICIENT * area * upstream * 1000 * sqrt(flux_factor / (gas_constant * 1000 * temperature))


@dataclass(frozen=True)
class ValveBank:
    supply_kpa: float
    exhaust_kpa: float
    inlet_opening: float
    outlet_opening: float

    def rates(self, pressure, temperature, inlet_temperature, gas_constant, gamma):
        inlet = orifice_flow(self.supply_kpa, pressure, inlet_temperature, gas_constant, gamma, self.inlet_opening)
        outlet = orifice_flow(pressure, self.exhaust_kpa, temperature, gas_constant, gamma, self.outlet_opening)
        return inlet, outlet
