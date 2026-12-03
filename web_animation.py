
import plotly.graph_objects as go
import random
import math


def create_tank_animation(time_history, mass_history,
                          temperature_history, pressure_history,
                          m_in, m_out, C_p, T_in, energy_history, *,
                          heater_power=None):

    random.seed(42)
    heat_rate = 0.0 if heater_power is None else heater_power

    max_mass = max(mass_history)
    min_temp = min(temperature_history)
    max_temp = max(temperature_history)

    # Limit the number of animation frames
    stride = max(1, math.ceil(len(time_history) / 100))

    indices = list(range(0, len(time_history), stride))

    if indices[-1] != len(time_history) - 1:
        indices.append(len(time_history) - 1)

    # Generate particle positions
    positions = [
        (random.uniform(1.2, 3.8),
         random.uniform(1.2, 4.8))
        for _ in range(150)
    ]

    def create_frame(i):

        mass = mass_history[i]
        T = temperature_history[i]
        P = pressure_history[i]
        t = time_history[i]

        # Particle count represents relative gas density
        count = max(1, int(150 * mass / max_mass))

        # Particle color represents temperature
        if max_temp > min_temp:
            ratio = (T - min_temp) / (max_temp - min_temp)
        else:
            ratio = 0.5

        red = int(40 + 215 * ratio)
        blue = int(255 - 215 * ratio)

        color = f"rgb({red}, 70, {blue})"

        x = [positions[j][0] for j in range(count)]
        y = [positions[j][1] for j in range(count)]

        return go.Scatter(
            x=x,
            y=y,
            mode="markers",
            marker=dict(size=6, color=color),
            hoverinfo="skip"
        )



    def readings(i):

        t = time_history[i]
        m = mass_history[i]
        T = temperature_history[i]
        P = pressure_history[i]
        U = energy_history[i]

        # Mass balance
        dm_dt = m_in - m_out
        delta_m = m - mass_history[0]

        # Specific enthalpies [kJ/kg]
        h_in = C_p * T_in
        h_out = C_p * T

        # Energy transfer rates [kW]
        energy_in = m_in * h_in
        energy_out = m_out * h_out

        dE_dt = heat_rate + energy_in - energy_out

        # The balance above is a rate in kW. This difference is energy stored since t = 0, in kJ.
        delta_U = U - energy_history[0]

        return (
            f"<b>THERMODYNAMIC STATE</b><br><br>"
            f"Time: {t:.2f} s<br>"
            f"Pressure: {P:.2f} kPa<br>"
            f"Temperature: {T:.2f} K<br>"
            f"Mass: {m:.4f} kg<br>"
            f"Internal Energy: {U:.2f} kJ<br><br>"

            f"<b>MASS BALANCE</b><br><br>"
            f"dm/dt = ṁ<sub>i</sub> − ṁ<sub>e</sub><br>"
            f"= {m_in:.4f} − {m_out:.4f}<br>"
            f"<b>= {dm_dt:+.4f} kg/s</b><br><br>"
            f"Δm = {delta_m:+.4f} kg<br><br>"

            f"<b>ENERGY BALANCE</b><br><br>"
            f"dE/dt = Q̇ − Ẇ + ṁ<sub>i</sub>h<sub>i</sub>"
            f" − ṁ<sub>e</sub>h<sub>e</sub><br>"
            f"= {heat_rate:.3f} − 0 + {energy_in:.3f}"
            f" − {energy_out:.3f}<br>"
            f"<b>= {dE_dt:+.3f} kW</b><br><br>"

            f"Inlet enthalpy: {h_in:.2f} kJ/kg<br>"
            f"Outlet enthalpy: {h_out:.2f} kJ/kg<br>"
            f"ΔU = {delta_U:+.3f} kJ"
        )



    fig = go.Figure(data=[create_frame(0)])

    # Tank body
    fig.add_shape(
        type="rect",
        x0=1, y0=1,
        x1=4, y1=5,
        line=dict(color="#64748b", width=5),
        fillcolor="#dbeafe",
        layer="below"
    )

    # Inlet pipe
    fig.add_shape(
        type="rect",
        x0=0, y0=2.8,
        x1=1, y1=3.2,
        fillcolor="#94a3b8",
        line=dict(color="#64748b")
    )

    # Outlet pipe
    fig.add_shape(
        type="rect",
        x0=4, y0=2.8,
        x1=5, y1=3.2,
        fillcolor="#94a3b8",
        line=dict(color="#64748b")
    )

    fig.add_annotation(
        x=0.5, y=3.5,
        text="INLET",
        showarrow=False
    )

    fig.add_annotation(
        x=4.5, y=3.5,
        text="OUTLET",
        showarrow=False
    )

    # Active inlet flow
    if m_in > 0:
        fig.add_annotation(
            x=1, y=3,
            ax=0.1, ay=3,
            axref="x", ayref="y",
            showarrow=True,
            arrowhead=3,
            arrowwidth=3,
            arrowcolor="green"
        )

    # Active outlet flow
    if m_out > 0:
        fig.add_annotation(
            x=4.9, y=3,
            ax=4, ay=3,
            axref="x", ayref="y",
            showarrow=True,
            arrowhead=3,
            arrowwidth=3,
            arrowcolor="green"
        )

    if heater_power is not None:
        heater_color = "#fbbf24" if heat_rate > 0 else "#94a3b8"
        fig.add_shape(
            type="rect", x0=1.65, x1=3.35, y0=0.04, y1=0.45,
            line=dict(color=heater_color, width=2), fillcolor="#292524"
        )
        fig.add_annotation(
            x=2.5, y=0.245, text=f"HEATER · {heat_rate:.2f} kW",
            showarrow=False, font=dict(color=heater_color, size=11)
        )
        if heat_rate > 0:
            fig.add_annotation(
                x=2.5, y=1, ax=2.5, ay=0.45, axref="x", ayref="y",
                showarrow=True, arrowhead=3, arrowwidth=3, arrowcolor=heater_color
            )

    # Configure tank layout and animation controls
    fig.update_layout(
        title_text="",
        height=650,
        margin=dict(t=30, b=110, l=20, r=20),
        showlegend=False,

        paper_bgcolor="#171717",
        plot_bgcolor="#171717",
        font=dict(color="#e2e8f0"),

        xaxis=dict(
            domain=[0.48, 1.0],
            range=[-0.5, 5.5],
            visible=False,
            fixedrange=True,
            constrain="domain"
        ),

        yaxis=dict(
            range=[-0.2 if heater_power is not None else 0.5, 5.5],
            visible=False,
            fixedrange=True,
            scaleanchor="x",
            constrain="domain"
        ),

        updatemenus=[
            dict(
                type="buttons",
                direction="left",
                x=0.02,
                y=-0.05,
                xanchor="left",
                yanchor="top",

                bgcolor="#1e293b",
                bordercolor="#60a5fa",
                font=dict(color="#60a5fa", size=16),
                showactive=False,

                buttons=[
                    dict(
                        label="Play",
                        method="animate",
                        args=[None, {
                            "frame": {
                                "duration": 100,
                                "redraw": True
                            },
                            "transition": {"duration": 0},
                            "fromcurrent": True
                        }]
                    ),

                    dict(
                        label="Pause",
                        method="animate",
                        args=[[None], {
                            "frame": {
                                "duration": 0,
                                "redraw": False
                            },
                            "transition": {"duration": 0},
                            "mode": "immediate"
                        }]
                    )
                ]
            )
        ],

        sliders=[
            dict(
                active=0,
                x=0.30,
                len=0.70,
                y=-0.05,
                yanchor="top",
                currentvalue={"prefix": "Time [s]: "},

                steps=[
                    dict(
                        label=f"{time_history[i]:.2f}",
                        method="animate",
                        args=[[str(i)], {
                            "mode": "immediate",
                            "frame": {
                                "duration": 0,
                                "redraw": True
                            },
                            "transition": {"duration": 0}
                        }]
                    )
                    for i in indices
                ]
            )
        ]
    )


    # Preserve the device and flow annotations across animation frames.
    static_annotations = [
        a.to_plotly_json()
        for a in fig.layout.annotations
    ]

    # Position thermodynamic readings on the left
    def balance_panel(i):
        return dict(
            x=0.02,
            y=0.98,
            xref="paper",
            yref="paper",
            xanchor="left",
            yanchor="top",
            align="left",
            showarrow=False,
            text=readings(i),
            font=dict(size=14, color="#e2e8f0")
        )

    # Display the initial readings
    fig.add_annotation(**balance_panel(0))

    # Generate animation frames
    fig.frames = [
        go.Frame(
            name=str(i),
            data=[create_frame(i)],
            traces=[0],
            layout=go.Layout(
                annotations=static_annotations
                + [balance_panel(i)]
            )
        )
        for i in indices
    ]

    return fig
