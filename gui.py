import tkinter as tk
from tkinter import ttk
from validation import supported_gases
from solver import simulate_tank
from gas_properties import get_gas_properties
from visualization import plot_results
from tkinter import messagebox
import math
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from animation import create_tank_canvas, animate_tank

root = tk.Tk()

root.title("Transient Gas Tank Simulator")
root.geometry("1200x800")

left_frame = tk.Frame(root)
left_frame.pack(side="left", anchor="n")
input_frame = tk.LabelFrame(left_frame, text="Simulation Parameters")
input_frame.pack(side="top", padx=15, pady=15, anchor="n")
graph_frame = tk.LabelFrame(root, text="Simulation Results")
graph_frame.pack(side="right", fill="both", expand=True, padx=15, pady=15)

# These starting values describe air filling a rigid tank with the outlet closed.

tk.Label(input_frame, text="Initial Pressure [kPa]").grid(row=0, column=0)

P_entry = tk.Entry(input_frame)
P_entry.grid(row=0, column=1)
P_entry.insert(0, "100")

tk.Label(input_frame, text="Initial Temperature [K]").grid(row=1, column=0)

T_entry = tk.Entry(input_frame)
T_entry.grid(row=1, column=1)
T_entry.insert(0, "300")

tk.Label(input_frame, text="Tank Volume [m^3]").grid(row=2, column=0)

V_entry = tk.Entry(input_frame)
V_entry.grid(row=2, column=1)
V_entry.insert(0, "0.1")

tk.Label(input_frame, text="Inlet Mass Flow [kg/s]").grid(row=3, column=0)

m_in_entry = tk.Entry(input_frame)
m_in_entry.grid(row=3, column=1)
m_in_entry.insert(0, "0.01")

tk.Label(input_frame, text="Outlet Mass Flow [kg/s]").grid(row=4, column=0)

m_out_entry = tk.Entry(input_frame)
m_out_entry.grid(row=4, column=1)
m_out_entry.insert(0, "0")

tk.Label(input_frame, text="Inlet Temperature [K]").grid(row=5, column=0)

T_in_entry = tk.Entry(input_frame)
T_in_entry.grid(row=5, column=1)
T_in_entry.insert(0, "350")

tk.Label(input_frame, text="Simulation Duration [s]").grid(row=6, column=0)

t_end_entry = tk.Entry(input_frame)
t_end_entry.grid(row=6, column=1)
t_end_entry.insert(0, "10")

tk.Label(input_frame, text="Time Step [s]").grid(row=7, column=0)

dt_entry = tk.Entry(input_frame)
dt_entry.grid(row=7, column=1)
dt_entry.insert(0, "0.01")

tk.Label(input_frame, text="Gas Species").grid(row=8, column=0)

gas_entry = ttk.Combobox(input_frame, values=supported_gases, state="readonly")
gas_entry.grid(row=8, column=1)
gas_entry.set("Air")

def run_simulation():
    gas = gas_entry.get()
    R, C_p, C_v = get_gas_properties(gas)

    try:
        P = float(P_entry.get())
        T = float(T_entry.get())
        V = float(V_entry.get())
        m_in = float(m_in_entry.get())
        m_out = float(m_out_entry.get())
        T_in = float(T_in_entry.get())
        dt = float(dt_entry.get())
        t_end = float(t_end_entry.get())

    except ValueError:
           messagebox.showerror("Invalid Input",
                                "Please enter valid numerical values.")
           return
    values = [P, T, V, m_in, m_out, T_in, dt, t_end]

    for value in values:
           if not math.isfinite(value):
                  messagebox.showerror("Invalid Input",
                                       "All values must be finite")
                  return
    if P<= 0:
            messagebox.showerror("Invalid Input", 
                                 "Pressure must be greater than zero.")
            return   
    if T<= 0:
            messagebox.showerror("Invalid Input", 
                                "Temperature must be greater than zero.")
            return    
    if V<= 0:
            messagebox.showerror("Invalid Input", 
                                "Volume must be greater than zero.")
            return   
    if m_in < 0 or m_out < 0:
        messagebox.showerror("Invalid Input",
                            "Mass flow rates cannot be negative.")
        return
    if T_in<= 0:
            messagebox.showerror("Invalid Input", 
                                "Temperature must be greater than zero.")
            return 
    if dt<= 0:
            messagebox.showerror("Invalid Input", 
                                "Timestep must be greater than zero.")
            return
    if t_end<= 0:
            messagebox.showerror("Invalid Input", 
                                "Simulation Duration must be greater than zero.")
            return
    if dt > t_end:
            messagebox.showerror("Invalid Input",
                                "Timestep cannot exceed simulation duration.")
            return
    
    time_history, mass_history, energy_history, temperature_history, pressure_history, = simulate_tank(P, V, T, R, C_p, C_v, m_in, m_out, T_in, dt, t_end)
    enthalpy_history = []
    for i in range(len(time_history)):
           H = mass_history[i] * C_p * temperature_history[i]
           enthalpy_history.append(H)
    delta_H = enthalpy_history[-1] - enthalpy_history[0]
    enthalpy_label.config(
    text=f"Enthalpy Change: {delta_H:+.2f} kJ"
    )
    fig = plot_results(time_history, mass_history, energy_history, temperature_history, pressure_history)

    for widget in graph_frame.winfo_children():
           widget.destroy()

    canvas = FigureCanvasTkAgg(fig, master=graph_frame)
    canvas.draw()
    canvas.get_tk_widget().pack(fill="both", expand=True)

    animate_tank(tank_canvas,
                time_history,
                mass_history,
                temperature_history,
                pressure_history,
                m_in,
                m_out)

run_button = tk.Button(input_frame, text="Run Simulation", command=run_simulation)
run_button.grid(row=9, column=0, columnspan=2, pady=10)

animation_frame = tk.LabelFrame(left_frame, text="Tank Visulization")
animation_frame.pack(padx=15, pady=5)
tank_canvas = create_tank_canvas(animation_frame)
enthalpy_label = tk.Label(
       animation_frame,
       text = "Enthalpy Change: -- KJ",
       font = ("Arial", 10, "bold")
)
enthalpy_label.pack(pady=5)
root.mainloop()
