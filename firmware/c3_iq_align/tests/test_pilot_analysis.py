"""Offline-only checks for the fixed 6 MHz pilot."""
import sys
import unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pilot_analysis import curvature, firmware_check, channel
from usb_chirp import pilot_reference, read_channel, reference
from scipy.signal import resample_poly
from unittest.mock import Mock, patch


class PilotTests(unittest.TestCase):
    def test_spectral_invariance(self):
        h = np.random.default_rng(42).normal(size=353)+1j
        rotated = h*np.exp(1j*(1.234+.043*np.arange(len(h))))
        np.testing.assert_allclose(curvature(rotated),curvature(h),atol=1e-10)
        self.assertGreater(np.linalg.norm(curvature(h+.2*rotated)-curvature(h)),.1)

    def test_wire(self):
        dev = Mock()
        dev.readline.return_value = b'PILOT 15 -90000 100 200 1026 3000\n'
        raw,meta = read_channel(dev,'compact')
        self.assertIsNone(raw)
        self.assertEqual(meta['phase_mdeg'],[-90000,100])
        dev.readline.return_value = b'PILOT 500 -90000 100 200 1026 3000\n'
        with self.assertRaises(ValueError):
            read_channel(dev,'raw')

    def test_integer_estimate(self):
        x = np.zeros(16380,complex)
        x[640:640+18*64] = np.exp(2j*np.pi*3*np.arange(18*64)/8)
        self.assertLess(firmware_check(x,dict(first=10,phase_mdeg=[0,0])),.001)

    @patch('pilot_analysis.firmware_check',return_value=0)
    def test_same_receiver(self,_):
        def wave(ref):
            i,q = np.array(ref['iq']).T
            return resample_poly(i+1j*q,1,5)
        tx = wave(pilot_reference())
        chirp = wave(reference(rate=80,pair=True))
        xs = []
        for phase in [0,1.3]:
            x = tx.copy()
            x[640:] += chirp[640:]*(np.exp(.1j)-1)
            fit,_ = channel(np.pad(x*np.exp(1j*phase),(1000,12000)),tx[:640],chirp[:640],1000,{})
            xs.append(fit['step_deg'])
        self.assertAlmostEqual(xs[0],xs[1],places=4)
        self.assertAlmostEqual(xs[0],np.rad2deg(.1),delta=.2)

    @patch('pilot_analysis.firmware_check',return_value=0)
    def test_delay_cancellation_is_also_loss_of_observability(self,_):
        def wave(ref):
            i,q = np.array(ref['iq']).T
            return resample_poly(i+1j*q,1,5)
        tx = wave(pilot_reference())
        chirp = wave(reference(rate=80,pair=True))
        x = np.pad(tx,(1000,12000))
        def fit(delay):
            shifted = np.fft.ifft(np.fft.fft(x)*np.exp(-2j*np.pi*np.fft.fftfreq(len(x))*delay))
            return channel(shifted,tx[:640],chirp[:640],1000,{})[0]
        a,b = fit(0),fit(.25)
        self.assertGreater(abs(a['common_deg']-b['common_deg']),20)
        self.assertLess(abs(a['aligned_deg']-b['aligned_deg']),1)
