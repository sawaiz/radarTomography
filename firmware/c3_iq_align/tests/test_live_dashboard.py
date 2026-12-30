"""Simulate ESP-SDR serial bursts with no hardware and no persistent capture files."""
import json
from pathlib import Path
import sys,tempfile,unittest,zlib
from unittest.mock import patch
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import live_dashboard as ui


class FakePort:
    def __init__(self,*args,**kwargs):
        self.data=b''
        self.line=b''
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def write(self,cmd):
        if cmd.startswith((b'FREQ',b'GAIN')):
            self.line=b'OK\n'
            return
        assert cmd==b'CAP 16380 1\n',cmd
        a=np.arange(16380)*np.pi/8
        self.data=((np.rint(200*np.cos(a)).astype('<i4')&1023)|
                   ((np.rint(-200*np.sin(a)).astype('<i4')&1023)<<10)).tobytes()
        self.line=f'DATA 16380 {zlib.crc32(self.data):08x} 400\n'.encode()
    def read(self,n):
        data,self.data=self.data[:n],self.data[n:]
        return data
    def readline(self):return self.line

class ReceiverTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for obj in [patch.object(ui,'LIVE',Path(tmp.name)),patch.object(ui,'ports',return_value=['/dev/cu.usbmodemA']),
                    patch('serial.Serial',FakePort)]:
            obj.start();self.addCleanup(obj.stop)
        self.w=ui.Waterfall()
    def test_repeat(self):
        for count in (1,5):
            ui.write_measure(dict(rate_msps=40,repeat=count,center_mhz=2412,gain=40,run=True,interval_s=0,averages=1))
            # The worker goes idle after the last requested burst.
            with patch.object(ui.time,'sleep',side_effect=StopIteration),self.assertRaises(StopIteration):
                ui._watch()
            self.assertFalse(ui.read_measure()['run'])
            self.assertEqual(self.w.payload()['captures'],1 if count==1 else 6)
        self.assertEqual(self.w.payload()['rows'],480)
        ui.write_measure(dict(mode='burst',fft=512,averages=1))
        data=self.w.payload()
        self.assertEqual(data['rows'],62)
        self.assertEqual(len(data['row_ns']),62)
        last=np.frombuffer(ui.base64.b64decode(data['rows_b64']),dtype='u1')[-512:]
        self.assertEqual(np.argmax(last),256+32)
        self.assertEqual(data['latest']['clipped'],0)
        ui.write_measure(dict(rate_msps=16))
        self.assertEqual(self.w.payload()['rows'],0)
    def test_stop_after_error(self):
        ui.write_measure(dict(run=True,port='missing'))
        with patch.object(ui.time,'sleep',side_effect=StopIteration),self.assertRaises(StopIteration):
            ui._watch()
        self.assertFalse(ui.read_measure()['run'])
        self.assertEqual(ui._status()['state'],'fail')
    def test_bounds(self):
        for bad in [dict(wire='UNKNOWN'),dict(fft=32),dict(gain=300),dict(center_mhz=915),dict(repeat=-1)]:
            with self.assertRaises(ValueError):ui.write_measure(bad)
    def test_companion(self):
        ui.write_measure(dict(run=True,rate_msps=40))
        with patch.object(ui,'COMPANION',True):
            self.assertTrue(ui.legacy_running())
            self.assertFalse(ui.read_measure()['run'])
            ui.write_measure(dict(run=False,rate_msps=16))
        self.assertTrue(ui.read_measure()['run'])
        self.assertEqual(ui.read_measure()['rate_msps'],40)

if __name__=='__main__':unittest.main()
