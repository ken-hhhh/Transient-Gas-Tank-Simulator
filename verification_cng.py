"""Verify basic physical invariants of the CNG fill solver."""

import unittest

import numpy as np

from cng_solver import INITIAL_PRESSURE, INITIAL_TEMPERATURE, simulate_cng_tank


class CngTankVerification(unittest.TestCase):
    def test_equal_reservoir_preserves_a_stationary_tank(self):
        run = simulate_cng_tank(
            inlet_pressure_kpa=INITIAL_PRESSURE / 1000,
            inlet_temperature_k=INITIAL_TEMPERATURE, duration_ms=2,
        )
        final = run.frames[-1]
        np.testing.assert_allclose(final.speed[np.isfinite(final.speed)], 0)
        np.testing.assert_allclose(final.pressure[np.isfinite(final.pressure)], 100)
        np.testing.assert_allclose(final.temperature[np.isfinite(final.temperature)], 300)
        self.assertEqual(final.inlet_mass_kg, 0)

    def test_pressurized_fill_conserves_mass_and_energy(self):
        run = simulate_cng_tank(
            inlet_pressure_kpa=165, inlet_temperature_k=290, duration_ms=2.137,
        )
        initial, final = run.frames[0], run.frames[-1]
        self.assertAlmostEqual(final.time_s, 0.002137)
        self.assertGreater(final.inlet_mass_kg, 0)
        self.assertGreater(np.nanmax(final.speed), 0)
        for frame in run.frames:
            self.assertAlmostEqual(frame.mass_kg - initial.mass_kg, frame.inlet_mass_kg,
                                   delta=1e-12)
            self.assertAlmostEqual(frame.energy_j - initial.energy_j, frame.inlet_energy_j,
                                   delta=1e-7)
            np.testing.assert_allclose(frame.pressure, frame.pressure[:, ::-1], atol=1e-9)
            self.assertTrue(np.all(frame.pressure[np.isfinite(frame.pressure)] > 0))


if __name__ == "__main__":
    unittest.main()
