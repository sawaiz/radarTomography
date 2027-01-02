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


def collect(dev, count, target, receiver):
    rows = []
    for i in range(count):
        expected = scheduled(target,i,receiver)
        if receiver:
            idx,stamp,offset = fields(dev,b'SHOT',3)
            if not 0<=offset<=16380-WORDS:
                raise ValueError('Invalid crop')
            _,info = read_channel(dev,'compact')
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


def run(ports,output,count,batches,play_series):
    if not (1<=count<=4 and 1<=batches<=4 and len(set(ports))==3):
        raise ValueError('Use three ports, 1–4 shots and 1–4 batches')
    output.mkdir(parents=True,exist_ok=False)
    ref = pilot_reference()
    rate,words = encode(ref,peak=24)
    timings = []
    with ExitStack() as stack, ThreadPoolExecutor(3) as pool:
        tx,rx,ids = connect(stack,ports)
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
                    if request(d,f'SERIESRX {scheduled(target,0,True)} {count}')!='ARMED':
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
            jobs = [pool.submit(collect,d,count,target,True) for d in rx]
            status = ack.result() if play_series else None
            captures = [job.result() for job in jobs]
            ended = time.monotonic()
            for i in range(count):
                path = output/f'80-{batch*count+i:02d}'
                path.mkdir()
                meta = dict(rate_msps=16,gain=44,peak=24,crc=check,ids=ids,rx_frame=6,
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
    run(**vars(p.parse_args()))
