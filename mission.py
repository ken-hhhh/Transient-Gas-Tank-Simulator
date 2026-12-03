"""Instructional pressure and internal energy challenges for the tank solver."""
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
                     t_end):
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
    # Compare the gain in stored energy with the enthalpy carried in during filling.
    retention = max(0.0, min(1.0, delta_U / energy_supplied)) if energy_supplied > 0 else 0.0
    energy_score = 25 * retention
    time_score = 15 * max(0.0, min(1.0, (TIME_LIMIT - elapsed) / (TIME_LIMIT - MIN_DURATION)))
    score = round(pressure_score + energy_score + time_score, 2) if success else 0.0

    return dict(success=success, score=score, failures=failures,
                final_pressure=final_pressure, pressure_error=pressure_error,
                peak_temperature=peak_temperature, elapsed_time=elapsed,
                energy_supplied=energy_supplied, delta_U=delta_U,
                pressure_score=pressure_score, energy_score=energy_score,
                time_score=time_score)


def evaluate_thermal_mission(time_history, mass_history, energy_history,
                             temperature_history, pressure_history, t_end):
    failures = check_mission_constraints(
        time_history, mass_history, temperature_history, pressure_history,
        energy_history, t_end, THERMAL_MAX_TEMPERATURE
    )
    energy_error = abs(energy_history[-1] - TARGET_ENERGY)
    if energy_error > ENERGY_TOLERANCE + 1e-8:
        low = TARGET_ENERGY - ENERGY_TOLERANCE
        high = TARGET_ENERGY + ENERGY_TOLERANCE
        failures.insert(0, f"Final internal energy is outside the target band ({low:g}–{high:g} kJ).")
    return dict(success=not failures, failures=failures, energy_error=energy_error,
                peak_temperature=max(temperature_history),
                elapsed_time=time_history[-1] - time_history[0])
