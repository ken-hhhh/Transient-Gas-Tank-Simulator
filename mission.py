"""Mission targets and scoring for the tank simulator."""
from dataclasses import dataclass
import math

TARGET_PRESSURE = 250.0  # kPa absolute
PRESSURE_TOLERANCE = 5.0  # kPa
MAX_TEMPERATURE = 400.0  # K
TIME_LIMIT = 10.0  # s
MIN_DURATION = 1.0  # s
INITIAL_PRESSURE = 100.0  # kPa absolute
INITIAL_TEMPERATURE = 300.0  # K
TANK_VOLUME = 0.1  # m^3
TIME_STEP = 0.01  # s
MAX_FLOW = 0.02  # kg/s
MIN_INLET_TEMPERATURE = 250.0  # K
MAX_INLET_TEMPERATURE = 500.0  # K
TARGET_ENERGY = 30.0  # kJ
ENERGY_TOLERANCE = 0.5  # kJ
THERMAL_MAX_TEMPERATURE = 450.0  # K
THERMAL_OUTLET_FLOW = 0.002  # kg/s
MAX_HEAT_RATE = 2.0  # kW


@dataclass(frozen=True)
class PressureScenario:
    objective: str
    initial_pressure: float
    target: float
    tolerance: float
    max_temperature: float
    outlet_flow: float = 0.0
    gas_budget: float | None = None
    hold_pressure: bool = False


PRESSURE_SCENARIOS = {
    "Minimum Gas Consumption": PressureScenario(
        "Reach the pressure target while using as little inlet gas as possible.",
        100, 180, 4, 420, gas_budget=0.064,
    ),
    "Outlet Leak Recovery": PressureScenario(
        "Recover tank pressure while gas escapes through an outlet leak at a fixed rate.",
        140, 175, 5, 400, outlet_flow=0.005,
    ),
    "Temperature-Limited Fill": PressureScenario(
        "Fill the tank with the outlet closed and stay at or below the temperature limit throughout.",
        100, 170, 4, 348,
    ),
    "Constant Pressure": PressureScenario(
        "Keep the pressure inside the target band for the entire run while gas flows out.",
        180, 180, 3, 400, outlet_flow=0.006, hold_pressure=True,
    ),
}


def check_mission_constraints(time_history, mass_history, temperature_history,
                              pressure_history, energy_history, t_end,
                              max_temperature):
    elapsed = time_history[-1] - time_history[0]
    failures = []
    histories = (time_history, mass_history, temperature_history,
                 pressure_history, energy_history)
    if not all(math.isfinite(value) for history in histories for value in history):
        failures.append("The simulation returned a nonfinite state.")
    if max(temperature_history) > max_temperature + 1e-8:
        failures.append(f"The tank exceeded the {max_temperature:g} K temperature limit.")
    if elapsed > TIME_LIMIT + 1e-8 or elapsed < MIN_DURATION - 1e-8:
        failures.append("Operating duration is outside the permitted range.")
    if not math.isclose(elapsed, t_end, rel_tol=0, abs_tol=1e-8):
        failures.append("The solver terminated before the selected duration.")
    if any(min(history) <= 0 for history in histories[1:]):
        failures.append("The tank reached a nonphysical state.")
    return failures


