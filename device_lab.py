"""Interactive steady-flow experiments alongside the transient receiver."""

import streamlit as st

from device_view import render_device
from steady_flow import DEVICES, Inlet, solve_device
from validation import supported_gases


def device_settings(kind, settings):
    common = {"pressure_ratio": settings["ratio"] / 100}
    if kind == "Turbine":
        return dict(common, efficiency=settings["turbine_eff"] / 100)
    if kind == "Throttle":
        return dict(common, real_gas=settings["throttle_model"] == "Real gas")
    if kind == "Nozzle":
        return dict(common, inlet_mach=settings["nozzle_mach"])
    return dict(inlet_mach=settings["diffuser_mach"], speed_ratio=settings["exit_speed"] / 100,
                efficiency=settings["diffuser_eff"] / 100)


def inlet_controls(last_run, settings):
    gases = [*supported_gases, "Methane"]
    for field in ("gas", "pressure", "temperature"):
        st.session_state.setdefault(f"lab_{field}", settings[field])
    if last_run:
        p, t = last_run["histories"][4][-1], last_run["histories"][3][-1]
        valid = 10 <= p <= 20000 and 250 <= t <= 900
        if st.button("Use last Free Play state", width="stretch", disabled=not valid):
            st.session_state.lab_gas = last_run["gas"]
            st.session_state.lab_pressure = p
            st.session_state.lab_temperature = t
        if valid:
            st.caption(f'{last_run["gas"]} · {p:.2f} kPa · {t:.2f} K. Copies the final gas state once.')
        else:
            st.caption("The last tank state falls outside the lab range of 10–20,000 kPa and 250–900 K.")
    gas = st.selectbox("Gas", gases, key="lab_gas")
    pressure = st.number_input("Inlet pressure [kPa abs]", 10., 20000., step=25., key="lab_pressure")
    temperature = st.number_input("Inlet temperature [K]", 250., 900., step=5., key="lab_temperature")
    throttle = settings["device"] == "Throttle"
    mass_flow = st.number_input(
        "Full-open flow [kg/s]" if throttle else "Mass flow [kg/s]",
        0.001, 5., settings["mass_flow"], step=0.01, format="%.3f", key="lab_mass_flow",
        help="Flow at 100% opening for the selected inlet and outlet pressures." if throttle else None,
    )
    settings.update(gas=gas, pressure=pressure, temperature=temperature, mass_flow=mass_flow)
    return Inlet(gas, pressure, temperature, mass_flow)


def device_controls(kind, settings, inlet):
    st.subheader(kind + " settings")
    if kind != "Diffuser":
        name = "Back pressure" if kind == "Nozzle" else "Outlet pressure"
        settings["ratio"] = st.slider(f"{name} [% of inlet]", 10, 95, settings["ratio"],
                                      key="lab_ratio")
        st.caption(f"{name} = {inlet.pressure * settings['ratio'] / 100:,.2f} kPa absolute")
    if kind == "Turbine":
        settings["turbine_eff"] = st.slider("Isentropic efficiency [%]", 40, 100,
                                             settings["turbine_eff"], key="lab_turbine_eff")
        settings["operating_time"] = st.number_input(
            "Operating time [s]", 1, 3600, settings.get("operating_time", 10), key="lab_operating_time",
            help="Time at steady flow. Doubling the time doubles total shaft work at the same power.",
        )
    elif kind == "Nozzle":
        settings["nozzle_mach"] = st.slider("Inlet Mach number", 0.05, 0.60,
                                           settings["nozzle_mach"], 0.05, key="lab_nozzle_mach")
    elif kind == "Diffuser":
        settings["diffuser_mach"] = st.slider("Inlet Mach number", 0.10, 0.95,
                                             settings["diffuser_mach"], 0.05, key="lab_diffuser_mach")
        settings["exit_speed"] = st.slider("Exit speed [% of inlet]", 10, 95, settings["exit_speed"],
                                           key="lab_exit_speed")
        settings["diffuser_eff"] = st.slider("Diffuser efficiency [%]", 40, 100,
                                             settings["diffuser_eff"], key="lab_diffuser_eff")
    else:
        settings["throttle_model"] = st.segmented_control(
            "Property model", ["Ideal gas", "Real gas"], default=settings["throttle_model"],
            required=True, key="lab_throttle_model",
        )


