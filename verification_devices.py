"""Conservation, critical pressure and real-gas checks for Device Lab."""

import json
import shutil
import subprocess
import unittest
from dataclasses import replace

from device_view import render_device
from gas_properties import get_gas_properties
from steady_flow import DEVICES, Inlet, solve_device
from validation import supported_gases


class DeviceVerification(unittest.TestCase):
    inlet = Inlet("Air", 500, 350, 0.1)

    def test_first_and_second_laws(self):
        for gas in [*supported_gases, "Methane"]:
            inlet = Inlet(gas, 500, 350, 0.1)
            for kind in DEVICES:
                with self.subTest(gas=gas, device=kind):
                    result = solve_device(kind, inlet)
                    balance = result.delta_h + result.delta_ke + result.shaft_power / inlet.mass_flow
                    self.assertAlmostEqual(balance, 0, places=9)
                    self.assertGreaterEqual(result.delta_s, -1e-12)

    def test_turbine_efficiency(self):
        ideal = solve_device("Turbine", self.inlet, efficiency=1.0)
        actual = solve_device("Turbine", self.inlet, efficiency=0.8)
        self.assertAlmostEqual(ideal.delta_s, 0)
        self.assertGreater(ideal.shaft_power, 0)
        self.assertAlmostEqual(actual.shaft_power, 0.8 * ideal.shaft_power)
        self.assertGreater(actual.outlet_temperature, ideal.outlet_temperature)

    def test_turbine_mass_flow_and_operating_time(self):
        base = solve_device("Turbine", self.inlet)
        inlet = replace(self.inlet, mass_flow=2 * self.inlet.mass_flow)
        doubled = solve_device("Turbine", inlet)
        self.assertAlmostEqual(doubled.shaft_power, 2 * base.shaft_power)
        self.assertAlmostEqual(doubled.delta_h, base.delta_h)
        self.assertAlmostEqual(doubled.outlet_temperature, base.outlet_temperature)
        for seconds in (10, 20):
            view = render_device("Turbine", inlet, doubled, {}, operating_time=seconds)
            self.assertIn(f"Shaft power</dt><dd>{doubled.shaft_power:.2f} <small>kW", view)
            self.assertIn(f"Total shaft work in {seconds} s</dt><dd>"
                          f"{doubled.shaft_power * seconds:.2f} <small>kJ", view)
            self.assertIn(f"Shaft work per kg</dt><dd>{-base.delta_h:.2f} <small>kJ/kg", view)

    def test_converging_nozzle_uses_static_inlet_and_sonic_limit(self):
        above = solve_device("Nozzle", self.inlet, pressure_ratio=0.8)
        sonic = solve_device("Nozzle", self.inlet, pressure_ratio=0.4)
        lower = solve_device("Nozzle", self.inlet, pressure_ratio=0.2)
        self.assertFalse(above.choked)
        self.assertAlmostEqual(above.outlet_pressure, 400)
        self.assertTrue(sonic.choked)
        self.assertAlmostEqual(sonic.stations[-1].mach, 1.0)
        self.assertEqual(lower.stations, sonic.stations)
        self.assertLess(sonic.outlet_temperature, above.outlet_temperature)
        faster = solve_device("Nozzle", self.inlet, pressure_ratio=0.2, inlet_mach=0.5)
        self.assertGreater(faster.outlet_pressure, sonic.outlet_pressure)

    def test_continuity_and_energy_along_ducts(self):
        gas_constant, cp, _ = get_gas_properties(self.inlet.gas)
        for kind in ("Nozzle", "Diffuser"):
            stations = solve_device(kind, self.inlet).stations
            h0 = cp * self.inlet.temperature + stations[0].speed**2 / 2000
            for section in stations:
                density = section.pressure / (gas_constant * section.temperature)
                flow = density * section.speed * section.area_cm2 / 1e4
                self.assertAlmostEqual(flow, self.inlet.mass_flow)
                self.assertAlmostEqual(cp * section.temperature + section.speed**2 / 2000, h0)
            self.assertEqual(stations[0].area_cm2 > stations[-1].area_cm2, kind == "Nozzle")

    def test_diffuser_loss_reduces_pressure_recovery(self):
        ideal = solve_device("Diffuser", self.inlet, efficiency=1)
        actual = solve_device("Diffuser", self.inlet, efficiency=0.7)
        self.assertGreater(actual.outlet_temperature, self.inlet.temperature)
        self.assertAlmostEqual(actual.outlet_temperature, ideal.outlet_temperature)
        self.assertGreater(actual.outlet_pressure, self.inlet.pressure)
        self.assertLess(actual.outlet_pressure, ideal.outlet_pressure)

    def test_throttle_conserves_enthalpy_with_both_property_models(self):
        ideal = solve_device("Throttle", self.inlet)
        air = solve_device("Throttle", self.inlet, real_gas=True)
        helium = solve_device("Throttle", Inlet("Helium", 500, 350, 0.1), real_gas=True)
        self.assertEqual(ideal.outlet_temperature, 350)
        self.assertLess(air.outlet_temperature, 350)
        self.assertGreater(helium.outlet_temperature, 350)
        for result in (ideal, air, helium):
            self.assertAlmostEqual(result.delta_h, 0, places=7)
            self.assertEqual(result.shaft_power, 0)
            self.assertGreater(result.delta_s, 0)

    def test_valve_controls_are_only_on_the_throttle(self):
        for kind in DEVICES:
            view = render_device(kind, self.inlet, solve_device(kind, self.inlet),
                                 {"pressure_ratio": 0.5, "real_gas": False})
            for element in ("less", "more", "opening", "gate", "gap", "flow"):
                self.assertEqual(f'id="{element}"' in view, kind == "Throttle")
            if kind == "Throttle":
                self.assertIn('min="0" max="100" step="5" value="50"', view)

    @unittest.skipUnless(shutil.which("node"), "Node.js is needed for the browser model test")
    def test_valve_gap_and_flow_follow_opening(self):
        view = render_device("Throttle", self.inlet, solve_device("Throttle", self.inlet),
                             {"real_gas": False})
        # Run the same function used by the handwheel buttons and slider.
        model = view[view.index("function valveState("):view.index("function setupValve(")]
        script = model + """
            for (let pct=0; pct<=100; pct+=5) {
                const {gap, flow, profile}=valveState(pct, 0.25);
                const slot=profile.filter(([x])=>x>=378 && x<=522);
                console.log(JSON.stringify([pct, gap, flow, profile.length,
                    slot.map(([x,r])=>2*r)]));
            }
        """
        run = subprocess.run(["node"], input=script, text=True, capture_output=True, check=True)
        rows = [json.loads(line) for line in run.stdout.splitlines()]
        self.assertEqual(len(rows), 21)
        for pct, gap, flow, count, heights in rows:
            self.assertAlmostEqual(gap, 108 * pct / 100)
            self.assertAlmostEqual(flow, 0.25 * pct / 100)
            self.assertEqual(count > 0, pct > 0)
            self.assertEqual(bool(heights), pct > 0)
            for height in heights:
                self.assertAlmostEqual(height, gap)

    def test_invalid_and_two_phase_inputs(self):
        with self.assertRaises(ValueError):
            solve_device("Nozzle", self.inlet, inlet_mach=1.3)
        with self.assertRaises(ValueError):
            solve_device("Turbine", self.inlet, efficiency=0)
        with self.assertRaisesRegex(ValueError, "two-phase"):
            solve_device("Throttle", Inlet("Methane", 20000, 250, 0.1),
                         pressure_ratio=0.1, real_gas=True)
