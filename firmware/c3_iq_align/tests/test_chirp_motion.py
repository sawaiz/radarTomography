"""Offline-only checks. Never opens serial ports."""
from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import chirp_motion as lab
from check_usb_chirp import search
from usb_chirp import reference
from iqtx import encode, crc


class ChirpMotion(unittest.TestCase):
    def setUp(self):
        self.p = dict(gap=np.array([235.]),ppm=np.zeros(1),cfo=np.array([[7500.,-4300.]]),
                      innovation=np.zeros(1),rms=np.ones((1,2)),noise=np.zeros((1,2,2,1280)))

    def test_isolated_target(self):
        for mode in range(4):
            result = lab.trial(self.p,mode,lab.channels(self.p,mode),0)[:,0,0]
            np.testing.assert_allclose(result,-lab.STEPS*lab.RAD_MM,atol=.0002)

    def test_reference_contamination(self):
        self.p['innovation'][:] = 110
        for mode in (2,4):
            result = lab.trial(self.p,mode,lab.channels(self.p,mode),0)
            # Shared-path cancellation leaves the 1.25 MHz pilot offset term.
            expected = 10*lab.RAD_MM*1.25/2412 if mode==4 else -10*lab.RAD_MM
            self.assertAlmostEqual(result[-1,0,0],expected,places=4)

    def test_threshold_split(self):
        data = np.array([[[.01,.02,.05]],[[.05,.06,.1]]])
        score = lab.metrics(data,np.array([False,False,True]))
        self.assertAlmostEqual(score['gate_deg'],np.rad2deg(.0195),places=3)
        self.assertEqual(score['hit_pct'],[100,100])

    def test_sof_reference(self):
        rate,words=encode(reference(),24)
        self.assertEqual((rate,len(words),crc(words)),(40,3200,'3d73e162'))
        x=lab.waveform(0,lab.T)[0]
        y=np.pad(x*np.exp(2j*np.pi*35000*lab.T/1e6),(400,300))
        match=search(y,x)
        self.assertEqual(match['lag_us'],25)
        self.assertEqual(match['offset_hz'],35000)
        self.assertGreater(match['amplitude'],.999)
