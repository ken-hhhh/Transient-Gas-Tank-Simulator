

def calculate_balance(m_in, m_out, C_p, T_in, T):
    h_in = C_p * T_in
    h_out = C_p * T

    mass_rate = m_in - m_out

    energy_in = m_in * h_in
    energy_out = m_out * h_out

    # For an adiabatic tank, the net enthalpy flow gives the rate of change of U.
    energy_rate = energy_in - energy_out

    return mass_rate, energy_in, energy_out, energy_rate