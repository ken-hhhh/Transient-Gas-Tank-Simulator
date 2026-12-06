"""A finite-volume model of the first milliseconds of a methane tank fill."""

from dataclasses import dataclass
import math

import numpy as np


TANK_LENGTH = 1.2  # m
TANK_RADIUS = 0.24  # m
TIP_OFFSET = 0.02  # m, distance by which each spherical end is truncated
INLET_RADIUS = 0.055  # m
INITIAL_PRESSURE = 100_000.0  # Pa absolute
INITIAL_TEMPERATURE = 300.0  # K
GAS_CONSTANT = 518.28  # J/(kg K), methane
GAMMA = 1.30
GRID_SIZE = (44, 17, 17)
FRAME_COUNT = 41


@dataclass(frozen=True)
class FlowFrame:
    time_s: float
    speed: np.ndarray
    pressure: np.ndarray
    temperature: np.ndarray
    mass_kg: float
    energy_j: float
    inlet_mass_kg: float
    inlet_energy_j: float


@dataclass(frozen=True)
class TankRun:
    x_m: np.ndarray
    y_m: np.ndarray
    frames: tuple[FlowFrame, ...]


def tank_radius_at(x_m):
    """Radius of a tank with a cylindrical middle and two rounded ends."""
    end_distance = np.minimum(x_m, TANK_LENGTH - x_m) + TIP_OFFSET
    cap_depth = np.maximum(0, TANK_RADIUS - end_distance)
    return np.sqrt(TANK_RADIUS**2 - cap_depth**2)


def gas_at_rest(pressure, temperature):
    return np.array([pressure / (GAS_CONSTANT * temperature), 0, 0, 0,
                     pressure / (GAMMA - 1)])


def primitives(state):
    density = state[..., 0]
    velocity = state[..., 1:4] / density[..., None]
    pressure = (GAMMA - 1) * (
        state[..., 4] - 0.5 * np.sum(state[..., 1:4] * velocity, axis=-1)
    )
    return velocity, pressure


def wall_masks(cells, axis):
    """Identify the cell on the solid side of each tank wall face."""
    oriented = np.moveaxis(cells, axis, 0)
    solid_end = np.zeros_like(oriented[:1])
    left_fluid = np.concatenate((solid_end, oriented))
    right_fluid = np.concatenate((oriented, solid_end))
    return right_fluid & ~left_fluid, left_fluid & ~right_fluid


def euler_flux(state, axis):
    velocity, pressure = primitives(state)
    normal_speed = velocity[..., axis]
    flux = state * normal_speed[..., None]
    flux[..., axis + 1] += pressure
    flux[..., 4] += pressure * normal_speed
    signal_speed = np.abs(normal_speed) + np.sqrt(GAMMA * pressure / state[..., 0])
    return flux, signal_speed


def face_flux(state, axis, walls, reservoir, inlet):
    oriented = np.moveaxis(state, axis, 0)
    left = np.concatenate((oriented[:1], oriented))
    right = np.concatenate((oriented, oriented[-1:]))
    left_wall, right_wall = walls

    # Reflect the normal momentum at solid walls. The inlet faces see the
    # reservoir state instead, so their mass and energy flux can enter the tank.
    left[left_wall] = right[left_wall]
    left[..., axis + 1][left_wall] *= -1
    right[right_wall] = left[right_wall]
    right[..., axis + 1][right_wall] *= -1
    if axis == 0:
        left[0, inlet] = reservoir

    flux_l, speed_l = euler_flux(left, axis)
    flux_r, speed_r = euler_flux(right, axis)
    signal_speed = np.maximum(speed_l, speed_r)[..., None]
    return 0.5 * (flux_l + flux_r - signal_speed * (right - left))


def simulate_cng_tank(*, inlet_pressure_kpa, inlet_temperature_k, duration_ms):
    """Advance the 3D Euler equations and save the central horizontal cutaway."""
    limits = ((inlet_pressure_kpa, 100, 220), (inlet_temperature_k, 270, 340),
              (duration_ms, 0, 12))
    if not all(math.isfinite(value) and lower <= value <= upper
               for value, lower, upper in limits):
        raise ValueError("Tank controls are outside the supported range.")

    nx, ny, nz = GRID_SIZE
    dx, dy, dz = TANK_LENGTH / nx, 2 * TANK_RADIUS / ny, 2 * TANK_RADIUS / nz
    x_m = (np.arange(nx) + 0.5) * dx
    y_m = (np.arange(ny) + 0.5) * dy - TANK_RADIUS
    z_m = (np.arange(nz) + 0.5) * dz - TANK_RADIUS
    radius_squared = y_m[:, None] ** 2 + z_m[None, :] ** 2
    cells = radius_squared <= tank_radius_at(x_m)[:, None, None] ** 2
    inlet = (radius_squared <= INLET_RADIUS**2) & cells[0]
    walls = [wall_masks(cells, axis) for axis in range(3)]
    initial = gas_at_rest(INITIAL_PRESSURE, INITIAL_TEMPERATURE)
    reservoir = gas_at_rest(1000 * inlet_pressure_kpa, inlet_temperature_k)
    reservoir_sound = math.sqrt(GAMMA * GAS_CONSTANT * inlet_temperature_k)
    state = np.broadcast_to(initial, (*GRID_SIZE, 5)).copy()

    center = nz // 2
    cut = np.s_[:, :, center]
    cell_volume = dx * dy * dz
    inlet_mass = inlet_energy = 0.0
    time_s = 0.0
    frames = []

    output_times = np.linspace(0, duration_ms / 1000, FRAME_COUNT) if duration_ms else [0.]
    velocity, pressure = primitives(state)
    for output_time in output_times:
        while time_s < output_time:
            sound = np.sqrt(GAMMA * pressure / state[..., 0])
            signal = np.maximum(
                np.max(np.abs(velocity) + sound[..., None], axis=(0, 1, 2)), reservoir_sound
            )
            step = min(0.45 / sum(signal / (dx, dy, dz)), output_time - time_s)
            change = np.zeros_like(state)
            for axis, spacing in enumerate((dx, dy, dz)):
                flux = face_flux(state, axis, walls[axis], reservoir, inlet)
                change -= np.moveaxis(np.diff(flux, axis=0), 0, axis) / spacing
                if axis == 0:
                    inlet_mass += flux[0, inlet, 0].sum() * dy * dz * step
                    inlet_energy += flux[0, inlet, 4].sum() * dy * dz * step
            state[cells] += step * change[cells]
            time_s += step
            velocity, pressure = primitives(state)
            if np.any(state[..., 0] <= 0) or not np.all(np.isfinite(pressure) & (pressure > 0)):
                raise ArithmeticError("The flow calculation produced a nonphysical state.")

        speed = np.linalg.norm(velocity[cut], axis=-1)
        temperature = pressure[cut] / (state[..., 0][cut] * GAS_CONSTANT)
        frames.append(FlowFrame(
            time_s=float(output_time),
            speed=np.where(cells[cut], speed, np.nan),
            pressure=np.where(cells[cut], pressure[cut] / 1000, np.nan),
            temperature=np.where(cells[cut], temperature, np.nan),
            mass_kg=float(state[..., 0][cells].sum() * cell_volume),
            energy_j=float(state[..., 4][cells].sum() * cell_volume),
            inlet_mass_kg=float(inlet_mass),
            inlet_energy_j=float(inlet_energy),
        ))
    return TankRun(x_m, y_m, tuple(frames))
