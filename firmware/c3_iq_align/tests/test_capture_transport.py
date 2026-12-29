"""No hardware. Fragmented serial reads exercise the capture and trigger path."""
import io
import json
from pathlib import Path
import sys
import tempfile
from threading import Event
import unittest
from unittest.mock import patch
import zlib
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pull_c3_bench as bench
from three_c3 import inventory, smoke


class Device(io.BytesIO):
    def __init__(self, messages):
        super().__init__()
        self.messages=iter(messages)

    def reset_input_buffer(self):
        pass

    def write(self, data):
        command, response=next(self.messages)
        assert data == (command+'\n').encode(), data
        assert not self.read()
        self.seek(0)
        self.truncate()
        super().write(response)
        self.seek(0)

    def read(self,n=-1):
        return super().read(min(n,11))


class Transport(unittest.TestCase):
    def test_identities(self):
        def board(i,role='RX'):
            return Device([('BENCH?',f'BENCH 1 C3 {role} 01:02:03:04:05:{i:02x}\n'.encode())])
        with patch('serial.Serial',side_effect=[board(1),board(2),board(3)]):
            self.assertEqual(len(inventory(['a','b','c'],2000000,['RX']*3)),3)
        with patch('serial.Serial',side_effect=[board(2),board(2)]), self.assertRaises(ValueError):
            inventory(['a','b'],2000000,['RX','RX'])
        with patch('serial.Serial',return_value=board(1)), self.assertRaises(ValueError):
            inventory(['a'],2000000,['FIXTURE_TX'])

    def test_smoke(self):
        words=np.arange(256,dtype='<u4')*1025 | (42<<20)
        messages=[('LIMITS?',b'LIMITS {"gain":[10,60,1]}\n'),('FREQ 2412',b'OK\n'),
                  ('GAIN MANUAL 42',b'OK\n'),('GAIN?',b'GAIN MANUAL 42 0 60 0\n')]
        for rate in [6,1,0]:
            wire=words.tobytes() if rate else bytes(1024)
            messages.append((f'CAP 256 {rate}',f'DATA 256 {zlib.crc32(wire):08x} 16\n'.encode()+wire))
        self.assertEqual([x['ok'] for x in smoke(Device(messages),42,256)],[True,True,False])

    def test_bad_dwell(self):
        self.assertFalse(bench.dwell_quality(np.zeros((1600,2)))["ok"])
        self.assertFalse(bench.dwell_quality(np.array([[0,0],[511,10]]))["ok"])

    def test_three_board_session(self):
        # Exercise both arm handshakes, the dwell payload and the compiled
        # estimator on two complete observer records with quiet margins.
        def frame(data):
            return f'DATA {len(data)//4} {zlib.crc32(data):08x} 100\n'.encode()+data
        def identity(port):
            role="FIXTURE_TX" if port=="A" else "RX"
            return ("BENCH?",f"BENCH 1 C3 {role} 00:01:02:03:04:0{port}\n".encode())
        t=np.arange(16380)/16e6
        tone=np.exp(2j*np.pi*1.018e6*t+1j*np.deg2rad(37)*(t>=420e-6))
        mask=((t>=100e-6)&(t<220e-6)) | ((t>=420e-6)&(t<540e-6))
        words=bench._encode_c3_words(160*mask*tone,42)
        response=b'ARMED\nTRIGGER 1 52 53\n'+frame(words.astype('<u4').tobytes())
        probes=[('VERSION?',b'VERSION test\n'),('CAPS',b'CAPS TEST\n'),
                ('FREQ 2411',b'OK\n'),('GAIN MANUAL 42',b'OK\n'),('CAPPHASE OFF',b'OK\n'),
                ('ARMCAP 16380 6',response)]
        tx=[identity("A"),("TXRX 2412 120 100 120 120 FIXTURE 100",
                           b'TXRX OK 2412 120 100 120 120\n'+frame(words[1600:3200].astype('<u4').tobytes()))]
        opens={port:iter([[identity(port)], tx if port=="A" else probes]) for port in "ABC"}
        def connect(port,*args,**kwargs):
            return Device(next(opens[port]))
        with tempfile.TemporaryDirectory() as tmp:
            argv=['bench','--mode','txrx','--fixture-confirmed','--ports','A','B','C',
                  '--center-mhz','2411','--rate-msps','16','--manual-gain','42','--output-dir',tmp]
            with patch.object(sys,'argv',argv),patch('serial.Serial',side_effect=connect), \
                    patch.object(bench.render_mod,'render',return_value={}):
                bench.main()
            out=json.loads((Path(tmp)/'txrx_observer.json').read_text())
            self.assertTrue(out['ok'],out)
            self.assertEqual(set(out['observers']),{'nodeB','nodeC'})
            for observer in out['observers'].values():
                self.assertAlmostEqual(observer['delta_phase_deg'],37,delta=1)
            self.assertEqual(np.load(Path(tmp)/'tx_dwell.iq.npy').shape,(1600,2))

    def test_modes(self):
        for arm in (False,True):
            words = np.arange(256,dtype='<u4')|(42<<20)
            if arm:
                cmd='ARMCAP 256 6'
                wire=words.tobytes()
                prefix=b'ARMED\nTRIGGER 4 1200 1203\n'
            else:
                cmd='CAP20 256 6'
                words &= 0xfffff
                wire=b''.join((i+((i+1)<<20)).to_bytes(5,'little') for i in range(0,256,2))
                prefix=b''
            frame=prefix+f'DATA 256 {zlib.crc32(wire):08x} 16\n'.encode()+wire
            dev=Device([('VERSION?',b'VERSION test\n'),('CAPS',b'CAPS TEST\n'),
                        ('GAIN MANUAL 42',b'OK\n'),(cmd,frame)])
            with tempfile.TemporaryDirectory() as folder, patch('serial.Serial',return_value=dev):
                name=Path(folder)/'nodeB'
                ack=Event() if arm else None
                record=bench.pull_cap20('fake',2000000,256,16,name,['GAIN MANUAL 42'],cmd,armed=ack)
                np.testing.assert_array_equal(np.fromfile(name.with_suffix('.raw'),'<u4'),words)
                self.assertEqual(record['gain_index'],42 if arm else None)
                self.assertEqual(record,json.loads(name.with_suffix('.json').read_text()))
                if arm:
                    self.assertTrue(ack.is_set())
                    self.assertEqual(record['trigger']['capture_us'],1203)


if __name__=='__main__':
    unittest.main()
