from matplotlib import pyplot as plt

from validation import get_positive_float
from validation import get_nonnegative_float
from validation import get_valid_timestep
from validation import get_valid_gas
from solver import simulate_tank
from visualization import plot_results

# Define Variables P, V, R, T

gas, R, C_p, C_v = get_valid_gas("Enter gas species: ")

P = get_positive_float("What's initial Pressure?[kPa]: ")    # Pressure in KPa
T = get_positive_float("What's initial Temperature? [K]: ") # Temperature in Kelvin
V = get_positive_float("What's initial Volume? [m^3]: ")                     # Volume in cubic meters

t_end = get_positive_float("Enter desired duration of filling/emptying: ")                  # Simulation end time [s]
dt = get_valid_timestep("Enter desired dt [s]: ", t_end)                   # Time step [s]

# Set either flow rate to zero to close that side of the tank.
m_in = get_nonnegative_float("Enter desired inlet mass flow rate [kg/s]: ")                   # kg/s
m_out = get_nonnegative_float("Enter desired outlet mass flow rate [kg/s]: ")                   # kg/s
T_in = get_positive_float("Enter desired incoming gas temperature [K]: ")            # K, inlet gas temperature

histories = simulate_tank(P, V, T, R, C_p, C_v, m_in, m_out, T_in, dt, t_end)
times, masses, energies, temperatures, pressures = histories
print(f"Final state at {times[-1]:g} s")
print(f"Mass: {masses[-1]:.4f} kg")
print(f"Internal energy: {energies[-1]:.2f} kJ")
print(f"Temperature: {temperatures[-1]:.2f} K")
print(f"Pressure: {pressures[-1]:.2f} kPa")

# Use a pyplot figure so the command-line run opens the results window.
plot_results(*histories, figure=plt.figure(figsize=(8, 6)))
plt.show()