def evaluate_mission(time_history, mass_history, temperature_history,
                     pressure_history, energy_history, m_in, C_p, T_in,
                     t_end, *, provisional=False):
    """Score one completed attempt; histories use the original solver units."""
    final_pressure = pressure_history[-1]
    peak_temperature = max(temperature_history)
    elapsed = time_history[-1] - time_history[0]
    pressure_error = abs(final_pressure - TARGET_PRESSURE)
    energy_supplied = m_in * C_p * T_in * elapsed
    delta_U = energy_history[-1] - energy_history[0]

    failures = check_mission_constraints(
        time_history, mass_history, temperature_history, pressure_history,
        energy_history, t_end, MAX_TEMPERATURE
    )
    if pressure_error > PRESSURE_TOLERANCE + 1e-8:
        failures.insert(0, "Final pressure is outside the target band (245–255 kPa).")

    success = not failures
    # Instructional points, not thermodynamic efficiency.
    pressure_score = 60 * max(0.0, 1 - pressure_error / PRESSURE_TOLERANCE)
    retention = max(0.0, min(1.0, delta_U / energy_supplied)) if energy_supplied > 0 else 0.0
    energy_score = 25 * retention
    time_score = 15 * max(0.0, min(1.0, (TIME_LIMIT - elapsed) / (TIME_LIMIT - MIN_DURATION)))
    score = pressure_score + energy_score + time_score
    if provisional:
        score *= min(1.0, elapsed / MIN_DURATION)
    if not success and not (provisional and peak_temperature <= MAX_TEMPERATURE):
        score = 0.0

    return dict(success=success, score=round(score, 2), failures=failures,
                final_pressure=final_pressure, pressure_error=pressure_error,
                peak_temperature=peak_temperature, elapsed_time=elapsed,
                energy_supplied=energy_supplied, delta_U=delta_U,
                pressure_score=pressure_score, energy_score=energy_score,
                time_score=time_score)


def evaluate_thermal_mission(time_history, mass_history, energy_history,
                             temperature_history, pressure_history, t_end, *,
                             provisional=False):
    failures = check_mission_constraints(
        time_history, mass_history, temperature_history, pressure_history,
        energy_history, t_end, THERMAL_MAX_TEMPERATURE
    )
    energy_error = abs(energy_history[-1] - TARGET_ENERGY)
    if energy_error > ENERGY_TOLERANCE + 1e-8:
        low = TARGET_ENERGY - ENERGY_TOLERANCE
        high = TARGET_ENERGY + ENERGY_TOLERANCE
        failures.insert(0, f"Final internal energy is outside the target band ({low:g}–{high:g} kJ).")
    starting_error = abs(energy_history[0] - TARGET_ENERGY) if provisional else None
    score = target_points(energy_error, ENERGY_TOLERANCE, starting_error=starting_error)
    peak_temperature = max(temperature_history)
    if failures and not (provisional and peak_temperature <= THERMAL_MAX_TEMPERATURE):
        score = 0.0
    return dict(success=not failures, failures=failures, energy_error=energy_error,
                score=round(score, 2), peak_temperature=peak_temperature,
                elapsed_time=time_history[-1] - time_history[0])


def target_points(error, tolerance, *, starting_error=None):
    """Give full credit at the target and decrease it as the error grows."""
    if starting_error is not None and starting_error > tolerance and error > tolerance:
        # Show progress from the starting state to the edge of the target band.
        return 60.0 * max(0.0, (starting_error - error) / (starting_error - tolerance))
    return max(0.0, 100.0 - 40.0 * error / tolerance)


def evaluate_pressure_scenario(scenario, histories, m_in, t_end, *, provisional=False):
    times, masses, energies, temperatures, pressures = histories
    elapsed = times[-1] - times[0]
    supplied = m_in * elapsed
    # A pressure hold checks every stored state, including brief excursions.
    error = abs(pressures[-1] - scenario.target)
    if scenario.hold_pressure:
        error = max(abs(pressure - scenario.target) for pressure in pressures)
    failures = check_mission_constraints(
        times, masses, temperatures, pressures, energies, t_end, scenario.max_temperature
    )
    if error > scenario.tolerance + 1e-8:
        failures.append("Pressure left the allowed band." if scenario.hold_pressure
                        else "Final pressure is outside the target band.")

    over_budget = scenario.gas_budget is not None and supplied > scenario.gas_budget + 1e-8
    if over_budget:
        failures.append("The inlet gas budget was exceeded.")

    starting_error = abs(pressures[0] - scenario.target) if provisional else None
    points = target_points(error, scenario.tolerance, starting_error=starting_error)
    if scenario.gas_budget is not None:
        # Within the pressure band, using less gas earns a higher score.
        remaining_budget = (scenario.gas_budget - supplied) / scenario.gas_budget
        gas_points = min(100.0, 60.0 + 100.0 * remaining_budget)
        points = gas_points * min(1.0, points / 60.0)
    if scenario.hold_pressure:
        points *= min(1.0, elapsed / t_end)

    safe_to_score = max(temperatures) <= scenario.max_temperature + 1e-8 and not over_budget
    score = points if (provisional and safe_to_score) or not failures else 0.0
    return dict(success=not failures, failures=failures, pressure_error=error,
                score=round(score, 2), gas_supplied=supplied,
                gas_discharged=scenario.outlet_flow * elapsed,
                peak_temperature=max(temperatures), elapsed_time=elapsed)


