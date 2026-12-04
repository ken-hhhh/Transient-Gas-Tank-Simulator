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

st.html("""
<style>
    [data-testid="stMain"] { overflow-anchor: none; }
    [data-testid="stMain"] .block-container { padding-top: 3.75rem; }
    #simulator-title {
        font-size: clamp(1.55rem, 3.2vw, 2.1rem);
        line-height: 1.15;
        margin: 0 0 0.25rem;
        padding: 0;
    }
    #simulator-course { font-size: 0.875rem; opacity: 0.7; margin: 0; }
</style>
<h1 id="simulator-title">Transient Gas Tank Simulator</h1>
<p id="simulator-course">AME 310 | Thermodynamics</p>
""")

# Keep a separate attempt for each operating mode.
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
    ["Free Play", "Pressure Target Challenge", "Internal Energy Target Challenge",
     *mission.PRESSURE_SCENARIOS],
    horizontal=True,
    key="operating_mode"
)
pressure_challenge = mode == "Pressure Target Challenge"
thermal_challenge = mode == "Internal Energy Target Challenge"
scenario = mission.PRESSURE_SCENARIOS.get(mode)
challenge = pressure_challenge or thermal_challenge or scenario is not None
heat_rate = 0.0
# Keep the tank above the mission instructions, even before a run.
tank_view = st.container()

# Mode selector is outside the form, so switching modes updates controls.
with st.sidebar.form(f"{mode}_parameters"):
    st.header("Mission Controls" if challenge else "Simulation Parameters")
    if thermal_challenge or scenario:
        gas = "Air"
        st.write(f"Gas: {gas}")
    else:
        prefix = "challenge" if pressure_challenge else "free"
        gas = st.selectbox("Gas Species", supported_gases, key=f"{prefix}_gas")

    if challenge:
        P = scenario.initial_pressure if scenario else mission.INITIAL_PRESSURE
        T = mission.INITIAL_TEMPERATURE
        V = mission.TANK_VOLUME
        dt = mission.TIME_STEP
        st.caption(f"Initial state: {P:g} kPa absolute, {T:g} K, {V:g} m³. "
                   f"Time step: {dt:g} s.")
        if thermal_challenge:
            m_in, m_out, T_in = 0.0, mission.THERMAL_OUTLET_FLOW, T
            st.caption(f"Inlet closed. Fixed outlet flow: {m_out:.4f} kg/s.")
            heat_rate = st.slider("External Heater Power [kW]", 0.0,
                                  mission.MAX_HEAT_RATE, 0.0, step=0.01)
        elif scenario:
            m_out = scenario.outlet_flow
            if m_out:
                st.caption(f"Fixed outlet flow: {m_out:.4f} kg/s.")
            else:
                st.caption("Outlet closed.")
            m_in = st.number_input("Inlet Mass Flow [kg/s]", 0.0, mission.MAX_FLOW,
                                   0.0060, 0.0001, format="%.4f", key=f"{mode}_in")
            T_in = st.slider("Inlet Temperature [K]", mission.MIN_INLET_TEMPERATURE,
                             mission.MAX_INLET_TEMPERATURE, 350.0, step=5.0,
                             key=f"{mode}_temp")
        else:
            m_in = st.number_input("Inlet Mass Flow [kg/s]", 0.0, mission.MAX_FLOW,
                                   0.01, 0.0001, format="%.4f", key="challenge_in")
            m_out = st.number_input("Outlet Mass Flow [kg/s]", 0.0, mission.MAX_FLOW,
                                    0.0, 0.0001, format="%.4f", key="challenge_out")
            T_in = st.slider("Inlet Temperature [K]", mission.MIN_INLET_TEMPERATURE,
                             mission.MAX_INLET_TEMPERATURE, 350.0, step=5.0)
        if scenario:
            t_end = mission.TIME_LIMIT
            st.caption(f"Run duration: {t_end:g} s.")
        else:
            t_end = st.slider("Operating Duration [s]", mission.MIN_DURATION,
                              mission.TIME_LIMIT, mission.TIME_LIMIT, step=0.1,
                              key=f"{mode}_duration")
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

