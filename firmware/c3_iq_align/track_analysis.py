"""Audit continuous C3 tracking against full-rate captures and score both estimators."""
import argparse
import json
from pathlib import Path
import numpy as np
from batch_analysis import combine
from pilot_analysis import analyze, firmware_check, wrap, position_budget
from plot_usb_iq import signal


def device_fit(mdeg):
    """Fit 4 us blocks 0..7, predict matching blocks 10..17, in degrees."""
    p = np.array(mdeg,dtype=float)/1000
    if len(p)!=18 or np.max(abs(np.diff(p)))>180:
        raise ValueError('Broken phase track')
    slope = np.dot(np.arange(8)-3.5,p[:8])/42
    return dict(initial=float(np.mean(p[:8])-3.5*slope),slope=float(slope),
                residual=float(wrap(np.mean(p[10:]-p[:8])-10*slope)))


def audit(root,active):
    windows = []
    code = []
    for path in sorted(root.glob('*/report.json')):
        meta = json.loads(path.read_text())
        if not meta.get('track') or (meta['tx']!='disarmed')!=active:
            raise ValueError('Unexpected mode')
        fits = []
        for key in ('rx0','rx1'):
            info = meta[key]
            x = signal(path.parent,key,samples=2048)
            check = firmware_check(x,dict(info,first=info['first']-info['crop']//64))
            if meta['index']==0:
                windows.append({k:info[k] for k in ('sections','active_us','max_carry',
                                                    'compute_us','other_locks','other_peak')})
            fit = device_fit(info['track_mdeg']) if info['locked'] else None
            code.append(dict(batch=meta['batch'],index=meta['index'],rx=key,first=info['first'],
                             power=info['power'],phase_mdeg=info['track_mdeg'],check_deg=check,fit=fit))
            fits.append(fit)
    return dict(windows=windows,records=code,locks=sum(c['fit'] is not None for c in code))


def report(control,paths):
    silent = audit(control,False)
    runs = []
    errors,bridges = [],[]
    for root in paths:
        run = analyze(root)
        audit_data = audit(root,True)
        rows = audit_data['records']
        last = None
        e = []
        for row,a,b in zip(run['records'],rows[::2],rows[1::2],strict=True):
            if not row['accepted']:
                last = None
                continue
            e.append(float(wrap(a['fit']['residual']-b['fit']['residual'])))
            if last and a['batch']==last[0]['batch']:
                # Each board counts 16.8M samples plus the shift of its own pilot.
                delta = []
                for cur,old in zip((a,b),last):
                    blocks = 262500+cur['first']-old['first']
                    delta.append(cur['fit']['initial']-old['fit']['initial']-blocks*old['fit']['slope'])
                bridges.append(float(wrap(delta[0]-delta[1])))
            last = a,b
        bias = np.median(e[:8])
        errors.extend(wrap(np.array(e[8:])-bias))
        run.update(tracker=audit_data,device_bias_deg=float(bias))
        runs.append(run)
    errs = np.array(errors)
    windows = [w for run in runs for w in run['tracker']['windows']]
    device = dict(locked=sum(r['tracker']['locks'] for r in runs),
                  other_locks=sum(w['other_locks'] for w in windows),
                  sections=sum(w['sections'] for w in windows),
                  max_compute_us=max(w['compute_us'] for w in windows),
                  max_carry=max(w['max_carry'] for w in windows),
                  median_deg=float(np.median(abs(errs))),rms_deg=float(np.sqrt(np.mean(errs**2))),
                  predicted_deg=float(np.median(np.abs(bridges))),bridges=len(bridges),
                  position=position_budget(errs))
    return dict(control=silent,device=device,summary=combine(runs),runs=runs)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('control',type=Path)
    p.add_argument('runs',type=Path,nargs='+')
    args = p.parse_args()
    print(json.dumps(report(args.control,args.runs),indent=2,allow_nan=False))
