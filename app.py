import math
import streamlit as st

from orbit import show_game


def go_to(view):
    st.query_params["view"] = view


route = st.query_params.get("view", "orbit")
st.set_page_config(
    page_title="Orbit Rescue" if route == "orbit" else "Transient Gas Tank Simulator",
    layout="wide",
)

# Keep the game's first screen independent of the scientific plotting stack.
if route == "orbit":
    show_game(lambda: go_to("practice"))
    st.stop()

from solver import simulate_tank
from receiver_flow import display_indices, receiver_frames
from rig_physics import ValveBank
from gas_properties import get_gas_properties
from validation import supported_gases
from web_animation import create_tank_display
from tank_instruments import MissionInstrument
import mission

st.html("""
<style>
    [data-testid="stMain"] { overflow-anchor: none; }
    .lab-title {display:flex;align-items:center;gap:.8rem;border-bottom:1px solid #83919b66;padding-bottom:.7rem;flex-wrap:wrap}
    .lab-title i {display:inline-block;width:2.2rem;height:1.5rem;border-radius:1rem;border:3px solid #339985;position:relative}
    .lab-title i::before,.lab-title i::after{content:"";position:absolute;width:3px;height:.42rem;background:#339985;bottom:-.45rem;left:5px}
    .lab-title i::after {left:auto;right:5px}
    #simulator-title {font:650 clamp(1.2rem,2.4vw,1.9rem)/1.15 system-ui;letter-spacing:-.05em;margin:0;padding:0}
    .lab-title span {margin-left:auto;font:600 .72rem ui-monospace,Consolas,monospace;letter-spacing:.09em}
    [data-testid="stMain"] .block-container {max-width:1550px;padding-inline:clamp(.8rem,2.4vw,2.6rem);padding-top:4rem}
    [data-testid="stMetricValue"] {font-size:clamp(1rem,1.55vw,1.55rem);white-space:normal}
    [data-testid="stMetricValue"] > div {white-space:normal;overflow-wrap:anywhere}
    [data-testid="stSidebar"] [data-testid="stForm"] {padding:.3rem 0;border:0}
    [data-testid="stSidebar"] .stMainBlockContainer {padding-top:2rem}
    div[data-testid="stVerticalBlock"] {row-gap:.75rem}
    @media(max-width:640px){.lab-title span{display:none}}
</style>
<header class="lab-title"><i aria-hidden="true"></i><h1 id="simulator-title">Transient Gas Tank Simulator</h1>
<span>AME 310 &nbsp;/&nbsp; THERMODYNAMICS</span></header>
""")

# Keep a separate attempt for each operating mode.
for key, default in {
    "simulation_id": 0,
    "mode_results": {},
    "mode_errors": {},
}.items():
    if key not in st.session_state:
        st.session_state[key] = default

missions = ["CNG Filling Challenge", "Pressure Target Challenge", "Internal Energy Target Challenge",
            *mission.PRESSURE_SCENARIOS]
initial_view = {"cng-fill": "Mission Mode", "devices": "Device Lab"}.get(route, "Free Play")
with st.container(horizontal=True):
    st.button("← Orbit Rescue", on_click=go_to, args=("orbit",))
    workspace = st.segmented_control(
        "Workspace", ["Free Play", "Mission Mode", "Device Lab"], required=True,
        default=initial_view, key="workspace", label_visibility="collapsed",
    )

if workspace == "Device Lab":
    from device_lab import show_device_lab
    show_device_lab(st.session_state.mode_results.get("Free Play"))
    st.stop()

valves = None
valve_mode = False
if workspace == "Mission Mode":
    mode = st.selectbox("Mission", missions, index=missions.index(st.session_state.get("last_mission", missions[0])),
                        key="operating_mode")
    st.session_state.last_mission = mode
    st.sidebar.header("Mission controls")
    st.sidebar.caption(mode)
else:
    mode = "Free Play"
    st.sidebar.header("Free Play controls")
    valve_mode = st.sidebar.radio("Flow model", ["Pressure-driven valves", "Prescribed mass flow"],
                                  key="flow_model") == "Pressure-driven valves"

if mode == "CNG Filling Challenge":
    from cng_fill import show_cng_fill_challenge
    show_cng_fill_challenge()
    st.stop()

