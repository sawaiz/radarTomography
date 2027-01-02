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
