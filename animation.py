
import tkinter as tk
import random

def create_tank_canvas(parent):
    canvas = tk.Canvas(parent, width=260, height=340,
                       bg="#f8fafc", highlightthickness=0)
    canvas.pack(padx=5, pady=5)

    # Inlet and outlet pipes
    canvas.create_rectangle(10, 115, 65, 135,
                            fill="#94a3b8", outline="#475569")
    canvas.create_rectangle(195, 115, 250, 135,
                            fill="#94a3b8", outline="#475569")

    # Outer pressure vessel
    canvas.create_oval(55, 20, 205, 100,
                       fill="#94a3b8", outline="#475569", width=2)
    canvas.create_oval(55, 150, 205, 230,
                       fill="#94a3b8", outline="#475569", width=2)
    canvas.create_rectangle(55, 60, 205, 190,
                            fill="#94a3b8", outline="")

    # Inner gas chamber
    canvas.create_oval(65, 30, 195, 100,
                       fill="#dbeafe", outline="")
    canvas.create_oval(65, 150, 195, 220,
                       fill="#dbeafe", outline="")
    canvas.create_rectangle(65, 65, 195, 185,
                            fill="#dbeafe", outline="")

    # Vessel supports
    canvas.create_rectangle(75, 215, 90, 240,
                            fill="#64748b", outline="")
    canvas.create_rectangle(170, 215, 185, 240,
                            fill="#64748b", outline="")
    canvas.create_rectangle(65, 240, 195, 246,
                            fill="#475569", outline="")

    # Pipe labels
    canvas.create_text(30, 100, text="INLET",
                       font=("Arial", 8, "bold"))
    canvas.create_text(230, 100, text="OUTLET",
                       font=("Arial", 8, "bold"))

    # Live readings
    canvas.create_text(130, 265, text="Time: -- s",
                       font=("Arial", 10), tags="time")
    canvas.create_text(130, 285, text="Pressure: -- kPa",
                       font=("Arial", 10), tags="pressure")
    canvas.create_text(130, 305, text="Temperature: -- K",
                       font=("Arial", 10), tags="temperature")
    canvas.create_text(130, 325, text="Mass: -- kg",
                       font=("Arial", 10), tags="mass")

    return canvas


def update_tank(canvas, t, m, T, P):
    canvas.itemconfigure("time", text=f"Time: {t:.2f} s")
    canvas.itemconfigure("pressure", text=f"Pressure: {P:.2f} kPa")
    canvas.itemconfigure("temperature", text=f"Temperature: {T:.2f} K")
    canvas.itemconfigure("mass", text=f"Mass: {m:.4f} kg")


def animate_tank(canvas, time_history, mass_history,
                 temperature_history, pressure_history,
                 m_in, m_out):

    # Cancel previous animation
    previous_job = getattr(canvas, "animation_job", None)

    if previous_job is not None:
        canvas.after_cancel(previous_job)

    canvas.delete("particle")
    canvas.delete("flow")

    m_max = max(mass_history)
    T_initial = temperature_history[0]
    particles = []

    # Scale the particle count to the largest mass in this run.
    n_initial = round(100 * mass_history[0] / m_max)

    for _ in range(n_initial):
        particles.append([
            random.uniform(72, 188),
            random.uniform(65, 185),
            random.uniform(-2, 2),
            random.uniform(-2, 2)
        ])

    # Flow direction indicators
    if m_in > 0:
        canvas.create_line(15, 125, 62, 125,
                           arrow=tk.LAST, fill="#16a34a",
                           width=3, tags="flow")

    if m_out > 0:
        canvas.create_line(198, 125, 245, 125,
                           arrow=tk.LAST, fill="#16a34a",
                           width=3, tags="flow")

    # Limit animation frequency
    stride = max(1, len(time_history) // 300)

    def frame(i):
        t = time_history[i]
        m = mass_history[i]
        T = temperature_history[i]
        P = pressure_history[i]

        update_tank(canvas, t, m, T, P)

        # Target population based on calculated mass
        target = round(100 * m / m_max)

        # Add particles near inlet
        while len(particles) < target:
            particles.append([
                72,
                random.uniform(119, 131),
                random.uniform(1, 3),
                random.uniform(-1, 1)
            ])

        # Remove particles closest to outlet
        while len(particles) > target:
            particle = max(particles, key=lambda p: p[0])
            particles.remove(particle)

        # Temperature-dependent color
        thermal = max(0, min(1, (T - 200) / 300))

        red = int(255 * thermal)
        blue = int(255 * (1 - thermal))

        color = f"#{red:02x}50{blue:02x}"

        # Temperature-dependent representative speed
        speed = (T / T_initial) ** 0.5

        canvas.delete("particle")

        for particle in particles:
            particle[0] += particle[2] * speed
            particle[1] += particle[3] * speed

            # Reflect particles at chamber boundaries
            if particle[0] < 72 or particle[0] > 188:
                particle[2] *= -1
                particle[0] = max(72, min(188, particle[0]))

            if particle[1] < 65 or particle[1] > 185:
                particle[3] *= -1
                particle[1] = max(65, min(185, particle[1]))

            x, y = particle[0], particle[1]

            canvas.create_oval(
                x-2, y-2, x+2, y+2,
                fill=color, outline="",
                tags="particle"
            )

        # Schedule next animation frame
        if i < len(time_history) - 1:
            next_i = min(i + stride, len(time_history) - 1)

            delay = max(1, round(
                (time_history[next_i] - t) * 1000
            ))

            canvas.animation_job = canvas.after(
                delay, frame, next_i
            )

        else:
            canvas.animation_job = None

    frame(0)