def coach_attempt(histories, outcome, duration, *, thermal=False, scenario=None):
    """Explain the most useful adjustment based on this attempt's recorded state."""
    times, _, energies, temperatures, pressures = histories
    peak = outcome["peak_temperature"]
    if not all(math.isfinite(value) for value in (peak, energies[-1], pressures[-1])):
        return "The tank state could not be calculated. Try a smaller change to your inputs."
    if not math.isclose(outcome["elapsed_time"], duration, abs_tol=1e-8):
        adjustment = (
            "Try a shorter heating run." if thermal else
            "Try increasing the inlet flow." if scenario else
            "Try lowering the outlet flow or increasing the inlet flow."
        )
        return f"The run stopped at {times[-1]:.2f} s. {adjustment}"

    max_temperature = THERMAL_MAX_TEMPERATURE if thermal else (
        scenario.max_temperature if scenario else MAX_TEMPERATURE
    )
    if peak > max_temperature + 1e-8:
        adjustment = (
            "Try reducing the heater power." if thermal else
            "Try a lower inlet temperature to bring in less energy per kilogram."
        )
        return (f"The tank reached {peak:.2f} K at {times[temperatures.index(peak)]:.2f} s, "
                f"{peak - max_temperature:.2f} K above the limit. {adjustment}")

    if scenario and scenario.gas_budget is not None:
        used = outcome["gas_supplied"]
        if used > scenario.gas_budget + 1e-8:
            return (f"You fed in {1000 * used:.1f} g, above the "
                    f"{1000 * scenario.gas_budget:g} g budget. Lower the inlet flow, then "
                    "adjust the inlet temperature if needed to reach the pressure band.")
        if outcome["success"]:
            return (f"You met the pressure target using {1000 * used:.1f} g of gas. "
                    "Try a lower inlet flow while keeping the final pressure in the band.")

    if thermal:
        target, tolerance, unit = TARGET_ENERGY, ENERGY_TOLERANCE, "kJ"
        value = energies[-1]
        subject = "Final internal energy"
    elif scenario and scenario.hold_pressure:
        index = max(range(len(pressures)), key=lambda i: abs(pressures[i] - scenario.target))
        target, tolerance, unit = scenario.target, scenario.tolerance, "kPa"
        value = pressures[index]
        subject = f"Pressure at {times[index]:.2f} s"
        if outcome["success"]:
            return (f"Pressure stayed inside the band for {duration:g} s. "
                    f"The largest deviation was {abs(value - target):.2f} kPa.")
    else:
        target = scenario.target if scenario else TARGET_PRESSURE
        tolerance = scenario.tolerance if scenario else PRESSURE_TOLERANCE
        unit, value, subject = "kPa", pressures[-1], "Final pressure"

    low, high = target - tolerance, target + tolerance
    if outcome["success"]:
        return (f"{subject} was {value:.2f} {unit}, inside the target band. "
                f"The peak was {peak:.2f} K against a {max_temperature:g} K limit.")
    if low <= value <= high:
        return "Review the failed constraints above before adjusting the target settings."

    lower_than_target = value < low
    gap = low - value if lower_than_target else value - high
    direction = "below" if lower_than_target else "above"
    action = "Increase" if lower_than_target else "Reduce"
    if thermal:
        tip = f"{action} heater power to bring the stored energy into the band."
    elif scenario and scenario.hold_pressure:
        tip = f"{action} the inlet flow or temperature to better balance inlet and outlet enthalpy."
    else:
        tip = f"{action} inlet flow while keeping an eye on the peak temperature."
    return f"{subject} was {value:.2f} {unit}, {gap:.2f} {unit} {direction} the band. {tip}"
