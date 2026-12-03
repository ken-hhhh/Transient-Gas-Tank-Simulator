import math
import streamlit as st
import matplotlib.pyplot as plt

from solver import simulate_tank
from gas_properties import get_gas_properties
from validation import supported_gases
from visualization import plot_results
from web_animation import create_tank_animation
import mission

st.set_page_config(
    page_title="Transient Gas Tank Simulator",
    layout="wide"
)

st.title("Transient Gas Tank Simulator")
st.caption("AME 310 | Thermodynamics")

# Separate histories for Free Play and the challenge.
for key, default in {
    "simulation_id": 0,
    "mode_results": {},
    "mode_errors": {},
}.items():
    if key not in st.session_state:
        st.session_state[key] = default

# Keep the mode selector visible above the simulation results.
mode = st.radio(
    "Operating Mode",
    ["Free Play", "Pressure Target Challenge"],
    horizontal=True,
    key="operating_mode"
)
challenge = mode == "Pressure Target Challenge"
st.divider()
# Mode selector is outside the form, so switching modes updates controls.
with st.sidebar.form("challenge_parameters" if challenge else "simulation_parameters"):
    st.header("Mission Controls" if challenge else "Simulation Parameters")
    prefix = "challenge" if challenge else "free"
    gas = st.selectbox("Gas Species", supported_gases, key=f"{prefix}_gas")

    if challenge:
        P = mission.INITIAL_PRESSURE
        T = mission.INITIAL_TEMPERATURE
        V = mission.TANK_VOLUME
        dt = mission.TIME_STEP
        st.caption(f"Fixed initial conditions: {P:g} kPa absolute, {T:g} K, "
                   f"{V:g} m³; time step {dt:g} s.")
        m_in = st.number_input("Inlet Mass Flow [kg/s]", 0.0, mission.MAX_FLOW,
                               0.01, 0.0001, format="%.4f", key="challenge_in")
        m_out = st.number_input("Outlet Mass Flow [kg/s]", 0.0, mission.MAX_FLOW,
                                0.0, 0.0001, format="%.4f", key="challenge_out")
        T_in = st.slider("Inlet Temperature [K]", mission.MIN_INLET_TEMPERATURE,
                         mission.MAX_INLET_TEMPERATURE, 350.0, step=5.0)
        t_end = st.slider("Operating Duration [s]", mission.MIN_DURATION,
                          mission.TIME_LIMIT, mission.TIME_LIMIT, step=0.1)
    else:
        P = st.number_input("Initial Pressure [kPa]", value=100.0)
        T = st.number_input("Initial Temperature [K]", value=300.0)
        V = st.number_input("Tank Volume [m³]", value=0.1, format="%.4f")
        m_in = st.number_input("Inlet Mass Flow [kg/s]", value=0.01, format="%.4f", key="free_in")
        m_out = st.number_input("Outlet Mass Flow [kg/s]", value=0.0, format="%.4f", key="free_out")
        T_in = st.number_input("Inlet Temperature [K]", value=350.0)
        t_end = st.number_input("Simulation Duration [s]", value=10.0)
        dt = st.number_input("Time Step [s]", value=0.01, format="%.4f")

    run = st.form_submit_button("Launch Mission" if challenge else "Run Simulation", type="primary")
    st.caption("Submit to apply your changes. Displayed results use the last submitted inputs.")

if challenge:
    st.header("Mission 01 — Pressure Target Challenge")
    st.write("Choose a gas and operating conditions to achieve the final pressure target "
             "without exceeding the temperature or time limits.")
    c1, c2, c3 = st.columns(3)
    c1.metric("Target pressure", "250 ± 5 kPa")
    c2.metric("Peak temperature limit", "400 K")
    c3.metric("Time limit", "10 s")
    st.caption("Finish within the target band, keep the tank at or below 400 K throughout, "
               "and complete the chosen duration. Score: accuracy 60, energy retention 25, "
               "time economy 15. Failed missions score zero.")
    st.divider()

# Calculate a new simulation only when the form is submitted
if run:
    # Clear the previous result so invalid submissions cannot show stale data
    st.session_state.mode_results.pop(mode, None)
    st.session_state.mode_errors.pop(mode, None)

    values = [P, T, V, m_in, m_out, T_in, t_end, dt]

    if not all(math.isfinite(value) for value in values):
        st.session_state.mode_errors[mode] = "All values must be finite."

    elif min(P, T, V, T_in, t_end, dt) <= 0:
        st.session_state.mode_errors[mode] = "Pressure, temperature, volume and time must be positive."

    elif m_in < 0 or m_out < 0:
        st.session_state.mode_errors[mode] = "Mass flow rates cannot be negative."

    elif dt > t_end:
        st.session_state.mode_errors[mode] = "Time step cannot exceed simulation duration."

    elif t_end / dt > 100000:
        st.session_state.mode_errors[mode] = "Too many time steps. Increase the time step."

    else:
        R, C_p, C_v = get_gas_properties(gas)

        histories = simulate_tank(
            P, V, T, R, C_p, C_v,
            m_in, m_out, T_in, dt, t_end
        )

        # Assign a new chart identity for each successful submission
        st.session_state.simulation_id += 1

        # Save the results AND the inputs used to calculate them
        st.session_state.mode_results[mode] = {
            "id": st.session_state.simulation_id,
            "histories": histories,
            "gas": gas,
            "P": P,
            "T": T,
            "V": V,
            "m_in": m_in,
            "m_out": m_out,
            "T_in": T_in,
            "t_end": t_end,
            "dt": dt,
            "R": R,
            "C_p": C_p,
            "C_v": C_v
        }

        if challenge:
            times, masses, energies, temperatures, pressures = histories
            outcome = mission.evaluate_mission(
                times, masses, temperatures, pressures, energies,
                m_in, C_p, T_in, t_end
            )
            st.session_state.mode_results[mode]["mission"] = outcome

