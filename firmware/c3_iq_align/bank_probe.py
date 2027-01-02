"""Receive-only SRAM steering test. No upload or transmit command."""
import argparse
import json
from contextlib import ExitStack
from usb_chirp import connect
from three_c3 import request


def probe(dev):
    words = request(dev,'BANKTEST').split()
    if len(words)!=8 or words[0]!='TEST':
        raise ValueError(f'Bad probe {words}')
    ok,lo,hi,holes,overlap,switches,us = map(int,words[1:])
    return dict(valid=bool(ok and lo+hi==16380 and min(lo,hi)>7000 and not holes and
                           not overlap and switches==31 and 1000<=us<=1100),
                lower=lo,upper=hi,missing=holes,duplicate=overlap,switches=switches,elapsed_us=us)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--ports',nargs=3,required=True)
    args = p.parse_args()
    with ExitStack() as stack:
        _,rx,_ = connect(stack,args.ports)
        results = []
        for i in range(3):
            for j,dev in enumerate(rx):
                row = probe(dev)
                msg = request(dev,'BANKREAD').split()
                if len(msg)!=5 or msg[:2]!=['READ','1']:
                    raise ValueError(f'Bad live read {msg}')
                row.update(receiver=j,trial=i,live_matches=int(msg[2]),
                           restored_matches=int(msg[3]),read_us=int(msg[4]))
                results.append(row)
        print(json.dumps(results,indent=2))
