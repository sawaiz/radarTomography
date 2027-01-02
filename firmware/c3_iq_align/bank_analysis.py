"""Measure reference phase through reserved SRAM handoffs. Never unwrap through blind time."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.signal import resample_poly
from batch_analysis import combine, control_check
from pilot_analysis import analyze, FS, wrap
from plot_usb_iq import signal
from usb_chirp import reference


def measure(y, chirp, edges, cfo):
    """Estimate 6 MHz pilot independently in 4 us blocks around each boundary."""
    t = np.arange(len(y))/FS
    z = y*np.exp(-2j*np.pi*cfo*t)
    basis = np.column_stack((chirp,np.exp(2j*np.pi*6e6*t),np.ones(len(t))))
    def pilot(k):
        return np.linalg.lstsq(basis[k:k+64],z[k:k+64],rcond=None)[0][1]
    jumps = [float(np.angle(pilot(k)*pilot(k-64).conjugate(),deg=True))
             for k in edges if 64<=k<=len(y)-64]
    phase = np.unwrap(np.angle([pilot(k) for k in range(0,len(y),64)]))
    return jumps,np.rad2deg(phase-phase[0])


def process(root, banks, dual=False):
    run = analyze(root)
    i,q = np.array(reference(rate=80,pair=True)['iq']).T
    chirp = resample_poly(i+1j*q,1,5)
    jumps = []
    matched = []
    total = 0
    diagnostics = []
    for row in run['records']:
        path = root/row['name']
        meta = json.loads((path/'report.json').read_text())
        if meta['banks']!=banks or meta.get('dual',False)!=dual:
            raise ValueError('Mode mismatch')
        tracks = []
        for key,role in [('rx0','sense'),('rx1','reference')]:
            info = meta[key]
            if dual:
                from usb_batch import ring_report
                stats = ring_report([info[k] for k in ('active_us','wraps','index','switches',
                                                       'live_nonzero','edge','holes')])
                diagnostics.append(stats)
                total += stats['switches']
            if banks:
                if info['lower']+info['upper']!=16380 or info['switches']!=31:
                    raise ValueError('Invalid ownership transition')
                total += info['switches']
            if not row['accepted']:
                continue
            k = round(row[role]['lag_us']*16)-info['crop']
            x = signal(path,key,samples=2048)[k:k+1280]
            if len(x)!=1280:
                raise ValueError('Partial burst')
            # In single-half mode use nominal 32 us positions for a comparison.
            edges = info['edges'] if banks or dual else [j-info['crop'] for j in range(512,16380,512)]
            crossings = [j-k for j in edges if 64<=j-k<=1216]
            a,phase = measure(x,chirp,crossings,row[role]['cfo_hz'])
            row[role].update(edges=crossings,jumps_deg=a)
            jumps.extend(a)
            tracks.append(phase)
        if tracks:
            delta = tracks[0]-tracks[1]
            row['relative_track_deg'] = delta.tolist()
            matched.extend(abs(wrap(np.diff(delta))))
    summary = combine([run])
    summary.update(switches=total,scored_edges=len(jumps),
                   median_jump_deg=float(np.median(abs(np.array(jumps)))),
                   p95_jump_deg=float(np.percentile(abs(np.array(jumps)),95)),
                   max_jump_deg=float(max(map(abs,jumps))),
                   median_4us_pair_change_deg=float(np.median(matched)))
    if dual:
        summary.update(active_us=[min(d['active_us'] for d in diagnostics),
                                  max(d['active_us'] for d in diagnostics)],
                       wraps=sum(d['wraps'] for d in diagnostics),
                       live_nonzero=sum(d['live_nonzero'] for d in diagnostics),
                       holes=sum(d['holes'] for d in diagnostics))
        run['rings'] = diagnostics
    return dict(metrics=summary,data=run)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('control',type=Path)
    p.add_argument('single',type=Path)
    p.add_argument('alternating',type=Path)
    p.add_argument('--dual',action='store_true',help='Two independent dual-bank runs')
    args = p.parse_args()
    result = dict(control=control_check(args.control))
    if args.dual:
        runs = [process(path,False,True) for path in (args.single,args.alternating)]
        result.update(runs=runs,summary=combine([run['data'] for run in runs]))
    else:
        result.update(single=process(args.single,False),alternating=process(args.alternating,True))
    print(json.dumps(result,indent=2,allow_nan=False))
