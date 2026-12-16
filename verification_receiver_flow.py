"""Checks for the mean-flow cutaway and the alignment of its playback frames."""

import unittest

import numpy as np

from receiver_flow import (
    A, NA, X, FlowSlice, display_indices, radius_ratio, receiver_dimensions,
    receiver_frames, upstream_fraction, velocity_basis,
)


class ReceiverFlowVerification(unittest.TestCase):
    def test_display_sampling_includes_both_ends(self):
        times = [n/100 for n in range(1001)]
        indices = display_indices(times)
        self.assertEqual((indices[0], indices[-1]), (0, 1000))
        self.assertEqual(indices, sorted(set(indices)))
        self.assertLessEqual(len(indices), 101)
        self.assertEqual(len(times), 1001)

    def test_section_flux_matches_accumulation_for_each_port(self):
        for volume in (0.001, 0.1, 10):
            length, diameter = receiver_dimensions(volume)
            area = np.pi * (diameter * radius_ratio(X) / 2)**2
            inlet, _, outlet, _ = velocity_basis(volume)
            positive = slice(NA//2, None)
            r = A[positive, None]
            for speed, expected in ((inlet, 1-upstream_fraction(X)), (outlet, upstream_fraction(X))):
                density = 2*r*speed[positive]*length
                flux = area * np.sum((density[1:]+density[:-1])*np.diff(r,axis=0)/2, axis=0)
                np.testing.assert_allclose(flux, expected, atol=1e-11)

    def test_inlet_return_outlet_capture_and_wall(self):
        inlet, radial_in, outlet, radial_out = velocity_basis(0.1)
        middle = len(X)//2
        self.assertGreater(inlet[NA//2, middle], 0)
        self.assertLess(np.min(inlet[:, middle]), 0)
        self.assertGreater(outlet[NA//2,-1], outlet[NA//2,middle])
        self.assertGreaterEqual(outlet.min(), 0)
        for field in (inlet, outlet, radial_in, radial_out):
            np.testing.assert_allclose(field[[0,-1]], 0, atol=1e-12)
        for radial in (radial_in,radial_out):
            np.testing.assert_allclose(radial, -radial[::-1], atol=1e-7)
        # Uniform density change cancels for a run with equal inlet and outlet.
        self.assertGreater((inlet + outlet)[NA//2, middle], 0)

    def test_replay_and_closed_valve_continuation(self):
        times = [0, 0.05, 0.10, 0.15]
        masses = [0.1, 0.1001, 0.1002, 0.1002]
        rates = [(0.002,0), (0.002,0), (0,0), (0,0)]
        frames, seeds = receiver_frames(times, masses, rates, 0.1, range(4))
        again, _ = receiver_frames(times, masses, rates, 0.1, range(4))
        self.assertEqual(frames, again)
        self.assertNotEqual(frames[0], frames[1])
        self.assertEqual(frames[2], frames[3])
        held, same = receiver_frames([0, 1], [masses[-1]]*2, [(0,0)]*2, 0.1, [0,1], seeds)
        self.assertEqual(held, [frames[-1]]*2)
        np.testing.assert_equal(seeds[0], same[0])
        self.assertEqual(display_indices([0]), [0])

    def test_fill_vent_and_simultaneous_flow_keep_pathlines_inside(self):
        flow = FlowSlice(0.1)
        for ports in ((0.008,0), (0,0.004), (0.006,0.004)):
            before = flow.x.copy()
            flow.advance(0.1,*ports)
            self.assertTrue(np.any(np.abs(flow.x-before) > 1e-5))
            self.assertTrue(np.all((0 < flow.x) & (flow.x < 1)))
            self.assertTrue(np.all(np.abs(flow.a) <= 1))
