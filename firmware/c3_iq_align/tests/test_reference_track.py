"""Synthetic and metadata tests for USB-only reference tracking."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from reference_track import channel, Tracker, N, FS
from usb_chirp import reference


class ReferenceTest(unittest.TestCase):
    def test_motion_and_frequency(self):
        i,q = np.array(reference(rate=80,pair=True)['iq']).T
        x = i+1j*q
        model = x[:N].copy()
        x[N:] *= np.exp(1j*np.deg2rad(14))
        x *= np.exp(2j*np.pi*8200*np.arange(2*N)/FS)
        fit = channel(np.pad(x,(4003,5977)),model,4000)
        self.assertAlmostEqual(fit['lag_us'],4003/80)
        self.assertAlmostEqual(fit['cfo_hz'],8200,places=2)
        self.assertAlmostEqual(fit['residual_deg'],14,places=3)
        np.testing.assert_allclose(fit['blocks_deg'],14,atol=.001)

    @patch('reference_track.analyze')
    @patch('pathlib.Path.read_text')
    def test_wrap_and_loss_of_lock(self, read, analyze):
        import json
        tracker = Tracker()
        for i in range(10):
            read.return_value = json.dumps(dict(ids=['a','b','c'],host_time=i*3.5,
                                                 target=(2040+3500*i)%2048))
            analyze.return_value = dict(accepted=i!=1,offset_us=6050,pair_deg=i,
                                        pair_hz=2,sense=dict(phase_deg=i),error_deg=2 if i<9 else 7)
            r = tracker.update(Path('.'))
            if i==2:
                self.assertNotIn('predicted_error_deg',r)
            if i>=3:
                self.assertAlmostEqual(r['gap_s'],3.5)
                self.assertAlmostEqual(r['predicted_error_deg'],1)
        self.assertAlmostEqual(r['corrected_deg'],5)
