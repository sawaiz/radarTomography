"""Finite shielded C3 test. One verified waveform per batch. No RF by default."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import json
from pathlib import Path
import time
from burst_wire import read_burst
from iqtx import abort, encode, upload
from three_c3 import request
from usb_chirp import connect, frame, pilot_reference, read_channel

PERIOD = 1050
WORDS = 2048


def scheduled(target, index, rx=False):
    return (target+PERIOD*index+6*int(rx))%2048


def fields(dev, label, n):
    msg = dev.readline().split()
    if len(msg)!=n+1 or msg[0]!=label:
        raise RuntimeError(f'Expected {label!r}, received {msg!r}. No retry.')
    return tuple(map(int,msg[1:]))


class BufferedPort:
    """Drain USB in blocks even when metadata lines precede a large payload."""
    def __init__(self, dev):
        self.dev = dev
        self.buf = bytearray()

    def readline(self):
        while b'\n' not in self.buf:
            if len(self.buf)>256:
                raise ValueError('Missing batch header')
            block = self.dev.read(max(1,self.dev.in_waiting))
            if not block:
                raise TimeoutError('No batch header')
            self.buf.extend(block)
        n = self.buf.index(10)+1
        return self.read(n)

    def read(self,n):
        data = bytes(self.buf[:n])
        del self.buf[:n]
        if len(data)<n:
            data += self.dev.read(n-len(data))
        return data


def ring_report(values):
    us, wraps, index, swaps, readable, edge, holes = values
    if not (4030<=us<=4100 and wraps==3 and 15800<=index<16384 and swaps==4
            and 240<=readable<=256 and 5200<=edge<5500 and holes==0):
        raise ValueError(f'Invalid dual SRAM report {values}')
    return dict(active_us=us,wraps=wraps,index=index,switches=swaps,
                live_nonzero=readable,edge=edge,holes=holes)


def track_report(dev,count,offset):
    us,n,maximum,slow,other,peak,first,power,locked = fields(dev,b'TRACK',9)
    phase = fields(dev,b'PHASE',18)
    if not (n==1+(count-1)*1250 and -200<=us-n*840<=1100 and
            0<=maximum<512 and 0<slow<820 and 0<=other<=n-count and peak>=0
            and 0<=first<=192 and offset==min(11392,max(0,first*64-384))
            and power>=0 and locked in (0,1) and (not locked or power>=60)
            and all(abs(b-a)<=180000 for a,b in zip((0,)+phase,phase))
            and (locked or not any(phase))):
        raise ValueError('Invalid continuous tracker telemetry')
    return dict(active_us=us,sections=n,max_carry=maximum,compute_us=slow,
                other_locks=other,other_peak=peak,first=first,power=power,locked=bool(locked),
                track_mdeg=phase,phase_mdeg=[phase[4],phase[14]])


def collect(dev, count, target, receiver, banks=False,dual=False,track=False):
    if receiver and hasattr(dev,'in_waiting'):
        dev = BufferedPort(dev)
    rows = []
    for i in range(count):
        expected = scheduled(target,i,receiver)
        if receiver:
            idx,stamp,offset = fields(dev,b'SHOT',3)
            if not 0<=offset<=16380-WORDS:
                raise ValueError('Invalid crop')
            if banks:
                lo,hi,changes,*edges = fields(dev,b'BANKS',8)
                edges = [e for e in edges if e]
                if (lo+hi!=16380 or min(lo,hi)<=7000 or changes!=31 or
                        not 3<=len(edges)<=5 or edges!=sorted(set(edges)) or
                        not all(0<e<WORDS for e in edges)):
                    raise ValueError('Invalid SRAM transitions')
            if dual:
                stats = ring_report(fields(dev,b'DUAL',7))
            if track:
                info = track_report(dev,count,offset)
            else:
                _,info = read_channel(dev,'compact',dual=dual)
            if dual:
                if stats['active_us']!=info['elapsed_us']:
                    raise ValueError('Capture duration mismatch')
                info.update(stats,edges=[stats['edge']-offset] if offset<stats['edge']<offset+WORDS else [])
            if banks:
                info.update(lower=lo,upper=hi,switches=changes,edges=edges)
            raw,wire = read_burst(dev,WORDS,'CAP')
            info.update(crc32=wire['crc32'],crop=offset,samples=WORDS,wire_bits=32)
            rows.append((info,raw))
        else:
            idx,stamp,elapsed,offset = fields(dev,b'TXSHOT',4)
            if not 75<=elapsed<=90:
                raise ValueError('Invalid DAC duration')
            rows.append((elapsed,offset))
        if (idx,stamp)!=(i,expected):
            raise ValueError('Wrong shot or frame')
    fields(dev,b'END',0)
    return rows


def run(ports,output,count,batches,play_series,banks=False,dual=False,track=False):
    if not (1<=count<=4 and 1<=batches<=4 and len(set(ports))==3):
        raise ValueError('Use three ports, 1–4 shots and 1–4 batches')
    if sum((banks,dual,track))>1:
        raise ValueError('Choose one receiver mode')
    output.mkdir(parents=True,exist_ok=False)
    ref = pilot_reference()
    rate,words = encode(ref,peak=24)
    timings = []
    with ExitStack() as stack, ThreadPoolExecutor(3) as pool:
        tx,rx,ids = connect(stack,ports)
        for dev in rx:
            if hasattr(dev,'set_buffer_size'):
                dev.set_buffer_size(rx_size=131072)
        if banks:
            from bank_probe import probe
            if not all(probe(dev)['valid'] for dev in rx):
                raise RuntimeError('SRAM test failed, transmitter remains disarmed')
        if dual or track:
            for d in rx:
                d.write(b'RING?\n')
                ring_report(fields(d,b'DUAL',7))
        arm = 'TRACKRX' if track else 'DUALRX' if dual else 'BANKRX' if banks else 'SERIESRX'
        started = time.monotonic()
        for batch in range(batches):
            begin = time.monotonic()
            check = upload(tx,rate,words)
            uploaded = time.monotonic()
            try:
                if check!='7aa71391':
                    raise RuntimeError('Unexpected waveform')
                for _ in range(3):
                    times = [frame(d) for d in (tx,*rx,tx)]
                    if sum((b-a)%2048 for a,b in zip(times,times[1:]))>50:
                        raise RuntimeError('Frame clocks disagree')
                    time.sleep(.025)
                host = time.monotonic()
                target = (frame(tx)+500)%2048
                for d in rx:
                    if request(d,f'{arm} {scheduled(target,0,True)} {count}')!='ARMED':
                        raise RuntimeError('Receiver did not arm')
                if not 100<=(target-frame(tx))%2048<=500:
                    raise RuntimeError('Missed arming deadline')
            except Exception:
                abort(tx)
                raise
            for dev in (tx,*rx):
                dev.timeout=3+count*1.05
            if play_series:
                (output/f'attempt-{batch}').touch(exist_ok=False)
                tx.write(f'SERIESTX FIXTURE {target} {count} {check}\n'.encode())
                ack = pool.submit(collect,tx,count,target,False)
            else:
                abort(tx)
            jobs = [pool.submit(collect,d,count,target,True,banks,dual,track) for d in rx]
            status = ack.result() if play_series else None
            captures = [job.result() for job in jobs]
            ended = time.monotonic()
            for i in range(count):
                path = output/f'80-{batch*count+i:02d}'
                path.mkdir()
                meta = dict(track=track,dual=dual,banks=banks,rate_msps=16,gain=44,peak=24,crc=check,ids=ids,rx_frame=6,
                            target=scheduled(target,i),host_time=host+i*PERIOD/1000,
                            batch=batch,index=i,tx='disarmed')
                if status:
                    us,offset = status[i]
                    meta['tx']=f'DAC_DONE 80 6400 {us} offset_us={offset}'
                for j,series in enumerate(captures):
                    meta[f'rx{j}'],raw = series[i]
                    raw.tofile(path/f'rx{j}.raw')
                (path/'reference.json').write_text(json.dumps(ref))
                (path/'report.json').write_text(json.dumps(meta,indent=2))
            timings.append(dict(batch=batch,shots=count,upload_s=uploaded-begin,
                                batch_s=ended-begin,elapsed_s=ended-started))
            (output/'timing.json').write_text(json.dumps(timings,indent=2))
            print(timings[-1],status,flush=True)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--ports',nargs=3,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--count',type=int,default=4)
    p.add_argument('--batches',type=int,default=1)
    p.add_argument('--play-series',action='store_true')
    p.add_argument('--banks',action='store_true',help='Switch reserved halves every 32 us')
    p.add_argument('--dual',action='store_true',help='Minimal RX with two physical SRAM blocks')
    p.add_argument('--track',action='store_true',help='Continuous pilot tracking within each batch')
    run(**vars(p.parse_args()))
