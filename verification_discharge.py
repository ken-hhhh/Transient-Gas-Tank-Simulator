from solver import simulate_tank
from gas_properties import get_gas_properties

gas = "Air"
R, C_p, C_v = get_gas_properties(gas)

P = 100
V = 0.1
T = 300

m_in = 0
m_out = 0.005
T_in = 350

gamma = C_p/C_v

dt = 0.01
t_end = 10

m_initial = (P * V) / (R * T)
U_initial = (m_initial * C_v * T)

m_exact = m_initial - m_out * t_end
# For adiabatic discharge, temperature falls as the remaining mass fraction decreases.
T_exact = T * (m_exact / m_initial) ** (gamma -1)
U_exact = m_exact * C_v * T_exact
P_exact = (m_exact * R * T_exact) / (V)

time_history, mass_history, energy_history, temperature_history, pressure_history, = simulate_tank(P, V ,T, R, C_p, C_v, m_in, m_out, T_in, dt, t_end)

T_numerical = temperature_history[-1]
m_numerical = mass_history[-1]
U_numerical = energy_history[-1]
P_numerical = pressure_history[-1]

T_error = abs((T_numerical - T_exact) / T_exact) * 100
m_error = abs((m_numerical - m_exact) / m_exact) * 100
U_error = abs((U_numerical - U_exact) / U_exact) * 100
P_error = abs((P_numerical - P_exact) / P_exact) * 100

print(f"Final simulation time: {time_history[-1]} s")
print(f"Mass error: {m_error:.8f}%")
print(f"Energy error: {U_error:.8f}%")
print(f"Temperature error: {T_error:.8f}%")
print(f"Pressure error: {P_error:.8f}%")