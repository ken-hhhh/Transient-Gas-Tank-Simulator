"""Meridional flow visualization for the bulk receiver. SI units throughout.

A confined round jet entrains resident gas. Its excess axial flux returns in
an annulus; the outlet draws gas from an increasingly narrow capture region.
The field supplies exactly the section flux required for uniform density change.
Color shows local mean speed. Virtual pathlines make direction visible.
"""

import base64
from functools import lru_cache
from io import BytesIO
from math import ceil, pi

import numpy as np
from PIL import Image, ImageDraw

from rig_physics import BORE_M


def receiver_dimensions(volume):
    diameter = (4 * volume / (pi * (1.8 + 4 * 0.36 / 3))) ** (1 / 3)
    return 2.52 * diameter, diameter


# x is measured along the cylinder, a = signed radius / local vessel radius.
# Sample away from the mathematical tips, where a finite nozzle replaces the cap.
NX, NA = 145, 81
X = (np.arange(NX) + 0.5) / NX
RADIAL_STRETCH = 1.6
_grid = np.linspace(-1, 1, NA)
A = np.sign(_grid) * abs(_grid)**RADIAL_STRETCH
XX, AA = np.meshgrid(X, A)
CAP = 0.36 / 2.52
WIDTH, HEIGHT = 512, 204


def radius_ratio(x):
    cap = np.maximum(0, 1 - np.minimum(x, 1 - x) / CAP)
    return np.sqrt(np.maximum(0, 1 - cap**2))


def upstream_fraction(x):
    distance = np.minimum(x, 1 - x)
    cap = np.minimum(distance, CAP)
    volume = (cap**2 / CAP - cap**3 / (3 * CAP**2) + distance - cap) / (1 - 2 * CAP / 3)
    return np.where(x <= 0.5, volume, 1 - volume)


def normalized_flux(profile):
    """Normalize a sampled speed profile to one unit of axial volume flow."""
    middle = NA // 2
    radial = A[middle:, None]
    integrand = 2 * radial * profile[middle:]
    increments = 0.5 * np.diff(radial, axis=0) * (integrand[1:] + integrand[:-1])
    flux = np.vstack([np.zeros_like(X), np.cumsum(increments, axis=0)])
    full = np.concatenate([flux[:0:-1], flux])
    return full / flux[-1], profile / flux[-1]


def gaussian_flux(s, k):
    return normalized_flux(np.exp(-s / k) - np.exp(-1 / k))


@lru_cache(maxsize=8)
def velocity_basis(volume):
    """Velocities dx/dt, da/dt per m³/s for each port. x spans [0, 1]."""
    length, diameter = receiver_dimensions(volume)
    radius = radius_ratio(X) * diameter / 2
    area = pi * radius**2
    fraction = upstream_fraction(X)
    s = AA**2
    nozzle = min(BORE_M / 2, diameter / 4)
    # A round jet's half-velocity radius grows approximately linearly after its core.
    half_width = nozzle * np.sqrt(np.log(2) / 2) + 0.094 * np.maximum(0, X * length - 6 * nozzle)
    jet, jet_gradient = gaussian_flux(s, np.minimum(1.0, (half_width / radius)**2 / np.log(2)))
    annulus, annulus_gradient = normalized_flux(6 * s * (1 - s))
    head = np.clip((1 - X) * length / (0.9 * diameter / 2), 0, 1)
    jet_flux = (np.sqrt(2 / np.log(2)) * half_width / nozzle) * head**2 * (3 - 2 * head)
    inlet = jet_flux * jet + (1 - fraction - jet_flux) * annulus
    inlet_gradient = jet_flux * jet_gradient + (1 - fraction - jet_flux) * annulus_gradient
    # Suction is distributed through the bulk and contracts close to the exit.
    capture_width = np.hypot((1 - X) * length, nozzle)
    sink, sink_gradient = gaussian_flux(s, np.minimum(2, (capture_width / radius)**2))
    fields = []
    for cumulative, gradient, accumulation in (
        (inlet, inlet_gradient, 1), (fraction * sink, fraction * sink_gradient, -1)
    ):
        vx = gradient / (area * length)
        # Continuity for a moving ring of constant a. The second term accounts
        # for bulk compression (or expansion) within that ring.
        radial_flux = -np.gradient(cumulative, X * length, axis=1) - accumulation * s * area / volume
        va = np.divide(radial_flux, 2 * AA * area, out=np.zeros_like(vx), where=AA != 0)
        va[[0, -1]] = 0
        fields.extend((vx, va))
    return tuple(fields)


