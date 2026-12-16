"""Transient mass and energy balances for the 70 L CNG challenge tank."""

from dataclasses import dataclass, replace
from math import isfinite

from CoolProp import AbstractState, CoolProp as CP


VOLUME_M3 = 0.070
START_PRESSURE_MPA = 1.0
PRESSURE_LIMIT_MPA = 20.7
MAX_CUTOFF_MPA = 23.0
START_TEMP_C = -8.0
AMBIENT_TEMP_C = 25.0
SUPPLY_PRESSURE_MPA = 40.0
FILL_LIMIT_S = 180.0
HOLD_SECONDS = 25.0

# Effective heat-transfer parameters for the classroom tank and wall model.
GAS_WALL_W_K = 64.0
WALL_AIR_W_K = 10.0
WALL_HEAT_CAPACITY_J_K = 25_200.0


@dataclass(frozen=True)
class FillSettings:
    flow_g_s: float = 110.0
    inlet_temp_c: float = 15.0
    cutoff_mpa: float = PRESSURE_LIMIT_MPA
    gas_budget_kg: float = 16.0
    staged_flow: bool = False


@dataclass(frozen=True)
class FillState:
    time_s: float
    pressure_mpa: float
    temperature_c: float
    mass_kg: float
    energy_j: float
    wall_temp_c: float
    flow_g_s: float
    ambient_heat_j: float


@dataclass(frozen=True)
class FillRun:
    states: tuple[FillState, ...]
    cutoff_index: int
    stop_cause: str
    inlet_enthalpy_j_kg: float


def simulate_cng_fill(settings, *, step_s=0.5, preview=False):
    """Advance a rigid tank using real-methane properties and one wall temperature."""
    bounds = ((settings.flow_g_s, 45, 170), (settings.inlet_temp_c, -5, 35),
              (settings.cutoff_mpa, 17, MAX_CUTOFF_MPA), (settings.gas_budget_kg, 7, 16),
              (step_s, 0.05, 1))
    if not all(isfinite(value) and lower <= value <= upper for value, lower, upper in bounds):
        raise ValueError("Fill settings are outside the operating ranges of the simulation.")

    gas = AbstractState("HEOS", "Methane")
    gas.update(CP.PT_INPUTS, SUPPLY_PRESSURE_MPA * 1e6, settings.inlet_temp_c + 273.15)
    inlet_h = gas.hmass()
    gas.update(CP.PT_INPUTS, START_PRESSURE_MPA * 1e6, START_TEMP_C + 273.15)
    initial_mass = gas.rhomass() * VOLUME_M3
    initial = FillState(0.0, START_PRESSURE_MPA, START_TEMP_C, initial_mass,
                        initial_mass * gas.umass(), START_TEMP_C, 0.0, 0.0)
    if preview:
        return FillRun((initial,), 0, "Ready", inlet_h)

    def advance(state, duration, flow_g_s):
        added_mass = flow_g_s * duration / 1000
        gas_to_wall = GAS_WALL_W_K * (state.temperature_c - state.wall_temp_c)
        wall_to_air = WALL_AIR_W_K * (state.wall_temp_c - AMBIENT_TEMP_C)
        mass = state.mass_kg + added_mass
        energy = state.energy_j + added_mass * inlet_h - gas_to_wall * duration
        gas.update(CP.DmassUmass_INPUTS, mass / VOLUME_M3, energy / mass)
        return FillState(
            state.time_s + duration, gas.p() / 1e6, gas.T() - 273.15, mass, energy,
            state.wall_temp_c + (gas_to_wall - wall_to_air) * duration / WALL_HEAT_CAPACITY_J_K,
            flow_g_s, state.ambient_heat_j + wall_to_air * duration,
        )

    states = [initial]
    cause = "Time limit"
    while states[-1].time_s < FILL_LIMIT_S:
        current = states[-1]
        remaining_mass = settings.gas_budget_kg - (current.mass_kg - initial_mass)
        flow = settings.flow_g_s
        if settings.staged_flow and current.pressure_mpa >= 0.78 * settings.cutoff_mpa:
            flow *= 0.45
        duration = min(step_s, FILL_LIMIT_S - current.time_s, 1000 * remaining_mass / flow)
        if duration <= 1e-8:
            cause = "Gas budget"
            break
        # The step plot holds each rate until the next sample. Record a
        # change at the start of the interval that actually uses that rate.
        if current.flow_g_s != flow:
            states[-1] = replace(current, flow_g_s=flow)
        updated = advance(current, duration, flow)
        if updated.pressure_mpa >= settings.cutoff_mpa:
            lower, upper = 0.0, duration
            for _ in range(18):
                midpoint = (lower + upper) / 2
                if advance(current, midpoint, flow).pressure_mpa < settings.cutoff_mpa:
                    lower = midpoint
                else:
                    upper = midpoint
            updated = advance(current, upper, flow)
            cause = "Pressure cutoff"
        elif settings.gas_budget_kg - (updated.mass_kg - initial_mass) <= 1e-8:
            cause = "Gas budget"
        states.append(updated)
        if cause != "Time limit":
            break

    cutoff_index = len(states) - 1
    states[cutoff_index] = replace(states[cutoff_index], flow_g_s=0.0)
    hold_end = states[-1].time_s + HOLD_SECONDS
    while hold_end - states[-1].time_s > 1e-8:
        states.append(advance(states[-1], min(step_s, hold_end - states[-1].time_s), 0.0))
    return FillRun(tuple(states), cutoff_index, cause, inlet_h)
