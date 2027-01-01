"""One shielded 2437 MHz experiment. No RF unless --play-once is explicit."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import json
from pathlib import Path
import time
import numpy as np
import serial
from burst_wire import read_burst
from iqtx import upload, encode, abort
from three_c3 import request, identify


def reference():
    t = np.arange(3200)/40
    u = t%40
    a = np.where(t<40,1,-1)*np.pi*10*u*(u/40-1)
    x = np.exp(1j*a)*np.minimum(1,np.minimum(t,80-t)/.25)
    return dict(format='MICROWAVE_IQ_1',rate_msps=40,duration_us=80,sweep_mhz=10,
                iq=np.column_stack([x.real,x.imag]).tolist())


def frame(dev):
    msg = request(dev,'FRAME?').split()
    if len(msg)!=2 or msg[0]!='FRAME' or not 0<=int(msg[1])<2048:
        raise RuntimeError('No USB frame counter')
    return int(msg[1])


def capture(ports,output,play_once=False):
    if len(set(ports))!=3:
        raise ValueError('Three distinct devices required')
    output.mkdir(parents=True,exist_ok=False)
    ref = reference()
    rate,words = encode(ref,peak=24)
    (output/'reference.json').write_text(json.dumps(ref))
    with ExitStack() as stack:
        devices = []
        for port in ports:
            dev = serial.Serial(None,2000000,timeout=3,write_timeout=2)
            dev.dtr=dev.rts=False
            dev.port=port
            dev.open()
            stack.callback(dev.close)
            dev.reset_input_buffer()
            # Flush pending USB boot fragments before strict identification.
            dev.write(b'BENCH?\n')
            time.sleep(.15)
            dev.reset_input_buffer()
            devices.append(dev)
        tx,*rx = devices
        ids = [identify(d,'RX' if i else 'FIXTURE_TX') for i,d in enumerate(devices)]
        if len(set(ids))!=3:
            raise RuntimeError('Duplicate radio')
        for dev in rx:
            for cmd in ('FREQ 2437','GAIN MANUAL 44'):
                if request(dev,cmd)!='OK':
                    raise RuntimeError('RX setup')
            if request(dev,'GAIN?').split()[:3]!=['GAIN','MANUAL','44']:
                raise RuntimeError('Gain mismatch')
        check = upload(tx,rate,words)
        try:
            seen = []
            for _ in range(3):
                seq = [frame(d) for d in [tx,*rx,tx]]
                print('USB frames',seq,flush=True)
                steps = [(b-a)%2048 for a,b in zip(seq,seq[1:])]
                if sum(steps)>50:
                    raise RuntimeError('Frame clocks inconsistent')
                seen.append(seq)
                time.sleep(.025)
            if any(len({s[k] for s in seen})!=3 for k in range(3)):
                raise RuntimeError('Stalled USB frame clock')
            target = (frame(tx)+500)%2048
            for dev in rx:
                if request(dev,f'FRAMECAP {target}')!='ARMED':
                    raise RuntimeError('Receiver did not arm')
            if not 100<=(target-frame(tx))%2048<=500:
                raise RuntimeError('Too little time to schedule shot')
        except Exception:
            abort(tx)
            raise
        report = dict(rate_msps=16,gain=44,peak=24,crc=check,target=target,frames=seen)
        if play_once:
            # One request only. Preserve both receiver captures even after TX errors.
            (output/'attempt').touch(exist_ok=False)
            tx.write(f'FRAMEPLAY FIXTURE {target} {check}\n'.encode())
            report['tx']=tx.readline().decode(errors='replace').strip()
        else:
            abort(tx)
            report['tx']='disarmed'
        print(report['tx'],flush=True)
        with ThreadPoolExecutor(2) as pool:
            jobs=[pool.submit(read_burst,d,16380,'CAP') for d in rx]
            for i,job in enumerate(jobs):
                try:
                    raw,meta=job.result()
                    raw.tofile(output/f'rx{i}.raw')
                    report[f'rx{i}']=meta
                except Exception as exc:
                    report[f'rx{i}']=str(exc)
        (output/'report.json').write_text(json.dumps(report,indent=2))
        print(report)
        if not all(isinstance(report[f'rx{i}'],dict) for i in range(2)):
            raise RuntimeError('Incomplete captures')
        if play_once and not report['tx'].startswith('DAC_DONE 40 3200 '):
            raise RuntimeError('TX status uncertain. No retry.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--ports',nargs=3,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--play-once',action='store_true')
    capture(**vars(p.parse_args()))
