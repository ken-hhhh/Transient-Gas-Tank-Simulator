
import streamlit as st
import matplotlib.pyplot as plt
import math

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

# Simulation parameters
with st.sidebar:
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

    run = st.button("Run Simulation", type="primary")

# Run simulation
if run:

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

        time_history, mass_history, energy_history, temperature_history, pressure_history = simulate_tank(
            P, V, T, R, C_p, C_v,
            m_in, m_out, T_in, dt, t_end
        )

        enthalpy_history = []

        for i in range(len(time_history)):
            H = mass_history[i] * C_p * temperature_history[i]
            enthalpy_history.append(H)

        delta_H = enthalpy_history[-1] - enthalpy_history[0]

        st.subheader("Final Thermodynamic Properties")

        col1, col2, col3, col4, col5 = st.columns(5)

        col1.metric("Mass", f"{mass_history[-1]:.4f} kg")
        col2.metric("Internal Energy", f"{energy_history[-1]:.2f} kJ")
        col3.metric("Temperature", f"{temperature_history[-1]:.2f} K")
        col4.metric("Pressure", f"{pressure_history[-1]:.2f} kPa")
        col5.metric("Enthalpy Change", f"{delta_H:+.2f} kJ")

        if time_history[-1] < t_end:
            st.warning(
                f"Simulation terminated early at {time_history[-1]:.4f} s."
            )

        st.subheader("Tank Animation")

        tank_fig = create_tank_animation(
            time_history,
            mass_history,
            temperature_history,
            pressure_history,
            m_in,
            m_out,
            C_p,
            T_in,
            energy_history
        )
        st.plotly_chart(tank_fig)

        st.caption(
            "Schematic visualization of gas density and "
            "temperature, not a CFD simulation"
        )

        st.subheader("Simulation Results")
        
        fig = plot_results(time_history,
                    mass_history,
                    energy_history,
                    temperature_history,
                    pressure_history
                )
        
        st.pyplot(fig)
        plt.close(fig)

        st.subheader("Gas Properties")
        
        st.write(f"Specific gas constant: {R:.6f} kJ/kg·K")
        st.write(f"Specific heat Cp: {C_p:.6f} kJ/kg·K")
        st.write(f"Specific heat Cv: {C_v:.6f} kJ/kg·K")
        st.write(f"Specific heat ratio: {C_p / C_v:.4f}")

else:
    st.info("Adjust the simulation parameters and click Run Simulation.")