# Display only the results belonging to the selected operating mode.
result = st.session_state.mode_results.get(mode)
error = st.session_state.mode_errors.get(mode)
if error:
    st.error(error)

if result is None:
    if not error:
        st.info("Configure your strategy and click Launch Mission." if challenge else
                "Adjust the simulation parameters and click Run Simulation.")
else:
    (time_history, mass_history, energy_history,
     temperature_history, pressure_history) = result["histories"]

    # Use the inputs saved with this simulation, not unsent sidebar values.
    gas = result["gas"]
    m_in = result["m_in"]
    m_out = result["m_out"]
    T_in = result["T_in"]
    t_end = result["t_end"]
    R = result["R"]
    C_p = result["C_p"]
    C_v = result["C_v"]

    enthalpy_history = [
        m * C_p * temp
        for m, temp in zip(mass_history, temperature_history)
    ]
    delta_H = enthalpy_history[-1] - enthalpy_history[0]

    def show_tank_animation():
        st.subheader("Tank Animation")
        st.caption(f"Simulation #{result['id']} | Gas: {gas} | "
                   f"Inlet: {m_in:.4f} kg/s | Outlet: {m_out:.4f} kg/s")
        tank_fig = create_tank_animation(
            time_history, mass_history, temperature_history,
            pressure_history, m_in, m_out, C_p, T_in, energy_history
        )
        st.plotly_chart(
            tank_fig,
            key=f"tank_{result['id']}",
            theme=None
        )
        st.caption(
            "The tank animation illustrates changes in gas density "
            "and temperature but does not represent actual molecular "
            "motion or fluid flow."
        )

    if challenge:
        show_tank_animation()
        st.divider()

    st.subheader("Final Thermodynamic Properties")
    st.caption(
        f"Simulation #{result['id']} | Gas: {gas} | "
        f"Inlet: {m_in:.4f} kg/s | Outlet: {m_out:.4f} kg/s"
    )
    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("Mass", f"{mass_history[-1]:.4f} kg")
    col2.metric("Internal Energy", f"{energy_history[-1]:.2f} kJ")
    col3.metric("Temperature", f"{temperature_history[-1]:.2f} K")
    col4.metric("Pressure", f"{pressure_history[-1]:.2f} kPa")
    col5.metric("Enthalpy Change", f"{delta_H:+.2f} kJ")

    if not math.isclose(time_history[-1], t_end, rel_tol=0, abs_tol=1e-8):
        st.warning(f"Simulation terminated early at {time_history[-1]:.4f} s.")

    if challenge:
        outcome = result["mission"]
        st.divider()
        st.subheader("Mission Score")
        if outcome["success"]:
            st.success("MISSION ACCOMPLISHED — all constraints satisfied!")
            if run:
                st.balloons()
        else:
            st.error("MISSION FAILED")
            for reason in outcome["failures"]:
                st.write(reason)

        a, b, c = st.columns(3)
        a.metric("Score", f"{outcome['score']:.1f} / 100")
        b.metric("Pressure Error", f"{outcome['pressure_error']:.2f} kPa")
        c.metric("Peak Temperature", f"{outcome['peak_temperature']:.2f} K")
        st.progress(outcome["score"] / 100)
        st.caption(f"Elapsed time: {outcome['elapsed_time']:.2f} s. "
                   "Adjust your controls and launch another mission to try again.")
    else:
        st.divider()
        st.subheader(f"Gas Properties — {gas}")
        g1, g2, g3, g4 = st.columns(4)
        g1.metric("Gas Constant (R)", f"{R:.4f} kJ/kg·K")
        g2.metric("Specific Heat (Cp)", f"{C_p:.4f} kJ/kg·K")
        g3.metric("Specific Heat (Cv)", f"{C_v:.4f} kJ/kg·K")
        g4.metric("Heat Capacity Ratio", f"{C_p / C_v:.4f}")
        st.divider()

        show_tank_animation()

        st.divider()
        st.subheader("Simulation Results")
        fig = plot_results(
            time_history, mass_history, energy_history,
            temperature_history, pressure_history
        )
        st.pyplot(fig)
        plt.close(fig)
