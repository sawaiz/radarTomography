"""Regression cases for receiver-only tracker reports and differential fits."""
from io import BytesIO
from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pilot_analysis import firmware_check
from track_analysis import device_fit
from usb_batch import track_report


class ContinuousTests(unittest.TestCase):
    def test_frequency_ramp(self):
        phases = 172000+np.arange(18)*17000
        fit = device_fit(phases)
        self.assertAlmostEqual(fit['slope'],17)
        self.assertAlmostEqual(fit['residual'],0)
        phases[10:] += 3250
        self.assertAlmostEqual(device_fit(phases)['residual'],3.25)
        phases[12] += 360000
        with self.assertRaises(ValueError):
            device_fit(phases)

    def test_iq_audit(self):
        t = np.arange(2048)
        x = np.round(64*np.exp(2j*np.pi*3*t/8))
        r = dict(first=6,power=4096,locked=True,track_mdeg=[0]*18)
        self.assertAlmostEqual(firmware_check(x,r),0)
        # A tone at 2 MHz aliases to the coarse bin but fails full-rate lock.
        alias = np.round(64*np.exp(2j*np.pi*t/8))
        self.assertIsNone(firmware_check(alias,dict(r,locked=False)))
        with self.assertRaises(ValueError):
            firmware_check(alias,r)
        with self.assertRaises(ValueError):
            firmware_check(x,dict(r,track_mdeg=[500]*18))

    def test_telemetry(self):
        data = b'TRACK 3151461 3751 26 642 0 310 90 200 1\nPHASE'+18*b' 100'+b'\n'
        r = track_report(BytesIO(data),4,5376)
        self.assertTrue(r['locked'])
        for a,b in [(b'3751',b'3750'),(b'642',b'821'),(b'26',b'512'),
                    (b'200 1',b'200 0'),(b'100',b'181000')]:
            with self.assertRaises(ValueError):
                track_report(BytesIO(data.replace(a,b)),4,5376)
