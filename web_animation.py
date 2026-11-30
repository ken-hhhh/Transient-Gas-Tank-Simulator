
import plotly.graph_objects as go
import random
import math


def create_tank_animation(time_history, mass_history,
                          temperature_history, pressure_history,
                          m_in, m_out):

    random.seed(42)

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
        return (
            f"Time: {time_history[i]:.2f} s<br>"
            f"Pressure: {pressure_history[i]:.2f} kPa<br>"
            f"Temperature: {temperature_history[i]:.2f} K<br>"
            f"Mass: {mass_history[i]:.4f} kg"
        )

    frames = []

    for i in indices:
        frames.append(
            go.Frame(
                data=[create_frame(i)],
                name=str(i),
                layout=go.Layout(title_text=readings(i))
            )
        )

    fig = go.Figure(
        data=[create_frame(0)],
        frames=frames
    )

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

    fig.update_layout(
        title=dict(
            text=readings(0),
            x=0.5,
            font=dict(size=14)
        ),
        height=600,
        margin=dict(t=120, b=100, l=20, r=20),
        showlegend=False,

        xaxis=dict(
            range=[-0.5, 5.5],
            visible=False,
            fixedrange=True
        ),

        yaxis=dict(
            range=[0.5, 5.5],
            visible=False,
            fixedrange=True,
            scaleanchor="x"
        ),

        updatemenus=[
            dict(
                type="buttons",
                direction="left",
                x=0.1,
                y=-0.05,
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
                            "frame": {"duration": 0},
                            "mode": "immediate"
                        }]
                    )
                ]
            )
        ],

        sliders=[
            dict(
                active=0,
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

    return fig
