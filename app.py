import math
import streamlit as st
import matplotlib.pyplot as plt

from solver import simulate_tank
from gas_properties import get_gas_properties
from validation import supported_gases
from visualization import plot_results
from web_animation import create_tank_animation

st.set_page_config(
    page_title="Transient Gas Tank Simulator",
    layout="wide"
)

st.title("Transient Gas Tank Simulator")
st.caption("AME 310 | Thermodynamics")

# Initialize session state once
if "simulation_id" not in st.session_state:
    st.session_state.simulation_id = 0

if "simulation_result" not in st.session_state:
    st.session_state.simulation_result = None

# Submit all simulation parameters together
with st.sidebar.form("simulation_parameters"):
    st.header("Simulation Parameters")

    gas = st.selectbox("Gas Species", supported_gases)
    P = st.number_input("Initial Pressure [kPa]", value=100.0)
    T = st.number_input("Initial Temperature [K]", value=300.0)
    V = st.number_input("Tank Volume [m³]", value=0.1, format="%.4f")

    m_in = st.number_input("Inlet Mass Flow [kg/s]", value=0.01, format="%.4f")
    m_out = st.number_input("Outlet Mass Flow [kg/s]", value=0.0, format="%.4f")

    T_in = st.number_input("Inlet Temperature [K]", value=350.0)
    t_end = st.number_input("Simulation Duration [s]", value=10.0)
    dt = st.number_input("Time Step [s]", value=0.01, format="%.4f")

    run = st.form_submit_button("Run Simulation", type="primary")
    st.caption("Click Run Simulation to apply your changes.")

# Calculate a new simulation only when the form is submitted
if run:
    # Clear the previous result so invalid submissions cannot show stale data
    st.session_state.simulation_result = None

    values = [P, T, V, m_in, m_out, T_in, t_end, dt]

    if not all(math.isfinite(value) for value in values):
        st.error("All values must be finite.")

    elif min(P, T, V, T_in, t_end, dt) <= 0:
        st.error("Pressure, temperature, volume and time must be positive.")

    elif m_in < 0 or m_out < 0:
        st.error("Mass flow rates cannot be negative.")

    elif dt > t_end:
        st.error("Time step cannot exceed simulation duration.")

    elif t_end / dt > 100000:
        st.error("Too many time steps. Increase the time step.")

    else:
        R, C_p, C_v = get_gas_properties(gas)

        histories = simulate_tank(
            P, V, T, R, C_p, C_v,
            m_in, m_out, T_in, dt, t_end
        )

        # Assign a new chart identity for each successful submission
        st.session_state.simulation_id += 1

        # Save the results AND the inputs used to calculate them
        st.session_state.simulation_result = {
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

# Display the last submitted simulation, even after a Streamlit rerun
result = st.session_state.simulation_result

if result is None:
    if not run:
        st.info("Adjust the simulation parameters and click Run Simulation.")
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

    st.subheader("Final Thermodynamic Properties")
    st.caption(
        f"Simulation #{st.session_state.simulation_id} | Gas: {gas} | "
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

    st.subheader("Tank Animation")
    tank_fig = create_tank_animation(
        time_history, mass_history, temperature_history,
        pressure_history, m_in, m_out, C_p, T_in, energy_history
    )
    st.plotly_chart(
        tank_fig,
        key=f"tank_{st.session_state.simulation_id}",
        theme=None
    )
    st.caption(
        "Schematic visualization of gas density and temperature, "
        "not a CFD simulation."
    )

    st.divider()
    st.subheader("Simulation Results")
    fig = plot_results(
        time_history, mass_history, energy_history,
        temperature_history, pressure_history
    )
    st.pyplot(fig)
    plt.close(fig)

    st.subheader(f"Gas Properties — {gas}")

    g1, g2, g3, g4 = st.columns(4)

    g1.metric("Gas Constant (R)", f"{R:.4f} kJ/kg·K")
    g2.metric("Specific Heat (Cp)", f"{C_p:.4f} kJ/kg·K")
    g3.metric("Specific Heat (Cv)", f"{C_v:.4f} kJ/kg·K")
    g4.metric("Heat Capacity Ratio", f"{C_p / C_v:.4f}")

    st.divider()
