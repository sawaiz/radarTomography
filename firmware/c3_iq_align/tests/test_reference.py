"""Numerical checks for the two distinct clock regimes and TUM calibration."""
import sys
import subprocess
import json
import tempfile
import unittest
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from reference_radar import demo, coherent_map, packet_pair, ambient
from path_timing import C, calibrate_packets, packet_timing
from test_rotate import record


class Reference(unittest.TestCase):
    def test_coherent(self):
        x, y, fs = demo()
        result, _, _ = coherent_map(x, y, fs, 64, 256)
        self.assertAlmostEqual(result['peak_doppler_hz'], 37)
        self.assertAlmostEqual(result['peak_excess_delay_us'], 13e6/fs)
        self.assertGreater(result['suppression_db'], 30)
        with self.assertRaises(ValueError):
            coherent_map(x, x, fs, 64, 256)

    def test_delayed_copy(self):
        rng = np.random.default_rng(411)
        x = rng.normal(size=960)+1j*rng.normal(size=960)
        y = 2j*x+.15*np.r_[np.zeros(6), x[:-6]]
        fit = packet_pair(x,y,40)
        self.assertEqual(np.argmax(fit['raw_db']),40)
        self.assertEqual(np.argmax(fit['residual_db']),46)
        self.assertGreater(fit['suppression_db'],19)

    def test_drift_prediction(self):
        for rate in (16,40,80):
            slope = 2*np.pi*1250/1e6
            def pair(start,stop):
                t = np.arange(start*rate, stop*rate)/rate
                return np.ones(len(t), complex), np.exp(1j*(3.04 + slope*t))
            training = pair(0,8)
            x,y = pair(13,37)
            fit = packet_pair(x,y,rate,training)
            self.assertAlmostEqual(fit['residual_cfo_hz'],1250,places=5)
            self.assertAlmostEqual(fit['scalar_error_deg'],5.4)
            self.assertAlmostEqual(fit['corrected_error_deg'],0)
            # Changing the validation samples must not change the estimate.
            y[12*rate:] *= np.exp(.2j)
            shifted = packet_pair(x,y,rate,training)
            self.assertEqual(fit['residual_cfo_hz'],shifted['residual_cfo_hz'])
            self.assertAlmostEqual(shifted['corrected_error_deg'],np.degrees(.2))

    def test_two_receivers(self):
        with tempfile.TemporaryDirectory() as d:
            a,b = Path(d)/'a.raw', Path(d)/'b.raw'
            record(7000.2, 41000, 13, rate=80).tofile(a)
            record(7600.2, -68000, 98, rate=80).tofile(b)
            result=ambient(a,b,80,2412)
            self.assertGreater(result['slots'][0]['reference_pairs']['AB']['suppression_db'],10)
            dest = Path(d)/'pair.json'
            subprocess.run([sys.executable, Path(__file__).resolve().parents[1]/'reference_radar.py',
                            '--packet', a, b, '--rate-msps', '80', '--center-mhz', '2412',
                            '--save', dest], check=True)
            self.assertEqual(json.loads(dest.read_text()),result)
            record(7600.2,-68000,98,seed=30,rate=80).tofile(b)
            with self.assertRaisesRegex(ValueError,'matching payload'):
                ambient(a,b,80,2412)

    def test_calibration(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'events.csv'
            def report(delay):
                path.write_text(f'a,s,0,0\nb,r,0,{delay}\nb,s,1,100000\na,r,1,{100000+delay}\n'
                                f'a,s,2,200000\nb,r,2,{200000+delay}\n')
                return packet_timing(path)
            corrected=calibrate_packets(report(18000),report(8000),2)
            self.assertAlmostEqual(corrected['median_m'], 2+1e-8*C)
            self.assertAlmostEqual(corrected['median_clock_ratio_ppm'],0)


if __name__ == '__main__':
    unittest.main()
