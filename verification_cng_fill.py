"""Verify the CNG fill balances, event handling, and reachable mission targets."""

import unittest

from cng_fill import PRESSURE_TOLERANCE_MPA, evaluate_fill, grade_fill
from cng_fill_model import (
    HOLD_SECONDS, PRESSURE_LIMIT_MPA, VOLUME_M3, WALL_HEAT_CAPACITY_J_K,
    FillSettings, simulate_cng_fill,
)
from cng_jet import INLET_AREA_M2, LENGTH_M, build_field, inlet_speed, integrated_flow, upstream_volume


class CngFillVerification(unittest.TestCase):
    def test_flow_plot_matches_the_mass_change_in_each_interval(self):
        settings = FillSettings(staged_flow=True)
        self.assertEqual(simulate_cng_fill(settings, preview=True).states[0].flow_g_s, 0)
        states = simulate_cng_fill(settings).states
        for start, end in zip(states, states[1:]):
            self.assertAlmostEqual((end.mass_kg - start.mass_kg) * 1000,
                                   start.flow_g_s * (end.time_s - start.time_s), places=8)

    def test_mass_and_energy_balance_through_cutoff_and_hold(self):
        run = simulate_cng_fill(FillSettings(120, 10, 20.7, 16, True))
        initial = run.states[0]
        cutoff = run.states[run.cutoff_index]
        final = run.states[-1]
        self.assertEqual(run.stop_cause, "Pressure cutoff")
        self.assertAlmostEqual(cutoff.pressure_mpa, 20.7, places=5)
        self.assertAlmostEqual(final.time_s - cutoff.time_s, HOLD_SECONDS)
        self.assertLess(final.pressure_mpa, cutoff.pressure_mpa)
        for state in run.states[run.cutoff_index:]:
            self.assertEqual(state.flow_g_s, 0)
            self.assertEqual(state.mass_kg, cutoff.mass_kg)
        for state in run.states:
            stored = (state.energy_j - initial.energy_j
                      + WALL_HEAT_CAPACITY_J_K * (state.wall_temp_c - initial.wall_temp_c))
            supplied = (state.mass_kg - initial.mass_kg) * run.inlet_enthalpy_j_kg
            self.assertAlmostEqual(stored + state.ambient_heat_j, supplied, delta=1e-6)

    def test_gas_budget_and_time_limit(self):
        limited = simulate_cng_fill(FillSettings(120, 10, 20.7, 7))
        self.assertEqual(limited.stop_cause, "Gas budget")
        state = limited.states[limited.cutoff_index]
        self.assertAlmostEqual(state.mass_kg - limited.states[0].mass_kg, 7, places=7)
        self.assertLess(state.pressure_mpa, 20.7)

        slow = simulate_cng_fill(FillSettings(45, 5, 20.7, 16))
        self.assertEqual(slow.stop_cause, "Time limit")
        self.assertAlmostEqual(slow.states[slow.cutoff_index].time_s, 180)

    def test_adjusting_controls_changes_the_simulation(self):
        warmer = simulate_cng_fill(FillSettings(110, 15))
        colder = simulate_cng_fill(FillSettings(110, 0))
        staged = simulate_cng_fill(FillSettings(110, 0, staged_flow=True))
        self.assertGreater(warmer.states[-1].temperature_c, colder.states[-1].temperature_c)
        self.assertGreater(colder.states[-1].mass_kg, warmer.states[-1].mass_kg)
        self.assertGreater(staged.states[-1].time_s, colder.states[-1].time_s)
        self.assertIn(49.5, [state.flow_g_s for state in staged.states])

    def test_every_level_has_a_reachable_full_score(self):
        passing = (
            ("Beginner", FillSettings(90, 15)),
            ("Intermediate", FillSettings(110, 0)),
            ("Advanced", FillSettings(145, 5, 20.7, 10.6, True)),
        )
        for level, settings in passing:
            with self.subTest(level=level):
                run = simulate_cng_fill(settings)
                self.assertEqual(grade_fill(run, level)[:2], (100, ""))
                self.assertEqual(sum(rule[2] for rule in evaluate_fill(run, level, index=0)), 0)
        hot = simulate_cng_fill(FillSettings(110, 35))
        self.assertLess(sum(rule[2] for rule in evaluate_fill(hot, "Intermediate")), 100)

    def test_beginner_rewards_a_flow_that_meets_time_and_temperature_goals(self):
        cases = (
            (80, 80, "Fill time exceeded 120 s"),
            (90, 100, ""),
            (170, 70, "Peak gas temperature exceeded 41 °C"),
        )
        for flow, points, reason in cases:
            with self.subTest(flow=flow):
                run = simulate_cng_fill(FillSettings(flow_g_s=flow))
                self.assertEqual(run.stop_cause, "Pressure cutoff")
                self.assertEqual(grade_fill(run, "Beginner")[:2], (points, reason))

    def test_overpressure_fails_score_while_selected_fill_continues(self):
        settings = FillSettings(110, 15, 21.0, 16)
        run = simulate_cng_fill(settings)
        crossing = next(
            index for index, state in enumerate(run.states)
            if state.pressure_mpa > PRESSURE_LIMIT_MPA + PRESSURE_TOLERANCE_MPA
        )
        self.assertLess(crossing, run.cutoff_index)
        self.assertTrue(all(state.flow_g_s == settings.flow_g_s
                            for state in run.states[1:run.cutoff_index]))
        self.assertAlmostEqual(run.states[run.cutoff_index].pressure_mpa, settings.cutoff_mpa,
                               places=5)
        self.assertLess(run.states[-1].pressure_mpa, PRESSURE_LIMIT_MPA)
        self.assertNotIn("Tank pressure", grade_fill(run, "Advanced", index=crossing - 1)[1])
        for index in (crossing, run.cutoff_index, len(run.states) - 1):
            points, warning, _ = grade_fill(run, "Advanced", index=index)
            self.assertEqual(points, 0)
            self.assertEqual(warning, f"Tank pressure exceeded {PRESSURE_LIMIT_MPA:.2f} MPa")

    def test_time_step_convergence_near_default(self):
        coarse = simulate_cng_fill(FillSettings(90, 15))
        fine = simulate_cng_fill(FillSettings(90, 15), step_s=0.25)
        self.assertAlmostEqual(coarse.states[-1].temperature_c, fine.states[-1].temperature_c,
                               delta=0.3)
        self.assertAlmostEqual(coarse.states[-1].time_s, fine.states[-1].time_s, delta=0.3)


