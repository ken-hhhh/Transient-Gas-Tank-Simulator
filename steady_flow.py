"""Steady, adiabatic, single-stream devices. kPa, K, kg/s, m/s and kJ/kg."""

from dataclasses import dataclass
from math import isfinite, log, sqrt

from CoolProp import AbstractState, CoolProp as CP

from gas_properties import get_gas_properties


DEVICES = ("Turbine", "Nozzle", "Diffuser", "Throttle")


@dataclass(frozen=True)
class Inlet:
    gas: str
    pressure: float
    temperature: float
    mass_flow: float


@dataclass(frozen=True)
class Station:
    pressure: float
    temperature: float
    speed: float
    mach: float
    area_cm2: float


@dataclass(frozen=True)
class DeviceResult:
    outlet_pressure: float
    outlet_temperature: float
    delta_h: float
    delta_s: float
    shaft_power: float = 0.0
    stations: tuple[Station, ...] = ()
    choked: bool = False

    @property
    def delta_ke(self):
        if not self.stations:
            return 0.0
        return (self.stations[-1].speed**2 - self.stations[0].speed**2) / 2000


def real_throttle(inlet, pressure):
    # Keep the inlet enthalpy, then flash the gas at the lower pressure.
    gas = AbstractState("HEOS", inlet.gas)
    gas.update(CP.PT_INPUTS, inlet.pressure * 1000, inlet.temperature)
    h1, s1 = gas.hmass(), gas.smass()
    gas.update(CP.HmassP_INPUTS, h1, pressure * 1000)
    if gas.phase() == CP.iphase_twophase:
        raise ValueError("The outlet would be two-phase. Increase the inlet temperature.")
    return DeviceResult(pressure, gas.T(), (gas.hmass()-h1)/1000, (gas.smass()-s1)/1000)


def duct_stations(inlet, cp, gas_constant, v1, v2, recovery):
    """Size a smooth circular passage for the specified flow at each section.

    Interpolate speed with zero slope at both ends. Energy sets static T.
    In the diffuser, recovery is the fraction of kinetic energy lost that
    would be required for isentropic compression to the same static pressure.
    """
    gamma = cp / (cp - gas_constant)
    for i in range(41):
        x = i / 40
        speed = v1 + (v2 - v1) * x**2 * (3 - 2*x)
        rise = (v1**2 - speed**2) / (2000 * cp)
        temperature = inlet.temperature + rise
        pressure = inlet.pressure * (1 + recovery * rise / inlet.temperature)**(cp / gas_constant)
        density = pressure / (gas_constant * temperature)
        mach = speed / sqrt(gamma * gas_constant * 1000 * temperature)
        area = inlet.mass_flow / (density * speed)
        yield Station(pressure, temperature, speed, mach, area * 1e4)


def solve_device(kind, inlet, *, pressure_ratio=0.5, efficiency=0.85,
                 inlet_mach=None, speed_ratio=0.35, real_gas=False):
    """Pressure ratio is back pressure / inlet static pressure for the nozzle."""
    if kind not in DEVICES:
        raise ValueError("Select a supported device.")
    if not all(isfinite(x) and x > 0 for x in (inlet.temperature, inlet.pressure, inlet.mass_flow)):
        raise ValueError("Use positive, finite inlet pressure, temperature and mass flow.")
    if not 0 < pressure_ratio <= 1 or not 0 < efficiency <= 1:
        raise ValueError("Pressure ratio and efficiency must be greater than zero and at most one.")

    p2 = inlet.pressure * pressure_ratio
    if kind == "Throttle" and real_gas:
        return real_throttle(inlet, p2)

    gas_constant, cp, cv = get_gas_properties(inlet.gas)
    t1 = inlet.temperature
    if kind == "Throttle":
        return DeviceResult(p2, t1, 0.0, -gas_constant * log(pressure_ratio))

    if kind == "Turbine":
        ideal_t2 = t1 * pressure_ratio**(gas_constant / cp)
        t2 = t1 - efficiency * (t1 - ideal_t2)
        delta_h = cp * (t2 - t1)
        delta_s = cp * log(t2/t1) - gas_constant * log(pressure_ratio)
        return DeviceResult(p2, t2, delta_h, delta_s, -inlet.mass_flow * delta_h)

    if inlet_mach is None:
        inlet_mach = 0.15 if kind == "Nozzle" else 0.75
    if not 0 < inlet_mach < 1 or not 0 < speed_ratio <= 1:
        raise ValueError("Use a subsonic inlet and positive exit speed no higher than the diffuser inlet.")

    gamma = cp / cv
    v1 = inlet_mach * sqrt(gamma * gas_constant * 1000 * t1)
    choked = False
    if kind == "Nozzle":
        # Inlet values are static. Calculate the reservoir (stagnation)
        # temperature before limiting the exit to Mach 1 in a converging duct.
        total_t = t1 + v1**2 / (2000 * cp)
        sonic_t = 2 * total_t / (gamma + 1)
        expanded_t = t1 * pressure_ratio**(gas_constant / cp)
        choked = expanded_t <= sonic_t
        v2 = sqrt(v1**2 + 2000 * cp * (t1 - max(sonic_t, expanded_t)))
        recovery = 1.0
    else:
        v2 = v1 * speed_ratio
        recovery = efficiency

    stations = tuple(duct_stations(inlet, cp, gas_constant, v1, v2, recovery))
    outlet = stations[-1]
    delta_h = cp * (outlet.temperature - t1)
    delta_s = cp * log(outlet.temperature / t1) - gas_constant * log(outlet.pressure / inlet.pressure)
    return DeviceResult(outlet.pressure, outlet.temperature, delta_h, delta_s,
                        stations=stations, choked=choked)
