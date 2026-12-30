"""Test 80 MS/s lead options without changing the base 11-channel results."""
import argparse
import csv
from pathlib import Path
import numpy as np
from rotate_iq import N


def coverage():
    rng=np.random.default_rng(1230)
    for limit in (60,160):
        latency=rng.uniform(0,limit,(100000,1))+rng.normal(0,12,(100000,2))
        for lead in (32,16):
            t=latency+lead
            ok=((t>=0)&(t+48<=N/80)).all(axis=1)
            print(f'0–{limit} us, lead {lead} us: {ok.mean():.2%} both in window')


def replay(out):
    import night_c3 as n
    out.mkdir(exist_ok=False,parents=True)
    queue,kernel=n.device()
    previous=n.LEAD_US[80]
    try:
        n.LEAD_US[80]=16
        for tx in range(3):
            for scene in n.SCENES:
                path=out/f'2437_{tx}_80_{scene}.csv'
                n.experiment(queue,kernel,tx,2437,scene,80,path)
                with path.open() as f:
                    rows=list(csv.DictReader(f))
                print(path.name,sum(int(r['valid']) for r in rows),len(rows))
    finally:
        n.LEAD_US[80]=previous


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gpu-output',type=Path,help='Run the paired channel 6 replay in a new directory')
    args=parser.parse_args()
    coverage()
    if args.gpu_output:
        replay(args.gpu_output)
