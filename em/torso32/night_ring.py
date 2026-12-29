"""Checkpointed fixed-duration 32-site tangential sweep of the 32 x 8 torso."""
import csv
import json
import os
from pathlib import Path
import shutil
import time
import numpy as np
from analyze_overnight import read_case, match_windows
from suite import order
from sweep import solve, base

STEPS = 1700
STATES = ('torso', 'insert', 'empty')
OUT = base / 'fixed_1700_H32'


def progress(**status):
    status['updated'] = time.ctime()
    tmp = OUT/'progress.tmp'
    tmp.write_text(json.dumps(status, indent=2))
    tmp.replace(OUT/'progress.json')
    print(status, flush=True)


def run():
    if os.name == 'nt':
        os.environ['PATH'] = r'C:\opt\openEMS' + os.pathsep + os.environ['PATH']
    sites = order()[:32]
    assert np.all(np.bincount(np.array(sites)//32)==4)
    OUT.mkdir(exist_ok=True)
    root = OUT/'runs'
    rows, spectra = [], []
    for j,tx in enumerate(sites):
        cases = []
        for i,state in enumerate(STATES):
            if shutil.disk_usage(base).free < 3*1024**3:
                raise RuntimeError('Insufficient disk headroom')
            progress(done=3*j+i,total=96,tx=tx,state=state)
            solve(root,'low',tx,'H',state=='empty',STEPS,insert=state=='insert',wifi=True,fixed=True)
            case = read_case(root/f'low_{tx}H_{state}')
            assert int(case['tx']) == tx and str(case['pol']) == 'H'
            assert np.array_equal(case['rx'],np.delete(np.arange(256),tx))
            cases.append(case)
        n,_ = match_windows(cases)
        assert n == STEPS//4
        if not j:
            nodes, freq, t = (cases[0][k] for k in ('nodes_mm','f_GHz','time_s'))
        for d in cases:
            assert np.array_equal(d['nodes_mm'],nodes) and np.array_equal(d['f_GHz'],freq)
            assert np.array_equal(d['time_s'],t)
        a,b,e = [d['iq'] for d in cases]
        spectra.append([e,a-e,b-a])
        for count in (140,300,425):
            basis = np.exp(-2j*np.pi*1e9*np.outer(freq,t[:count]))
            a,b,e = [np.einsum('ft,rtp->frp',basis,d['field'][:,:count]) for d in cases]
            ratio = np.linalg.norm(b-a,axis=(1,2))/np.linalg.norm(a-e,axis=(1,2))
            assert np.isfinite(ratio).all()
            rows.extend((tx,count,t[count-1]*1e9,f,20*np.log10(max(r,1e-30))) for f,r in zip(freq,ratio))
        with (OUT/'windows.tmp').open('w',newline='') as f:
            w=csv.writer(f)
            w.writerow(['tx','samples','end_ns','GHz','insert_vs_scatter_dB'])
            w.writerows(rows)
        (OUT/'windows.tmp').replace(OUT/'windows.csv')
    np.savez_compressed(OUT/'matrix_H.npz',data=np.swapaxes(spectra,0,1),nodes=nodes,
                        tx=sites,tx_pol='H',rx_pol=['H','V'],freq=freq,time_s=t)
    progress(done=96,total=96,state='complete')


if __name__ == '__main__':
    run()
