from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check_coherence import K, TRAIN, compare_turns, spectrum
from test_rotate import record


class Coherence(unittest.TestCase):
    def test_common_phase_is_unobservable(self):
        z = np.exp(1j*np.array([0, 1, -2])[:, None])*np.ones(len(K))
        self.assertEqual(compare_turns(z)['relative_deg'], 0)
        z[1:, ~TRAIN] *= np.exp(1j*np.deg2rad(12))
        self.assertEqual(compare_turns(z)['relative_deg'], 12)

    def test_fractional_time_and_cfo(self):
        for rate in (40, 80):
            def extract(start, hz, phase):
                return spectrum(record(start, hz, phase, rate=rate),
                                dict(rate_msps=rate, ltf_sample=start, cfo_hz=hz))
            a = extract(7000.1, 15000, 25)
            b = extract(7800.6, -23000, 60)
            self.assertLess(np.median(abs(np.angle(b*a.conj(), deg=True)-35)), 2)
