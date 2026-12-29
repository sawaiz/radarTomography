"""Compare TX128H over common physical time with one global empty-field fit per solver."""
import argparse
import json
from pathlib import Path
import numpy as np
from sweep import H

states = ('empty', 'torso', 'insert')
solvers = ('openEMS', 'ems', 'light')
ids = np.delete(np.arange(256), 128)


def read(path):
    elapsed = json.loads((path/'elapsed.json').read_text())
    if path.name == 'light':
        with np.load(path/'series.npz') as f:
            t, v = f['times'].ravel(), f['field']
        elapsed = elapsed['elapsed']
    else:
        x = np.stack([np.loadtxt(path/f'e{i}', comments='%') for i in ids])
        t, v = x[0,:,0], x[:,:,1:]
        if not np.all(x[:,:,0] == t):
            raise ValueError('Probe time mismatch')
    if v.shape != (255,len(t),3) or not np.isfinite(v).all() or not np.all(np.diff(t)>0):
        raise ValueError(path)
    return t, v, elapsed


def compare(root):
    runs = {(s,k):read(root/s/k) for k in solvers for s in states}
    lo = max(t[0] for t,_,_ in runs.values())
    hi = min(t[-1] for t,_,_ in runs.values())
    # Identical quadrature grid. Interpolate only between solvers, never extrapolate.
    t = runs['empty','openEMS'][0]
    t = t[(t>=lo)&(t<=hi)]
    if len(t)<100:
        raise ValueError('Insufficient overlap')
    result = dict(frequency_Hz=2437000000, samples=len(t), end_s=float(hi), solvers={})
    norm = np.linalg.norm
    for k in solvers:
        fields, timing = [], {}
        for s in states:
            ts, v, timing[s] = runs[s,k]
            j = np.clip(np.searchsorted(ts,t),1,len(ts)-1)
            w = ((t-ts[j-1])/(ts[j]-ts[j-1]))[None,:,None]
            a = v[:,j-1,:]*(1-w)+v[:,j,:]*w
            b = np.einsum('rtp,t->rp',a,np.exp(-2j*np.pi*result['frequency_Hz']*t))
            fields.append(np.column_stack(((b[:,:2]*H[ids,:2]).sum(1),b[:,2])))
        e,b,i = fields
        signals = dict(empty=e, torso=b, scatter=b-e, insert_delta=i-b)
        if k=='openEMS':
            ref = signals
        gain = np.vdot(e,ref['empty'])/np.vdot(e,e)
        result['solvers'][k] = dict(elapsed_s=timing,
            relative_error={key:float(norm(gain*v-ref[key])/norm(ref[key])) for key,v in signals.items()},
            change_dB=float(20*np.log10(norm(i-b)/norm(b-e))))
    return result


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path,nargs='?',default=Path('build/rust_ems'))
    print(json.dumps(compare(p.parse_args().root),indent=2,allow_nan=False))
