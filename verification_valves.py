"""Check valve limits, conservation, and restarting an interval from the tank state."""

import math
import unittest

from rig_physics import BORE_M, DISCHARGE_COEFFICIENT, ValveBank, orifice_flow
from solver import simulate_tank


class ValveVerification(unittest.TestCase):
    def test_choked_limit_and_subcritical_flow(self):
        def inlet(back, opening=1.0):
            return orifice_flow(400, back, 300, .287, 1.4, opening)

        critical = 400 * (2 / 2.4) ** (1.4 / .4)
        expected = (DISCHARGE_COEFFICIENT * math.pi * BORE_M**2 / 4 * 400000
                    * math.sqrt(1.4 / (287 * 300)) * (2 / 2.4) ** 3)
        self.assertAlmostEqual(inlet(100), expected)
        self.assertAlmostEqual(inlet(critical), expected)
        self.assertAlmostEqual(inlet(100, .5), expected / 2)
        self.assertGreater(inlet(250), inlet(350))
        self.assertLess(inlet(250), expected)
        self.assertEqual(inlet(100, 0), 0)
        self.assertEqual(inlet(400), 0)
        self.assertEqual(inlet(450), 0)

    def run_interval(self, p, t, bank, duration, step=.05):
        ports = []
        history = simulate_tank(p, .1, t, .287, 1.005, .718, 0, 0, 350, step, duration,
                                valves=bank, port_history=ports)
        times, masses, energies, temps, pressures = history
        self.assertEqual(len(ports), len(times))
        self.assertAlmostEqual(times[-1], duration)
        for i, (left, right) in enumerate(zip(times, times[1:])):
            inlet, outlet = ports[i]
            dt = right-left
            self.assertAlmostEqual(masses[i+1]-masses[i], dt*(inlet-outlet), places=11)
            self.assertAlmostEqual(energies[i+1]-energies[i],
                                   dt*1.005*(350*inlet-temps[i]*outlet), places=10)
            self.assertAlmostEqual(pressures[i+1], masses[i+1]*.287*temps[i+1]/.1)
        return history, ports

    def test_fill_isolate_and_discharge(self):
        fill, rates = self.run_interval(100, 300, ValveBank(425, 100, 1, 0), 150, .25)
        self.assertAlmostEqual(fill[4][-1], 425, places=7)
        self.assertLess(rates[-1][0], 1e-8)
        closed, _ = self.run_interval(fill[4][-1], fill[3][-1], ValveBank(425, 100, 0, 0), 10)
        self.assertAlmostEqual(closed[1][-1], fill[1][-1])
        vent, _ = self.run_interval(closed[4][-1], closed[3][-1], ValveBank(425, 100, 0, 1), 200)
        self.assertGreaterEqual(min(vent[4]), 100-1e-8)
        self.assertAlmostEqual(vent[4][-1], 100, places=6)

    def test_two_open_ports_and_time_step_convergence(self):
        bank = ValveBank(425, 100, .7, .35)
        coarse, ports = self.run_interval(150, 295, bank, 35, .1)
        fine, _ = self.run_interval(150, 295, bank, 35, .025)
        self.assertTrue(all(i > 0 and o > 0 for i, o in ports))
        self.assertAlmostEqual(coarse[4][-1], fine[4][-1], delta=.2)


if __name__ == "__main__":
    unittest.main()
