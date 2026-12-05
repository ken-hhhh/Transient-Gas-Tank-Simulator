from matplotlib.figure import Figure

def plot_results(time_history, mass_history, energy_history, temperature_history, pressure_history,
                 *, figure=None):
    fig = Figure(figsize=(8, 6)) if figure is None else figure

    # 1. Mass
    ax1 = fig.add_subplot(2, 2, 1)
    ax1.plot(time_history, mass_history)
    ax1.set_xlabel("Time [s]")
    ax1.set_ylabel("Mass [kg]")
    ax1.set_title("Tank Mass vs. Time")
    ax1.grid(True)

    # 2. Energy
    ax2 = fig.add_subplot(2, 2, 2)
    ax2.plot(time_history, energy_history)
    ax2.set_xlabel("Time [s]")
    ax2.set_ylabel("Energy [kJ]")
    ax2.set_title("Internal Energy vs. Time")
    ax2.grid(True)

    # 3. Temperature
    ax3 = fig.add_subplot(2, 2, 3)
    ax3.plot(time_history, temperature_history)
    ax3.set_xlabel("Time [s]")
    ax3.set_ylabel("Temperature [K]")
    ax3.set_title("Temperature vs. Time")
    ax3.grid(True)

    # 4. Pressure
    ax4 = fig.add_subplot(2, 2, 4)
    ax4.plot(time_history, pressure_history)
    ax4.set_xlabel("Time [s]")
    ax4.set_ylabel("Pressure [kPa]")
    ax4.set_title("Pressure vs. Time")
    ax4.grid(True)

    fig.tight_layout()
    return fig
