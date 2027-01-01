"""Known receiver phase steps, wrong packets and interrupted USB series."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fixed_pair
from pair_phase import measure
from rotate_iq import estimate
from test_rotate import record


def pilots(phase, step, hz, seed=7):
    # Both recordings share the TX phase jump. Only the test path
    # gets the additional phase step. CFO runs throughout the gap.
    a = record(2304, hz, phase, seed=3, payload_us=76)
    b = record(6400, hz, phase + 117 + step + 360*hz*256e-6, seed=seed, payload_us=76)
    a[5000:] = b[5000:]
    return a


class FixedPair(unittest.TestCase):
    def test_injected_phase(self):
        x = pilots(170,0,3500)
        fits = estimate(x,16,pair=True)
        self.assertAlmostEqual(fits[1]['ltf_us']-fits[0]['ltf_us'],256,delta=.03)
        for step in (0,25,-35):
            r = measure([x,pilots(-140,step,-6000)])
            self.assertAlmostEqual(r['long_deg'],step,delta=4)

    def test_missing_and_mismatched(self):
        with self.assertRaises(ValueError):
            estimate(record(2304,3500,20),16,pair=True)
        with self.assertRaisesRegex(ValueError,'payload disagreement'):
            measure([pilots(0,0,500),pilots(0,0,1000,seed=300)])

    def test_no_send_after_bad_arm(self):
        from unittest.mock import MagicMock
        devices = [MagicMock() for _ in 'ABC']
        with tempfile.TemporaryDirectory() as d, patch.object(
            fixed_pair,'connect',side_effect=list(zip(devices,'ABC'))), patch.object(
            fixed_pair,'command',side_effect=['PAIR 1 16 350000 160']*3+['ARMED PAIR','ERR']):
            with self.assertRaisesRegex(ValueError,'arm'):
                fixed_pair.capture(list('ABC'),Path(d)/'session')
            devices[0].write.assert_called_once_with(b'ROTATE RESET\n')

    def test_short_first_payload(self):
        pair = [pilots(0,0,500),pilots(0,0,1000)]
        for w in pair:
            w[3100:3900] = 42<<20
        with self.assertRaisesRegex(ValueError,'incomplete first pilot'):
            measure(pair)

    def test_bad_sequence(self):
        from unittest.mock import MagicMock
        dev = MagicMock()
        dev.readline.return_value = b'IQPAIR aabb1122 1 1234 1234\n'
        with self.assertRaises(ValueError):
            fixed_pair.drain(dev,'B','aabb1122',1,None)