def sample(field, x, a):
    col = np.clip(x * NX - 0.5, 0, NX - 1.000001)
    row = np.clip((np.sign(a) * abs(a)**(1 / RADIAL_STRETCH) + 1) * (NA - 1) / 2, 0, NA - 1.000001)
    i, j = col.astype(int), row.astype(int)
    fx, fy = col - i, row - j
    return ((1 - fy) * ((1 - fx) * field[j, i] + fx * field[j, i+1])
            + fy * ((1 - fx) * field[j+1, i] + fx * field[j+1, i+1]))


def wall_slope(x):
    # d(radius / barrel radius) / d(x / overall length)
    tip = np.maximum(0, 1 - np.minimum(x, 1 - x) / CAP)
    return np.sign(0.5 - x) * tip / (CAP * np.maximum(radius_ratio(x), 0.02))


# Speed in m/s. Fixed across frames so a fading jet means the flow is slowing.
SPEED_LEVELS = np.array([0, 0.03, 0.3, 3, 30, 300])
SPEED_RGB = np.array([[15,33,45], [20,49,66], [22,79,106],
                      [27,126,149], [87,196,180], [245,221,147]])


@lru_cache(maxsize=4)
def section_vectors(volume):
    y, x = np.ogrid[:HEIGHT, :WIDTH]
    x = (x + 0.5) / WIDTH
    r = radius_ratio(x)
    a = ((2 * y + 1) / HEIGHT - 1) / r
    length, diameter = receiver_dimensions(volume)
    basis = velocity_basis(volume)
    vectors = []
    for vx, va in (basis[:2], basis[2:]):
        dx = sample(vx, x, a)
        dr = r * sample(va, x, a) + a * wall_slope(x) * dx
        vectors.extend((length * dx, diameter / 2 * dr))
    return np.abs(a) <= 1, vectors


