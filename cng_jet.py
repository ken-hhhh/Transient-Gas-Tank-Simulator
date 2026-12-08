"""Reduced-order axisymmetric jet and return flow for the 70 L CNG tank.

The gas-side inlet and internal dome dimensions approximate the reference tank.
The profile combines a Gaussian round jet with an annular return flow. It uses
bulk density at each fill frame and can be scaled by the estimated inlet speed.
"""

from dataclasses import dataclass
from math import exp, log, pi, sqrt

from cng_fill_model import VOLUME_M3


LENGTH_M = 0.80
DOME_LENGTH_M = 0.15
CYLINDER_RADIUS_M = sqrt(VOLUME_M3 / (pi * (LENGTH_M - 2 * DOME_LENGTH_M / 3)))
INLET_DIAMETER_M = 0.016
INLET_AREA_M2 = pi * (INLET_DIAMETER_M / 2) ** 2
JET_SPREAD = 0.094
AXIAL_CELLS = 72
RADIAL_CELLS = 42
LOG_TWO = log(2)


def chamber_radius(x):
    distance_from_end = min(x, LENGTH_M - x)
    dome_position = max(0.0, 1 - distance_from_end / DOME_LENGTH_M)
    return CYLINDER_RADIUS_M * sqrt(max(0.0, 1 - dome_position**2))


def upstream_volume(x):
    """Integrate the cross-section of the two ellipsoidal ends and cylinder."""
    if x > LENGTH_M / 2:
        return VOLUME_M3 - upstream_volume(LENGTH_M - x)
    cap = min(x, DOME_LENGTH_M)
    return pi * CYLINDER_RADIUS_M**2 * (
        cap**2 / DOME_LENGTH_M - cap**3 / (3 * DOME_LENGTH_M**2) + x - cap
    )


def inlet_speed(mass_flow_g_s, mass_kg):
    bulk_density = mass_kg / VOLUME_M3
    return mass_flow_g_s / (1000 * bulk_density * INLET_AREA_M2)


def integrated_flow(samples, radius):
    spacing = radius / RADIAL_CELLS
    cumulative = [0.0]
    for j in range(1, RADIAL_CELLS + 1):
        average = (samples[j - 1] * (j - 1) + samples[j] * j) / 2
        cumulative.append(cumulative[-1] + 2 * pi * spacing**2 * average)
    return cumulative


@dataclass(frozen=True)
class Station:
    x: float
    radius: float
    half_width: float
    axial: tuple[float, ...]
    radial: tuple[float, ...]


def build_field():
    """Calculate the velocity slices for unit gas speed at the inlet."""
    step = LENGTH_M / AXIAL_CELLS
    stations = []
    for i in range(AXIAL_CELLS):
        x = (i + 0.5) * step
        radius = chamber_radius(x)
        # Match the Gaussian profile's momentum integral to the inlet area.
        half_width = (INLET_DIAMETER_M / 2 * sqrt(2 * LOG_TWO)
                      + JET_SPREAD * max(0.0, x - 4 * INLET_DIAMETER_M))
        jet = []
        annulus = []
        for j in range(RADIAL_CELLS + 1):
            relative_radius = j / RADIAL_CELLS
            jet.append(exp(-LOG_TWO * (relative_radius * radius / half_width)**2)
                       * (1 - relative_radius**4))
            annulus.append(relative_radius**2 * (1 - relative_radius**2))

        # The jet transfers its axial momentum to the fluid and wall at the far dome.
        end_fraction = min(1.0, (LENGTH_M - x) / (0.8 * CYLINDER_RADIUS_M))
        taper = end_fraction**2 * (3 - 2 * end_fraction)
        momentum_area = integrated_flow([value**2 for value in jet], radius)[-1]
        forward_scale = taper * sqrt(INLET_AREA_M2 / momentum_area)
        forward = [value * forward_scale for value in jet]

        # The net flow at a station supplies the density rise downstream of it.
        across_plane = INLET_AREA_M2 * (1 - upstream_volume(x) / VOLUME_M3)
        return_scale = (across_plane - integrated_flow(forward, radius)[-1]) / (
            integrated_flow(annulus, radius)[-1]
        )
        axial = tuple(value + return_scale * weight for value, weight in zip(forward, annulus))
        stations.append((x, radius, half_width, axial, integrated_flow(axial, radius)))

    def flow_inside(station, radial_position):
        radius = station[1]
        cumulative = station[4]
        index = min(RADIAL_CELLS, radial_position / radius * RADIAL_CELLS)
        left = min(RADIAL_CELLS - 1, int(index))
        return cumulative[left] + (index - left) * (cumulative[left + 1] - cumulative[left])

    result = []
    for i, (x, radius, half_width, axial, _) in enumerate(stations):
        before = stations[max(0, i - 1)]
        after = stations[min(AXIAL_CELLS - 1, i + 1)]
        radial = [0.0]
        for j in range(1, RADIAL_CELLS):
            r = radius * j / RADIAL_CELLS
            flow_change = (flow_inside(after, r) - flow_inside(before, r)) / (after[0] - before[0])
            volume_accumulation = pi * r**2 * INLET_AREA_M2 / VOLUME_M3
            radial.append(-(flow_change + volume_accumulation) / (2 * pi * r))
        radial.append(0.0)
        result.append(Station(x, radius, half_width, axial, tuple(radial)))
    return tuple(result)