def show_balance(kind, inlet, result, real_gas):
    with st.expander("Energy balance and assumptions"):
        st.write("The inlet and outlet carry the same mass flow. Each device is steady and adiabatic "
                 "with negligible elevation change. Shaft work is positive out.")
        st.latex(r"\Delta h + \frac{V_2^2-V_1^2}{2000} + w_{\rm out} = 0 \quad [\mathrm{kJ/kg}]")
        work = result.shaft_power / inlet.mass_flow
        st.write(f"Enthalpy change {result.delta_h:+.3f} kJ/kg, kinetic energy change "
                 f"{result.delta_ke:+.3f} kJ/kg, specific shaft work {work:.3f} kJ/kg.")
        reference = " at full opening" if kind == "Throttle" else ""
        st.write(f"Entropy generation rate{reference} {max(0., result.delta_s) * inlet.mass_flow * 1000:.3f} W/K.")
        if kind == "Throttle":
            st.latex(r"\dot m = \frac{\text{opening (\%)}}{100}\,\dot m_{\rm full}, \qquad h_2=h_1")
            st.write("The model assumes a linear valve at fixed inlet and outlet pressures. "
                     "The full-open flow is specified for those conditions. The gap, mass flow and "
                     "entropy generation rate scale with opening. The per-kilogram values apply only "
                     "while gas is flowing.")
        if real_gas:
            st.write("CoolProp calculates the outlet state at the specified pressure and inlet enthalpy.")
        else:
            st.write("The ideal-gas model holds specific heats at their 300 K values and assumes a single gas phase.")
        if result.stations:
            a, b = result.stations[0], result.stations[-1]
            st.write(f"Continuity sets the required flow area from A = ṁ/(ρV). "
                     f"The area changes from {a.area_cm2:.3f} to {b.area_cm2:.3f} cm². "
                     "The section assumes a smooth axial speed profile between the calculated endpoints.")
            if kind == "Nozzle":
                st.write("Isentropic, converging passage. The exit reaches Mach 1 at the critical pressure. "
                         "Further expansion outside the nozzle is excluded.")
            else:
                st.write("Subsonic diffuser. Efficiency is the isentropic enthalpy rise to the actual "
                         "outlet pressure divided by the actual enthalpy rise.")
        else:
            st.write("The inlet and outlet kinetic energy difference is neglected. The cutaway illustrates "
                     "the flow path. Blade speed and local valve velocities are schematic.")
            if kind == "Turbine":
                st.latex(r"\eta_t = \frac{h_1-h_2}{h_1-h_{2s}}, \qquad w_{\rm out}=h_1-h_2")
                st.latex(r"\dot W_{\rm out}=\dot m\,w_{\rm out}, \qquad W_{\rm out}=\dot W_{\rm out}\,\Delta t")
                st.write("With the same gas, inlet state, pressure ratio and efficiency, each kilogram "
                         "delivers the same work. Doubling mass flow doubles shaft power and the total "
                         "work produced over the same operating time.")
        st.markdown("[Steady-flow energy equations · BCcampus](https://pressbooks.bccampus.ca/thermo1/chapter/key-equations-5/)")


def show_device_lab(last_run):
    # Keep controls when Streamlit removes widgets for a different device.
    initial = st.query_params.get("device", "").capitalize()
    settings = st.session_state.setdefault("lab_settings", dict(
        device=initial if initial in DEVICES else "Turbine",
        gas="Air", pressure=500., temperature=350., mass_flow=0.1,
        ratio=50, turbine_eff=85, throttle_model="Ideal gas", nozzle_mach=0.15,
        diffuser_mach=0.75, exit_speed=35, diffuser_eff=85,
    ))
    kind = st.segmented_control("Steady-flow device", DEVICES, default=settings["device"],
                                required=True, key="lab_device", label_visibility="collapsed")
    settings["device"] = kind
    with st.sidebar:
        st.header("Device inlet")
        inlet = inlet_controls(last_run, settings)
        device_controls(kind, settings, inlet)
        if kind == "Throttle":
            st.caption("Use − and + beside the valve to change the opening in 5% steps. "
                       "The outlet pressure is set separately.")
        else:
            st.caption("Changes update immediately. The inlet stays fixed during each experiment.")
    try:
        options = device_settings(kind, settings)
        result = solve_device(kind, inlet, **options)
    except ValueError as error:
        st.error(f"Unable to calculate this gas state. {error}")
        return

    view = render_device(kind, inlet, result, options, operating_time=settings.get("operating_time"))
    st.iframe(view, alt="Throttle valve controls, flow and gas states" if kind == "Throttle"
              else f"{kind} flow and inlet and outlet states")
    with st.expander("Compare all four devices at this inlet"):
        if kind == "Throttle":
            st.caption(f"All four devices use the full-open reference flow of {inlet.mass_flow:.3f} kg/s here.")
        st.caption("The turbine and throttle share the outlet pressure setting. The nozzle uses it as "
                   "back pressure. The diffuser calculates its outlet pressure from the speed reduction.")
        rows = ["| Device | Outlet [kPa abs] | Outlet [K] | Δh [kJ/kg] | ΔKE [kJ/kg] | Shaft power [kW] |",
                "|:--|--:|--:|--:|--:|--:|"]
        for name in DEVICES:
            try:
                other = result if name == kind else solve_device(name, inlet, **device_settings(name, settings))
            except ValueError:
                st.warning(f"{name} is outside the property model range for this inlet.")
                continue
            label = f"Throttle ({settings['throttle_model'].lower()})" if name == "Throttle" else name
            rows.append(f"| {label} | {other.outlet_pressure:,.2f} | {other.outlet_temperature:.2f} "
                        f"| {other.delta_h:+.3f} | {other.delta_ke:+.3f} | {other.shaft_power:.3f} |")
        st.markdown("\n".join(rows))
    show_balance(kind, inlet, result, options.get("real_gas", False))