pressure_challenge = mode == "Pressure Target Challenge"
thermal_challenge = mode == "Internal Energy Target Challenge"
scenario = mission.PRESSURE_SCENARIOS.get(mode)
challenge = pressure_challenge or thermal_challenge or scenario is not None
instrument = None
if pressure_challenge:
    instrument = MissionInstrument.target_band("pressure", mission.TARGET_PRESSURE,
                                                mission.PRESSURE_TOLERANCE)
elif thermal_challenge:
    instrument = MissionInstrument.target_band("energy", mission.TARGET_ENERGY,
                                                mission.ENERGY_TOLERANCE)
elif scenario:
    if scenario.gas_budget is not None:
        instrument = MissionInstrument("gas", upper=scenario.gas_budget * 1000)
    elif mode == "Temperature-Limited Fill":
        instrument = MissionInstrument("temperature", upper=scenario.max_temperature)
    else:
        instrument = MissionInstrument.target_band("pressure", scenario.target, scenario.tolerance)

heat_rate = 0.0
# Keep the tank above the mission instructions, even before a run.
tank_view = st.container()

# Mode selector is outside the form, so switching modes updates controls.
previous = st.session_state.mode_results.get(mode)
advance = False
with st.sidebar.form(f"{mode}_parameters"):
    run = st.form_submit_button("Launch Mission" if challenge else "Run Simulation", type="primary", width="stretch")
    if valve_mode:
        advance = st.form_submit_button("Apply valves & advance", width="stretch",
                                        help="Continue from the final state of the last interval using the new valve settings.")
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
        if valve_mode:
            supply = st.number_input("Supply pressure [kPa absolute]", 50.0, 1500.0, 425.0, step=25.0)
            exhaust = st.number_input("Discharge pressure [kPa absolute]", 20.0, 500.0, 100.0, step=5.0)
            opening_in = st.slider("FV-101 · Inlet opening [%]", 0, 100, 65, step=5)
            opening_out = st.slider("FV-102 · Outlet opening [%]", 0, 100, 0, step=5)
            valves = ValveBank(supply, exhaust, opening_in / 100, opening_out / 100)
            m_in = m_out = 0.0
        else:
            m_in = st.number_input("Inlet Mass Flow [kg/s]", value=0.01, format="%.4f", key="free_in")
            m_out = st.number_input("Outlet Mass Flow [kg/s]", value=0.0, format="%.4f", key="free_out")
        T_in = st.number_input("Inlet Temperature [K]", value=350.0)
        t_end = st.number_input("Simulation Duration [s]", value=10.0)
        with st.expander("Initial state and time step"):
            P = st.number_input("Initial Pressure [kPa]", value=100.0)
            T = st.number_input("Initial Temperature [K]", value=300.0)
            V = st.number_input("Tank Volume [m³]", value=0.1, format="%.4f")
            dt = st.number_input("Time Step [s]", value=0.01, format="%.4f")

    if valve_mode:
        st.caption("Run Simulation starts a fresh tank. After a run, apply new valve settings to advance the same tank.")
    else:
        st.caption("Submit to apply your changes.")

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
    initial_pressure = P if math.isfinite(P) and P > 0 else mission.INITIAL_PRESSURE
    initial_temperature = T if math.isfinite(T) and T > 0 else mission.INITIAL_TEMPERATURE
    initial_volume = V if math.isfinite(V) and V > 0 else mission.TANK_VOLUME
    r, cp, cv = get_gas_properties(gas)
    histories = simulate_tank(
        initial_pressure, initial_volume, initial_temperature, r, cp, cv,
        0.0, 0.0, initial_temperature, mission.TIME_STEP, 0.0,
    )
    preview = create_tank_display(
        histories, gas, 0.0, 0.0, cp, initial_temperature,
        preview=True, volume=initial_volume, valves=valves, heater_power=0.0 if thermal_challenge else None,
        outlet_label="Outlet leak" if mode == "Outlet Leak Recovery" else "Outlet",
        instrument=instrument,
    )
    st.iframe(preview, alt="Initial tank and flow readings")


# A continuation starts from the last conserved tank state.
start_time = 0.0
if advance and previous and previous.get("valves"):
    if previous["gas"] != gas or previous["V"] != V:
        st.warning("Start a new simulation to change the gas or vessel volume.")
        advance = False
    else:
        old = previous["histories"]
        P, T = old[4][-1], old[3][-1]
        start_time = previous.get("start_time", 0.0) + old[0][-1]
