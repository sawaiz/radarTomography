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


def reference(tone=None, rate=40, pair=False):
    if rate not in (40,80) or (pair and tone is not None):
        raise ValueError('Choose a supported rate and one waveform')
    t = np.arange(80*rate)/rate
    half = 20 if pair else 40
    u = t%half
    a = np.where(t%(2*half)<half,1,-1)*np.pi*10*u*(u/half-1)
    if tone is not None:
        a = 2*np.pi*tone*t
    x = np.exp(1j*a)*np.minimum(1,np.minimum(t%(2*half),2*half-t%(2*half))/.25)
    return dict(format='MICROWAVE_IQ_1',rate_msps=rate,duration_us=80,**(dict(pairs=2) if pair else {}),**(dict(sweep_mhz=10) if tone is None else dict(tone_mhz=tone)),
                iq=np.column_stack([x.real,x.imag]).tolist())


def frame(dev):
    msg = request(dev,'FRAME?').split()
    if len(msg)!=2 or msg[0]!='FRAME' or not 0<=int(msg[1])<2048:
        raise RuntimeError('No USB frame counter')
    return int(msg[1])


def connect(stack,ports):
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
    return tx,rx,ids


def pilot_reference():
    ref = reference(rate=80,pair=True)
    t = np.arange(6400)/80
    iq = np.array(ref['iq'])
    carrier = .4*np.exp(2j*np.pi*6*t)*np.minimum(1,np.minimum(t,80-t)/.25)
    ref.update(pilot_mhz=6,pilot_ratio=.4,
               iq=(iq+np.column_stack([carrier.real,carrier.imag])).tolist())
    return ref


def read_channel(dev, mode, *, dual=False):
    info = {}
    if mode:
        line = dev.readline().split()
        if len(line)!=7 or line[0]!=b'PILOT':
            raise ValueError(f'Bad pilot report {line!r}')
        first,a,b,power,elapsed,compute = map(int,line[1:])
        if not (0<=first<=237 and max(abs(a),abs(b))<=180000 and
                (4030<=elapsed<=4100 if dual else 1000<=elapsed<=1100)):
            raise ValueError('Pilot report outside bounds')
        info.update(first=first,phase_mdeg=[a,b],power=power,elapsed_us=elapsed,compute_us=compute)
        if mode=='compact':
            return None,info
    data,meta = read_burst(dev,16380,'CAP')
    return data,{**info,**meta}


def capture(ports,output,play_once=False,tone=None,peak=24,rx_frame=None,rate=40,pair=False,rx_rate=16,session=None,pilot=None):
    if pilot and (pilot not in ('raw','compact') or rate!=80 or rx_rate!=16 or tone is not None or not pair):
        raise ValueError('Pilot requires 80 TX, 16 RX and paired sweeps')
    if rx_rate not in (16,80) or (rx_rate==80 and rate!=80):
        raise ValueError("80 MS/s RX requires 80 MS/s TX")
    if rx_frame is None:
        rx_frame = 6 if rate==80 else 3
    if len(set(ports))!=3:
        raise ValueError('Three distinct devices required')
    output.mkdir(parents=True,exist_ok=False)
    ref = pilot_reference() if pilot else reference(tone,rate,pair)
    rate,words = encode(ref,peak=peak)
    (output/'reference.json').write_text(json.dumps(ref))
    with ExitStack() as stack:
        if session is None:
            session = connect(stack,ports)
        tx,rx,ids = session
        before = time.monotonic()
        check = upload(tx,rate,words)
        upload_s = time.monotonic()-before
        try:
            probe = request(tx,'IQPROBE')
            print(probe,flush=True)
            if not probe.startswith('CRC_US '):
                raise RuntimeError('Timing probe unavailable')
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
            host_time = time.monotonic()
            target = (frame(tx)+500)%2048
            arm = "FRAME80" if rx_rate==80 else "FRAMECAP"
            if pilot:
                arm = 'PILOTRAW' if pilot=='raw' else 'PILOTMIN'
            for dev in rx:
                if request(dev,f'{arm} {(target+rx_frame)%2048}')!='ARMED':
                    raise RuntimeError('Receiver did not arm')
            if not 100<=(target-frame(tx))%2048<=500:
                raise RuntimeError('Too little time to schedule shot')
        except Exception:
            abort(tx)
            raise
        report = dict(pilot=pilot,upload_s=upload_s,rate_msps=rx_rate,host_time=host_time,gain=44,peak=peak,probe=probe,rx_frame=rx_frame,ids=ids,crc=check,target=target,frames=seen)
        if play_once:
            # One request only. Preserve both receiver captures even after TX errors.
            (output/'attempt').touch(exist_ok=False)
            tx.write(f'FRAMEPLAY FIXTURE {target} {check}\n'.encode())
            report['tx']=tx.readline().decode(errors='replace').strip()
        else:
            abort(tx)
            report['tx']='disarmed'
        print(report['tx'],flush=True)
        read_start = time.monotonic()
        with ThreadPoolExecutor(2) as pool:
            jobs=[pool.submit(read_channel,d,pilot) for d in rx]
            for i,job in enumerate(jobs):
                try:
                    raw,meta=job.result()
                    if raw is not None:
                        raw.tofile(output/f'rx{i}.raw')
                    report[f'rx{i}']=meta
                except Exception as exc:
                    report[f'rx{i}']=str(exc)
        report['read_s'] = time.monotonic()-read_start
        (output/'report.json').write_text(json.dumps(report,indent=2))
        print(report)
        if not all(isinstance(report[f'rx{i}'],dict) for i in range(2)):
            raise RuntimeError('Incomplete captures')
        if play_once and not report['tx'].startswith(f'DAC_DONE {rate} {80*rate} '):
            raise RuntimeError('TX status uncertain. No retry.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--ports',nargs=3,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--play-once',action='store_true')
    p.add_argument('--tone',type=float,choices=[-2.5,-1.25,1.25,2.5],help='Baseband MHz')
    p.add_argument('--peak',type=int,default=24)
    p.add_argument('--rx-frame',type=int,choices=range(9))
    p.add_argument('--rate', type=int, choices=[40,80], default=40)
    p.add_argument('--pair', action='store_true', help='Two identical 40 us up/down pilots')
    capture(**vars(p.parse_args()))
