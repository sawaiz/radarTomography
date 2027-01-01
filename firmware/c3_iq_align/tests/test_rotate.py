"""Synthetic ADC records and three USB protocol endpoints. No radios required."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zlib
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import rotate_c3 as host
from rotate_iq import LEAD_US,N,SIGNS,estimate,payload_match,compare


def record(start, hz, phase, seed=5, rate=16, payload_us=44):
    FS=rate*1e6
    # Independently synthesize a continuous periodic training field via a
    # 5x oversampled 20 MHz IFFT, including the two band-edge tones.
    freq=np.zeros(320,complex)
    freq[np.arange(-26,27)]=SIGNS
    period=np.fft.ifft(freq)*320/np.sqrt(52)
    t=np.arange(N)-start
    rng=np.random.default_rng(seed)
    data=rng.normal(size=payload_us*rate)+1j*rng.normal(size=payload_us*rate)
    x=np.zeros(N,complex)
    m=(t>=0)&(t<8*rate)
    x[m]=np.interp((t[m]*100e6/FS-160)%320,np.arange(321),np.r_[period,period[0]])
    m=(t>=8*rate)&(t<payload_us*rate)
    x[m]=np.interp(t[m],np.arange(payload_us*rate),data)
    x*=60*np.exp(1j*(2*np.pi*hz*t/FS+np.deg2rad(phase)))
    x+=rng.normal(size=N)+1j*rng.normal(size=N)
    bits=lambda a: np.rint(a).astype('i4')&1023
    return (bits(x.real)|(bits(-x.imag)<<10)|(42<<20)).astype('<u4')


class Port:
    version=1
    def __init__(self,label):
        self.label=label
        self.lines=[]
        self.raw=b''
        self.uid='02:00:00:00:00:0'+str('ABCD'.index(label))
        self.armed=None
        self.is_open=False

    def open(self): self.is_open=True
    def close(self): self.is_open=False
    def reset_input_buffer(self): self.lines=[]
    def readline(self): return self.lines.pop(0)
    def read(self,n):
        chunk,self.raw=self.raw[:n],self.raw[n:]
        return chunk

    def write(self,packet):
        cmd=packet.decode().strip().split()
        if cmd==['ROTATE?']:
            self.lines.append(f'ROTATE {self.version} {self.uid} READY\n'.encode())
        elif cmd[1] in ('RX','IQ','LATE'):
            self.rate=int(cmd[5]) if cmd[1]!='RX' else 16
            self.lead=16 if cmd[1]=='LATE' else LEAD_US[self.rate]
            self.armed=cmd[2:4]
            self.lines.append(b'ARMED\n' if self.rate==16 else
                              f'ARMED {self.rate} {self.lead}\n'.encode())
        elif cmd[1]=='TX':
            token=cmd[2]
            self.sent.append(self.label)
            self.lines.append(f'SENT {token}\n'.encode())
            observers=[p for p in self.peers.values() if p!=self]
            for i,p in enumerate(observers):
                assert p.armed==[token,self.uid]
                lead=p.lead
                p.raw=record((lead+32)*p.rate+.25+i*20,38000-i*60000,20+i*57,rate=p.rate).tobytes()
                p.lines.extend([f'PILOT {token} 100 {(30100 if p.version==2 else 20100)-lead}\n'.encode(),
                                f'DATA {N} {zlib.crc32(p.raw):08x} {round(N/p.rate)}\n'.encode()])
        else:
            assert cmd==['ROTATE','RESET']
            self.armed=None


class Tests(unittest.TestCase):
    def test_offsets(self):
        a=record(8000.22,-73000,167)
        b=record(6390.65,91000,-150)
        fits=[estimate(a),estimate(b)]
        diff=compare(*fits)
        self.assertAlmostEqual(diff['phase_deg'],43,delta=4)
        self.assertAlmostEqual(diff['local_lag_ns'],(6390.65-8000.22)*62.5,delta=4)
        self.assertAlmostEqual(diff['relative_cfo_hz'],164000,delta=2000)
        self.assertGreater(payload_match([a,b],fits),.5)
        self.assertLess(payload_match([a,record(6390.65,91000,-150,7)],fits),.35)

    def test_repeatability(self):
        slots=[dict(ok=True,tx='A',second_minus_first=dict(phase_deg=p,local_lag_ns=1.,
                   amplitude_db=3.)) for p in (-179,179)]
        stats=host.repeatability(slots+[dict(ok=False,tx='A')])
        self.assertEqual(stats['A']['count'],2)
        self.assertGreater(stats['A']['phase_concentration'],.999)

    def test_bad_samples(self):
        x=record(6000,0,0)
        clipped=x.copy()
        clipped[1]=(42<<20)|511
        changed=x.copy()
        changed[1]^=1<<20
        double=x.copy()
        double[3000:3800]=x[6000:6800]
        for v in (np.zeros_like(x),x[:-1],clipped,changed,double):
            with self.assertRaises(ValueError): estimate(v)

    def test_session(self):
        for rate in LEAD_US:
            with self.subTest(rate=rate):
                self.session(rate)

    def test_late_80(self):
        self.session(80,True)
        with self.assertRaises(ValueError):
            host.trigger_lead(40,True)
        with tempfile.TemporaryDirectory() as d, patch.object(host,'command',return_value='ARMED 80 32') as cmd:
            result=host.slot(dict.fromkeys('ABC'),{'A':'mac'},'A',42,Path(d)/'failed',80,True)
            self.assertFalse(result['ok'])
            self.assertEqual(cmd.call_count,1)

    def test_long_interval(self):
        with patch.object(Port,'version',2):
            self.session(40)

    def test_mixed_intervals_rejected_before_tx(self):
        ports=[Port(k) for k in 'ABC']
        ports[1].version=2
        Port.sent=[]
        with tempfile.TemporaryDirectory() as d, patch.object(host.serial,'Serial',side_effect=ports):
            with self.assertRaisesRegex(ValueError,'mixed'):
                host.run(list('ABC'),2000000,42,1,Path(d)/'mixed',40)
        self.assertEqual(Port.sent,[])

    def test_four(self):
        self.session(40,labels='ABCD')

    def session(self,rate,late80=False,labels='ABC'):
        Port.sent=[]
        Port.peers={k:Port(k) for k in labels}
        with tempfile.TemporaryDirectory() as d, patch.object(host.time,'sleep'), \
             patch.object(host.serial,'Serial',side_effect=list(Port.peers.values())*len(labels)):
            out=Path(d)/'test'
            self.assertTrue(host.run(list(labels),2000000,42,1,out,rate,late80))
            self.assertEqual(Port.sent,list(labels))
            self.assertEqual(len(list(out.glob('*/*.raw'))),len(labels)*(len(labels)-1))
            report=json.loads((out/'session.json').read_text())
            self.assertEqual(report['interval_us'],30000 if Port.version==2 else 20000)
            self.assertEqual(report['valid'],len(labels))
            self.assertEqual(report['rate_msps'],rate)
            self.assertEqual(report['lead_us'],16 if late80 else LEAD_US[rate])
            for slot in report['slots']:
                self.assertEqual(len(slot['relative_to_first']),len(labels)-2)
                pairs=slot['reference_pairs']
                self.assertEqual(len(pairs),3 if len(labels)==4 else 1)
                for pair in pairs.values():
                    self.assertGreater(pair['suppression_db'],10)
                    self.assertEqual(len(pair['residual_db']),2*rate+1)
                diff=slot['second_minus_first']
                self.assertAlmostEqual(diff['local_lag_ns'],20000/rate,delta=4)
                self.assertAlmostEqual(diff['phase_deg'],57,delta=4)
            for label in labels:
                self.assertEqual(report['launch_offset'][label],
                                 dict(count=len(labels)-1,median_us=0,min_us=0,max_us=0))

    def test_rate_and_window_guards(self):
        with tempfile.TemporaryDirectory() as d, patch.object(host,'command',return_value='ARMED 40 120') as cmd:
            result=host.slot(dict.fromkeys('ABC'),{'A':'mac'},'A',42,Path(d)/'failed',80)
            self.assertFalse(result['ok'])
            self.assertEqual(cmd.call_count,1)
        for rate in (40,80):
            with self.assertRaises(ValueError):
                estimate(record(N-20*rate,10000,45,rate=rate),rate)
        with self.assertRaises(ValueError):
            estimate(record(6000,0,0),20)

    def test_half_sample(self):
        for rate in LEAD_US:
            for frac in (.45,.5,.55):
                fit=estimate(record(6000+frac,62000,-42,rate=rate),rate)
                self.assertAlmostEqual(fit['ltf_sample'],6000+frac,delta=.1)
                self.assertAlmostEqual(fit['phase_deg'],-42,delta=5)

    def test_no_send_after_arm_failure(self):
        with tempfile.TemporaryDirectory() as d, patch.object(host,'command',side_effect=['ARMED','ERR']) as cmd:
            result=host.slot(dict.fromkeys('ABC'),{'A':'mac'},'A',42,Path(d)/'failed')
            self.assertFalse(result['ok'])
            self.assertEqual(cmd.call_count,2)


if __name__=='__main__':
    unittest.main()