class FlowSlice:
    def __init__(self, volume, previous=None):
        self.volume = volume
        self.basis = velocity_basis(volume)
        self.random = np.random.default_rng(310)
        self.x, self.a = self.seed(900)
        self.age = self.random.random(len(self.x))
        if previous is not None:
            self.x, self.a, self.age = (values.copy() for values in previous[:3])
            self.random.bit_generator.state = previous[3]
        self.history = np.tile([self.x, self.a], (4, 1, 1))
        self.flux = (0., 0.)

    def seed(self, count):
        x = self.random.uniform(0.002, 0.998, count)
        a = self.random.uniform(-0.995, 0.995, count)
        # Add extra samples near the thin inlet shear layer.
        a[:count//5] *= 0.16
        return x, a

    def advance(self, dt, inlet, outlet):
        """Track samples through the mean field using midpoint path integration."""
        self.flux = inlet, outlet
        if dt <= 0 or inlet + outlet == 0:
            self.history[:] = [self.x, self.a]
            return
        ix, ia, ox, oa = self.basis
        # Interpolate both velocity components with the same grid lookup.
        velocity = inlet * ix + outlet * ox + 1j * (inlet * ia + outlet * oa)
        # The camera exposure is short so fast paths remain readable. Save a
        # few successive positions to capture turning near a head or an outlet.
        exposure = min(dt, 0.014, 0.0015 * self.volume / (inlet + outlet))
        rate = (inlet + outlet) / self.volume
        self.age += dt * rate * 2
        replant = self.age >= 1
        count = np.count_nonzero(replant)
        self.x[replant], self.a[replant] = self.seed(count)
        self.age[replant] %= 1
        self.history[:] = [self.x, self.a]
        # Seed the inlet continuously during a fill so the fastest core stays
        # visible after the resident samples have been swept out of it.
        birth = np.zeros(len(self.x))
        if inlet > 0:
            core = velocity.real[NA//2, :int(0.85*NX)]
            transit = np.sum(1 / np.maximum(core, 1e-12)) / NX
            count = min(len(self.x)//6, self.random.poisson(min(180, 12 * dt / transit)))
            slots = self.random.choice(len(self.x), count, replace=False)
            self.x[slots] = X[0]
            _, diameter = receiver_dimensions(self.volume)
            width = min(0.85, BORE_M / (diameter * radius_ratio(X[0])))
            self.a[slots] = self.random.uniform(-width, width, count)
            self.age[slots] = 0.3
            birth[slots] = self.random.uniform(0, dt, count)

        def travel(interval, start):
            # Very long/fast intervals replace the entire visible seed pattern.
            # Its new seeds already sample the flow at the end of that interval.
            if interval * rate > 0.22:
                self.x[:], self.a[:] = self.seed(len(self.x))
                return
            remaining = np.clip(start + interval - birth, 0, interval)
            for _ in range(160):
                active = np.flatnonzero(remaining > 1e-9)
                if not len(active):
                    break
                x, a = self.x[active], self.a[active]
                current = sample(velocity, x, a)
                ux, ua = current.real, current.imag
                # Resolve both the axial jet and its turn into the annulus.
                h = np.minimum(remaining[active], 1 / np.maximum(1e-9, np.maximum(abs(ux)/0.018, abs(ua)/0.055)))
                mx, ma = x + h*ux/2, a + h*ua/2
                delta = h * sample(velocity, mx, ma)
                x += delta.real
                a += delta.imag
                escaped = (x < 0.001) | (x > 0.999) | (abs(a) > 1)
                n = np.count_nonzero(escaped)
                if n:
                    x[escaped], a[escaped] = self.seed(n)
                    # Break the exposure at a seed replacement.
                    self.history[:,0,active[escaped]] = x[escaped]
                    self.history[:,1,active[escaped]] = a[escaped]
                self.x[active], self.a[active] = x, a
                remaining[active] -= h
        travel(dt - exposure, 0)
        self.history[0] = [self.x, self.a]
        step = exposure / (len(self.history) - 1)
        for j in range(1, len(self.history)):
            travel(step, dt - exposure + (j-1)*step)
            self.history[j] = [self.x, self.a]

    def raster(self):
        inside, (ix, ir, ox, orn) = section_vectors(self.volume)
        inlet, outlet = self.flux
        if not outlet:
            speed = inlet * single_port_speed(self.volume, 0)
        elif not inlet:
            speed = outlet * single_port_speed(self.volume, 2)
        else:
            speed = np.hypot(inlet*ix + outlet*ox, inlet*ir + outlet*orn)
        log_speed = np.log1p(speed / 0.03)
        rgb = SPEED_PALETTE[np.minimum(log_speed * PALETTE_SCALE, 4095).astype(np.uint16)]
        rgb[~inside] = (12, 25, 34)
        image = Image.fromarray(rgb)
        draw = ImageDraw.Draw(image)
        px = self.history[:, 0] * WIDTH
        py = HEIGHT/2 * (1 + self.history[:, 1] * radius_ratio(self.history[:, 0]))
        # Shade from faint tail to bright head; lengths are capped on-screen
        # because the core moves much faster than the near-wall return.
        strength = 0.25 + 0.75 * np.minimum(1, 6*np.minimum(self.age, 1-self.age))
        tx, ty = px[-1].copy(), py[-1].copy()
        budget = np.full(len(tx), 15.)
        strokes = []
        for j in (2,1,0):
            dx, dy = px[j] - tx, py[j] - ty
            distance = np.hypot(dx,dy)
            scale = np.minimum(1, budget / np.maximum(distance, 1e-9))
            ex, ey = tx + scale*dx, ty + scale*dy
            level = strength * (0.22 + 0.55*j/2)
            colors = np.stack((57+145*level, 89+132*level, 101+128*level), axis=1).astype(int)
            visible = budget > 0 if j == 2 else (budget > 0) & (distance > 0.6)
            strokes.append((np.stack((tx,ty,ex,ey),axis=1)[visible],colors[visible]))
            budget = np.maximum(0, budget-distance)
            tx, ty = ex, ey
        for lines, colors in reversed(strokes):
            for line, color in zip(lines.tolist(), colors.tolist()):
                draw.line(line, fill=tuple(color))
        # Direction probes make the slow return and converging suction legible
        # even when a displacement is shorter than one screen pixel.
        if inlet + outlet > 0:
            x = np.array([0.18, 0.55, 0.50, 0.50, 0.91, 0.91])
            a = np.array([0, 0, -0.73, 0.73, -0.44, 0.44])
            ix, ia, ox, oa = self.basis
            dx = inlet * sample(ix,x,a) + outlet * sample(ox,x,a)
            da = inlet * sample(ia,x,a) + outlet * sample(oa,x,a)
            dy = (da*radius_ratio(x) + a*wall_slope(x)*dx)*HEIGHT/2
            dx *= WIDTH
            for px, py, ux, uy in zip(x*WIDTH, (1+a*radius_ratio(x))*HEIGHT/2, dx, dy):
                magnitude = np.hypot(ux,uy)
                if magnitude < 0.03:
                    continue
                ux, uy = ux/magnitude, uy/magnitude
                start = (px-6*ux, py-6*uy)
                tip = (px+6*ux, py+6*uy)
                arms = [(px+ux-2.7*uy,py+uy+2.7*ux),tip,(px+ux+2.7*uy,py+uy-2.7*ux)]
                for width, ink in ((3,(23,54,65)),(1,(219,240,233))):
                    draw.line([start,tip],fill=ink,width=width)
                    draw.line(arms,fill=ink,width=width)
        return image


@lru_cache(maxsize=8)
def single_port_speed(volume, component):
    _, vectors = section_vectors(volume)
    return np.hypot(vectors[component], vectors[component+1])


# Reuse a log-speed color ramp across all the images in a run.
_levels = np.log1p(SPEED_LEVELS / 0.03)
PALETTE_SCALE = 4095 / _levels[-1]
SPEED_PALETTE = np.stack([np.interp(np.arange(4096) / PALETTE_SCALE, _levels, channel)
                          for channel in SPEED_RGB.T], axis=-1).astype(np.uint8)


def display_indices(times):
    last = len(times)-1
    # Only the display is sampled. The solver and scoring retain every step.
    budget = min(100, max(1, ceil((times[-1]-times[0]) * 12)))
    stride = max(1, ceil(last/budget))
    return list(range(0, last, stride)) + [last]


def receiver_frames(times, masses, rates, volume, indices, previous=None):
    """Return seekable images plus final tracer seeds for valve continuations."""
    times = np.asarray(times)
    field = FlowSlice(volume, previous)
    result, last = [], 0
    # Integral of mdot/rho for each interval, evaluated with the solver's
    # beginning-of-step state. Both ports can be active at the same time.
    interval_flux = np.asarray(rates)[:-1] * (volume / np.asarray(masses[:-1]))[:, None]
    for index in indices:
        if result and not any(rates[index]) and not np.any(interval_flux[last:index]) and not any(field.flux):
            result.append(result[-1])
            last = index
            continue
        if index > last:
            # Keep a boundary switch within a display frame in the right order.
            window = interval_flux[last:index]
            switches = np.any((window[1:] > 0) != (window[:-1] > 0), axis=1)
            for group in np.split(np.arange(last, index), np.flatnonzero(switches)+1):
                durations = np.diff(times[group[0]:group[-1]+2])
                dt = float(sum(durations))
                if dt > 0:
                    average = np.average(interval_flux[group], axis=0, weights=durations)
                    field.advance(dt, *average)
        last = index
        field.flux = tuple(np.asarray(rates[index]) * volume / masses[index])
        if not any(rates[index]):
            field.history[:] = [field.x, field.a]
        output = BytesIO()
        field.raster().save(output, format="WEBP", quality=79, method=0)
        result.append("data:image/webp;base64," + base64.b64encode(output.getvalue()).decode("ascii"))
    return result, (field.x, field.a, field.age, field.random.bit_generator.state)
