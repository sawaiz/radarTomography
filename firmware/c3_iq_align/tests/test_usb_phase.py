"""No hardware needed."""
import sys
import unittest
from pathlib import Path
import numpy as np
from scipy.signal import resample_poly

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from usb_chirp import reference
from usb_phase import estimate, displacement, wrap, N, FS
from iqtx import encode


class PhaseTest(unittest.TestCase):
    def test_second_pilot_retains_motion(self):
        for rate in [40,80]:
            ref = reference(rate=rate,pair=True)
            _, words = encode(ref,24)
            self.assertEqual(len(words),80*rate)
            self.assertEqual(words[:40*rate],words[40*rate:])
            i,q = np.array(ref['iq']).T
            model = resample_poly(i+1j*q,16,rate)[:N]
            y = np.r_[model, model*np.exp(1j*np.deg2rad(23))]
            y *= np.exp(2j*np.pi*7345*np.arange(2*N)/FS)
            fit = estimate(np.pad(y,(5000,500)),model,5003)
            self.assertAlmostEqual(fit['residual_deg'],23,places=3)
            self.assertAlmostEqual(fit['cfo_hz'],7345,places=2)

    def test_control_and_gate(self):
        d = displacement(np.array([1.,-1.,0.,4.]),np.array([False,False,True,True]))
        self.assertEqual(d['gate_deg'],3)
        self.assertEqual(d['isolated_pct'][0],50)
        self.assertEqual(d['quarter_echo_pct'][0],50)
        self.assertEqual(d['isolated_pct'][-1],100)
        self.assertEqual(wrap(358),-2)

    def test_ring_rank_and_scaling(self):
        from usb_phase import position_budget
        budget = position_budget(np.array([1.,-1.]))
        self.assertIsNone(budget[2])
        self.assertIsNone(budget[3])
        self.assertAlmostEqual(budget[5]['xy_rms_mm']/budget[10]['xy_rms_mm'],1.5)
