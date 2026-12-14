def simulate_tank(P, V, T, R, C_p, C_v, m_in, m_out, T_in, dt, t_end, *, heat_rate=0.0, valves=None, port_history=None):
    """Simulate a rigid tank with a constant heat input rate in kW."""
    m = (P * V) / (R * T)
    t = 0
    u = C_v * T
    U = m * u

    time_history = [t]
    mass_history = [m]
    energy_history = [U]
    temperature_history = [T]
    pressure_history = [P]


    while t < t_end:
        dt_actual = min(dt, t_end - t)
        if valves is not None:
            gamma = C_p / C_v
            m_in, m_out = valves.rates(P, T, T_in, R, gamma)
            # With U = P V Cv/R, each port can only supply its available pressure head.
            # Limit the step-average flux near equalization to land on the boundary.
            m_in = min(m_in, max(0.0, valves.supply_kpa - P) * V / (gamma * R * T_in * dt_actual))
            m_out = min(m_out, max(0.0, P - valves.exhaust_kpa) * V / (gamma * R * T * dt_actual))
        m_new = m + (m_in - m_out) * dt_actual
        if m_new <= 0:
            print("Tank depleted. Simulation stopped.")
            break

        h_in = C_p * T_in
        # The tank is well mixed, so gas exits at the current tank temperature.
        h_out = C_p * T

        dU = (heat_rate + m_in * h_in - m_out * h_out) * dt_actual
        U_new = U + dU
        if U_new <= 0:
            print("Invalid internal energy. Simulation stopped.")
            break

        if port_history is not None:
            port_history.append((m_in, m_out))
        m = m_new
        U = U_new
        t += dt_actual

        T = U / (m * C_v)
        P = (m * R * T) / V

        time_history.append(t)
        mass_history.append(m)
        energy_history.append(U)
        temperature_history.append(T)
        pressure_history.append(P)

    if port_history is not None:
        final_rates = valves.rates(P, T, T_in, R, C_p / C_v) if valves else (m_in, m_out)
        port_history.append(final_rates)

    return time_history, mass_history, energy_history, temperature_history, pressure_history
