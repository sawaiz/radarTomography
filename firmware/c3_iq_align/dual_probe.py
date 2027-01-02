"""Simultaneous bounded RX-only checks on two minimal C3 receivers over USB."""
import argparse
from contextlib import ExitStack
from concurrent.futures import ThreadPoolExecutor
import json
import serial
from usb_batch import fields, ring_report
from three_c3 import request


def stream_report(values):
    us, wraps, index, swaps, max_poll, late, live = values
    words = wraps*16384+index
    if not (1200000<=us<=1200100 and 0<=index<16384 and swaps==wraps+1
            and abs(words-16*us)<2000 and 0<max_poll<16384 and 0<=late<=swaps
            and 0<=live<=64*swaps):
        raise ValueError(f'Unexpected circular capture counters {values}')
    return dict(duration_us=us,wraps=wraps,index=index,switches=swaps,
                max_poll_samples=max_poll,late=late,nonzero=live,observed_msps=words/us)


def trial(dev):
    checks = []
    for i,cmd in enumerate(('TESTA','TESTB')):
        dev.write((cmd+'\n').encode())
        bank,written,unexpected,matches,us,index = fields(dev,b'PROBE',6)
        if (bank,written,unexpected,matches,index)!=(i,16380,0,16,16380) or not 1000<=us<=1100:
            raise ValueError('Bank isolation failed')
        checks.append(dict(bank=i,live_matches=matches,elapsed_us=us,written=written))
    dev.write(b'STREAM?\n')
    stream = stream_report(fields(dev,b'STREAM',7))
    dev.write(b'RING?\n')
    return dict(probes=checks,stream=stream,after=ring_report(fields(dev,b'DUAL',7)))


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--ports',nargs=2,required=True)
    args = p.parse_args()
    with ExitStack() as stack, ThreadPoolExecutor(2) as pool:
        devices = []
        ids = set()
        for port in args.ports:
            d = serial.Serial(None,2000000,timeout=3,write_timeout=1)
            d.dtr = d.rts = False
            d.port = port
            d.open()
            stack.enter_context(d)
            d.reset_input_buffer()
            identity = request(d,'BENCH?').split()
            if len(identity)!=5 or identity[:4]!=['BENCH','1','C3','RX'] or identity[-1] in ids:
                raise ValueError('Expected two different receivers')
            ids.add(identity[-1])
            devices.append(d)
        print(json.dumps([list(pool.map(trial,devices)) for _ in range(3)],indent=2))