class CngJetVerification(unittest.TestCase):
    def test_broader_jet_and_return_flow(self):
        stations = build_field()
        near, middle, downstream = stations[2], stations[len(stations) // 2], stations[-10]
        self.assertLess(near.half_width, middle.half_width)
        self.assertLess(middle.half_width, downstream.half_width)
        self.assertGreater(near.axial[0], middle.axial[0])
        self.assertGreater(middle.axial[0], downstream.axial[0])
        self.assertLess(min(middle.axial), 0)
        for station in stations:
            self.assertEqual(station.axial[-1], 0)
            self.assertEqual(station.radial[-1], 0)
            self.assertEqual(station.radial[0], 0)

    def test_axial_flux_matches_downstream_accumulation(self):
        self.assertAlmostEqual(upstream_volume(LENGTH_M), VOLUME_M3)
        for station in build_field():
            fraction_downstream = 1 - upstream_volume(station.x) / VOLUME_M3
            self.assertAlmostEqual(integrated_flow(station.axial, station.radius)[-1],
                                   INLET_AREA_M2 * fraction_downstream, places=11)

    def test_inlet_speed_responds_to_flow_and_density(self):
        self.assertEqual(inlet_speed(0, 1), 0)
        self.assertAlmostEqual(inlet_speed(120, 2), 2 * inlet_speed(60, 2))
        self.assertAlmostEqual(inlet_speed(60, 2), 2 * inlet_speed(60, 4))


if __name__ == "__main__":
    unittest.main()
