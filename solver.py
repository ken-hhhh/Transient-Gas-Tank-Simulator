def simulate_tank(P, V, T, R, C_p, C_v, m_in, m_out, T_in, dt, t_end, *, heat_rate=0.0):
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

    return time_history, mass_history, energy_history, temperature_history, pressure_history
