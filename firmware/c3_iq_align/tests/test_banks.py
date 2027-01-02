"""Offline checks for IQ boundary measurements and USB block parsing."""
from io import BytesIO
from pathlib import Path
import sys
import unittest
import zlib
import numpy as np
from scipy.signal import resample_poly

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from bank_analysis import measure, FS
from usb_chirp import reference
from usb_batch import collect, WORDS


class Port(BytesIO):
    @property
    def in_waiting(self):
        return min(131, len(self.getvalue())-self.tell())


class BankTests(unittest.TestCase):
    def test_pilot_step(self):
        i,q = np.array(reference(rate=80,pair=True)['iq']).T
        x = resample_poly(i+1j*q,1,5)
        t = np.arange(len(x))/FS
        for jump in (0,135,-135):
            pilot = .4*np.exp(2j*np.pi*6e6*t)
            pilot[640:] *= np.exp(1j*np.deg2rad(jump))
            y = (x+pilot)*np.exp(2j*np.pi*7200*t)
            steps,phase = measure(y,x,[640],7200)
            self.assertAlmostEqual(steps[0],jump,places=5)
            self.assertEqual(len(phase),20)

    def test_banks(self):
        data = bytes(range(256))*(WORDS//64)
        packet = (b'SHOT 0 2 384\nBANKS 8192 8188 31 490 1002 1514 2026 0\n'
                  b'PILOT 12 3000 -4000 12 1026 3000\n' +
                  f'DATA {WORDS} {zlib.crc32(data):08x} 0\n'.encode()+data+b'END\n')
        info,raw = collect(Port(packet),1,2044,True,True)[0]
        self.assertEqual(info['edges'],[490,1002,1514,2026])
        self.assertEqual(raw.tobytes(),data)
        with self.assertRaises(ValueError):
            collect(Port(packet.replace(b'8188',b'8187')),1,2044,True,True)

    def test_dual(self):
        data = bytes(range(256))*(WORDS//64)
        packet = (b'SHOT 0 2 4608\nDUAL 4061 3 15809 4 256 5314 0\n'
                  b'PILOT 78 3000 -4000 12 4061 3000\n' +
                  f'DATA {WORDS} {zlib.crc32(data):08x} 0\n'.encode()+data+b'END\n')
        info,raw = collect(Port(packet),1,2044,True,dual=True)[0]
        self.assertEqual(info['edges'],[706])
        self.assertEqual(raw.tobytes(),data)
        for old,new in [(b'5314 0',b'5314 1'),(b'3 15809',b'2 15809'),
                        (b'4061 3000',b'4062 3000'),(b'256 5314',b'0 5314')]:
            with self.assertRaises(ValueError):
                collect(Port(packet.replace(old,new)),1,2044,True,dual=True)

    def test_endurance(self):
        from dual_probe import stream_report
        values = [1200001,1171,14322,1172,288,0,75008]
        self.assertAlmostEqual(stream_report(values)['observed_msps'],16,places=4)
        for idx in (0,1,2,3,4):
            bad = values.copy()
            bad[idx] = 0
            with self.assertRaises(ValueError):
                stream_report(bad)