if pressure_challenge:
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
elif thermal_challenge:
    st.header("Mission 02 — Internal Energy Target Challenge")
    st.write("Set the heater power and duration to reach the target internal energy "
             "while air leaves the tank.")
    c1, c2, c3 = st.columns(3)
    c1.metric("Target internal energy", f"{mission.TARGET_ENERGY:g} ± {mission.ENERGY_TOLERANCE:g} kJ")
    c2.metric("Peak temperature limit", f"{mission.THERMAL_MAX_TEMPERATURE:g} K")
    c3.metric("Time limit", f"{mission.TIME_LIMIT:g} s")
    st.divider()
elif scenario:
    st.header(mode)
    st.write(scenario.objective)
    c1, c2, c3 = st.columns(3)
    c1.metric("Pressure band", f"{scenario.target:g} ± {scenario.tolerance:g} kPa")
    c2.metric("Peak temperature limit", f"{scenario.max_temperature:g} K")
    if scenario.gas_budget is not None:
        c3.metric("Inlet gas budget", f"{scenario.gas_budget * 1000:g} g")
    else:
        c3.metric("Run duration", f"{mission.TIME_LIMIT:g} s")
    st.divider()


def evaluate_challenge(histories, m_in, cp, inlet_temperature, duration, *, provisional=False):
    if pressure_challenge:
        times, masses, energies, temperatures, pressures = histories
        return mission.evaluate_mission(times, masses, temperatures, pressures, energies,
                                        m_in, cp, inlet_temperature, duration,
                                        provisional=provisional)
    if thermal_challenge:
        return mission.evaluate_thermal_mission(*histories, duration, provisional=provisional)
    return mission.evaluate_pressure_scenario(scenario, histories, m_in, duration,
                                              provisional=provisional)


def show_initial_tank():
    initial_pressure = scenario.initial_pressure if scenario else mission.INITIAL_PRESSURE
    initial_temperature = mission.INITIAL_TEMPERATURE
    r, cp, cv = get_gas_properties(gas)
    times, masses, energies, temperatures, pressures = simulate_tank(
        initial_pressure, mission.TANK_VOLUME, initial_temperature, r, cp, cv,
        0.0, 0.0, initial_temperature, mission.TIME_STEP, 0.0,
    )
    preview = create_tank_animation(
        times, masses, temperatures, pressures, 0.0, 0.0, cp, initial_temperature, energies,
        heater_power=0.0 if thermal_challenge else None,
        outlet_label="Outlet leak" if mode == "Outlet Leak Recovery" else "Outlet",
    )
    preview.frames = ()
    preview.layout.updatemenus = ()
    preview.layout.sliders = ()
    preview.update_layout(height=470, margin=dict(t=18, b=42))
    preview.add_annotation(
        xref="paper", yref="paper", x=0.33, y=0.99,
        xanchor="left", yanchor="top", align="left", showarrow=False,
        text=f"<b>Ready to run</b><br>{gas} · Default initial state before flow starts",
        font=dict(color="#8eecce", size=15),
    )
    st.plotly_chart(preview, key=f"{mode}_tank_preview", theme=None,
                    config={"displayModeBar": False})


# Calculate a new simulation only when the form is submitted
if run:
    # Clear the previous result so invalid submissions cannot show stale data
    st.session_state.mode_results.pop(mode, None)
    st.session_state.mode_errors.pop(mode, None)

    values = [P, T, V, m_in, m_out, T_in, t_end, dt, heat_rate]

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
            m_in, m_out, T_in, dt, t_end, heat_rate=heat_rate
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
            "C_v": C_v,
            "heat_rate": heat_rate,
        }

# Display only the results belonging to the selected operating mode.
result = st.session_state.mode_results.get(mode)
error = st.session_state.mode_errors.get(mode)
if error:
    st.error(error)