run = run or advance
if run:
    # Clear the previous result so invalid submissions cannot show stale data
    if not advance:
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

        ports = [] if valve_mode else None
        histories = simulate_tank(
            P, V, T, R, C_p, C_v,
            m_in, m_out, T_in, dt, t_end, heat_rate=heat_rate,
            valves=valves, port_history=ports,
        )

        # Assign a new chart identity for each successful submission
        st.session_state.simulation_id += 1

        # Save the results AND the inputs used to calculate them
        st.session_state.mode_results[mode] = {
            "id": st.session_state.simulation_id,
            "histories": histories,
            "gas": gas,
            "valves": valves,
            "start_time": start_time,
            "port_history": ports,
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

    # Store one playback per run. Valve continuations inherit the tracer positions.
    # A fresh run can replay the last identical air flow without re-rendering
    # the cutaway. A continuation always carries the previous tracer positions.
    if ("flow_frames" not in result and not advance and previous
            and "flow_frames" in previous and previous["start_time"] == 0
            and all(previous[k] == result[k] for k in ("V", "m_in", "m_out", "port_history"))
            and previous["histories"][:2] == result["histories"][:2]):
        result["flow_frames"] = previous["flow_frames"]
        result["flow_seeds"] = previous["flow_seeds"]
    if "flow_frames" not in result:
        rates = result.get("port_history")
        if rates is None:
            rates = [(m_in, m_out)] * len(time_history)
        seeds = previous.get("flow_seeds") if advance and previous else None
        result["flow_frames"], result["flow_seeds"] = receiver_frames(
            time_history, mass_history, rates, result["V"], display_indices(time_history), seeds
        )
    with tank_view:
        display = create_tank_display(
            result["histories"], gas, m_in, m_out, C_p, T_in,
            heater_power=heat_rate if thermal_challenge else None,
            mission_duration=t_end if challenge else None,
            score_at_frame=score_at_frame if challenge else None,
            mission_passed=outcome["success"] if challenge else None,
            outlet_label="Outlet leak" if mode == "Outlet Leak Recovery" else "Outlet",
            volume=result["V"], valves=result.get("valves"), port_history=result.get("port_history"),
            start_time=result.get("start_time", 0.0), autoplay=run and not error,
            run_id=result["id"], flow_frames=result["flow_frames"],
            instrument=instrument,
        )
        st.iframe(display, alt="Tank animation, readings, and playback controls")

    st.subheader("Final Thermodynamic Properties")
    if result.get("valves") is not None:
        bank = result["valves"]
        st.caption(f"Run {result['id']} · {gas} · Supply {bank.supply_kpa:g} kPa abs · "
                   f"Discharge {bank.exhaust_kpa:g} kPa abs")
    else:
        st.caption(f"Run {result['id']} · {gas} · Inlet {m_in:.4f} kg/s · Outlet {m_out:.4f} kg/s")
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
        g1.metric("Gas Constant (R)", f"{R:.4f} kJ/(kg·K)")
        g2.metric("Specific Heat (Cp)", f"{C_p:.4f} kJ/(kg·K)")
        g3.metric("Specific Heat (Cv)", f"{C_v:.4f} kJ/(kg·K)")
        g4.metric("Heat Capacity Ratio", f"{C_p / C_v:.4f}")
        st.divider()

        st.subheader("Simulation Results")
        from web_animation import result_charts
        st.iframe(result_charts(result["histories"]), alt="Mass, internal energy, temperature and pressure versus time")


if mode == "Free Play":
    with st.expander("Tank model and valve assumptions"):
        st.write("The ideal-gas solver advances gas mass and internal energy in a rigid, well-mixed vessel. "
                 "Absolute pressure follows from the gas mass, temperature, and selected volume.")
        st.write("Pressure-driven mode uses two one-way metering valves with a 6 mm equivalent bore and "
                 "a discharge coefficient of 0.72. The slider sets effective open area. Flow can choke "
                 "at the critical pressure ratio and falls to zero when forward pressure head is exhausted. "
                 "Supply and discharge reservoirs have fixed pressures. The equipment elevation shows "
                 "assumed vessel proportions scaled to the selected volume.")
        st.write("Flow detail shows a center-plane estimate of gas speed. The jet entrains nearby gas. "
                 "Flow turns at the far head and returns near the wall. The outlet draws from the tank. "
                 "The field uses the simulated port rates and bulk density. It assumes a quasi-steady, "
                 "axisymmetric flow and does not resolve turbulent eddies, shocks, or local temperature.")
        st.markdown("[Compressible mass-flow relation · NASA Glenn](https://www.grc.nasa.gov/www/k-12/airplane/mflchk.html)")
