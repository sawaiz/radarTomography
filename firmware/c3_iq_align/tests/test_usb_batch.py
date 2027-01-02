"""Offline batch protocol checks, including SOF rollover and stale data."""
from io import BytesIO
from pathlib import Path
import sys
import unittest
import zlib

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from usb_batch import scheduled,collect,run,WORDS
from usb_chirp import pilot_reference
from iqtx import encode,crc


class BatchTest(unittest.TestCase):
    def test_waveform_and_rollover(self):
        rate,words = encode(pilot_reference(),24)
        self.assertEqual((rate,len(words),crc(words)),(80,6400,'7aa71391'))
        self.assertEqual([scheduled(2044,i,True) for i in range(4)],[2,1052,54,1104])
        tx = BytesIO(b'TXSHOT 0 2044 82 6400\nTXSHOT 1 1046 81 6345\nEND\n')
        self.assertEqual(collect(tx,2,2044,False),[(82,6400),(81,6345)])

    def test_fail_closed(self):
        for msg in (b'TXSHOT 0 0 82 6345\n',b'TXSHOT 1 1 82 6300\n',
                    b'TXSHOT 0 1 90 6400\n',b'ERR series\n'):
            with self.assertRaises((ValueError,RuntimeError)):
                collect(BytesIO(msg),1,1,False)
        with self.assertRaises(ValueError):
            run(['a','b','c'],None,5,1,True)

    def test_buffer_crc(self):
        data = bytes(4*WORDS)
        header = (b'SHOT 0 2 384\nPILOT 12 3000 -4000 12 1026 3000\n' +
                  f'DATA {WORDS} {zlib.crc32(data):08x} 0\n'.encode())
        info,raw = collect(BytesIO(header+data+b'END\n'),1,2044,True)[0]
        self.assertEqual((info['crop'],info['elapsed_us'],len(raw)),(384,1026,WORDS))
        with self.assertRaises(ValueError):
            collect(BytesIO(header+b'1'+data[1:]+b'END\n'),1,2044,True)