if result is None:
    with tank_view:
        show_initial_tank()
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
    heat_rate = result.get("heat_rate", 0.0)

    enthalpy_history = [
        m * C_p * temp
        for m, temp in zip(mass_history, temperature_history)
    ]
    delta_H = enthalpy_history[-1] - enthalpy_history[0]

    if challenge:
        outcome = evaluate_challenge(result["histories"], m_in, C_p, T_in, t_end)

    def score_at_frame(index):
        if index == len(time_history) - 1:
            return outcome["score"]
        states_to_date = tuple(values[:index + 1] for values in result["histories"])
        return evaluate_challenge(states_to_date, m_in, C_p, T_in, t_end,
                                  provisional=True)["score"]

    def show_tank_animation():
        tank_fig = create_tank_animation(
            time_history, mass_history, temperature_history,
            pressure_history, m_in, m_out, C_p, T_in, energy_history,
            heater_power=heat_rate if thermal_challenge else None,
            mission_duration=t_end if challenge else None,
            score_at_frame=score_at_frame if challenge else None,
            mission_passed=outcome["success"] if challenge else None,
            outlet_label="Outlet leak" if mode == "Outlet Leak Recovery" else "Outlet",
        )
        tank_fig.update_layout(height=470, margin=dict(t=18, b=72))
        if challenge:
            # Use the same frame timing for automatic playback and the Play button.
            playback_options = tank_fig.layout.updatemenus[0].buttons[0].args[1]
            animation_html = tank_fig.to_html(
                full_html=False,
                auto_play=run and len(tank_fig.frames) > 1,
                animation_opts=playback_options,
                config={"responsive": True, "displaylogo": False},
                div_id=f"mission_tank_{result['id']}",
            )
            st.iframe(
                '<style>body { margin: 0; }</style>' + animation_html,
                height=tank_fig.layout.height,
                alt="Tank animation with inlet and outlet flow, mission time, and score",
            )
            st.caption("Pause playback or drag the time slider to inspect mission time and score.")
        else:
            st.plotly_chart(tank_fig, key=f"tank_{result['id']}", theme=None)
            st.caption("The dots illustrate relative gas density and flow.")

    with tank_view:
        show_tank_animation()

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
        st.divider()
        st.subheader("Final Mission Result")
        if outcome["success"]:
            st.success("Mission accomplished! All constraints satisfied.", icon="✅")
        else:
            st.error("MISSION FAILED")
            for reason in outcome["failures"]:
                st.write(reason)

        a, b, c, d = st.columns(4)
        a.metric("Score", f"{outcome['score']:.1f} / 100")
        if thermal_challenge:
            b.metric("Internal Energy Error", f"{outcome['energy_error']:.2f} kJ")
            c.metric("Heat Added", f"{heat_rate * outcome['elapsed_time']:.2f} kJ")
        else:
            error_label = "Maximum Pressure Deviation" if scenario and scenario.hold_pressure else "Final Pressure Error"
            b.metric(error_label, f"{outcome['pressure_error']:.2f} kPa")
            if mode == "Outlet Leak Recovery":
                c.metric("Gas Lost", f"{outcome['gas_discharged'] * 1000:.1f} g")
            else:
                c.metric("Gas Supplied", f"{m_in * outcome['elapsed_time'] * 1000:.1f} g")
        d.metric("Peak Temperature", f"{outcome['peak_temperature']:.2f} K")
        st.progress(outcome["score"] / 100)
        st.info(f"**Mission coach**  \n"
                f"{mission.coach_attempt(result['histories'], outcome, t_end, thermal=thermal_challenge, scenario=scenario)}")
        st.caption(f"Elapsed time: {outcome['elapsed_time']:.2f} s.")
    else:
        st.divider()
        st.subheader(f"Gas Properties — {gas}")
        g1, g2, g3, g4 = st.columns(4)
        g1.metric("Gas Constant (R)", f"{R:.4f} kJ/kg·K")
        g2.metric("Specific Heat (Cp)", f"{C_p:.4f} kJ/kg·K")
        g3.metric("Specific Heat (Cv)", f"{C_v:.4f} kJ/kg·K")
        g4.metric("Heat Capacity Ratio", f"{C_p / C_v:.4f}")
        st.divider()

        st.divider()
        st.subheader("Simulation Results")
        fig = plot_results(
            time_history, mass_history, energy_history,
            temperature_history, pressure_history
        )
        st.pyplot(fig)
        plt.close(fig)
