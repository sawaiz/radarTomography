"""Next-stage openEMS jobs for engineering review. Dry run by default."""
import argparse
import subprocess
import sys
import json
from pathlib import Path
import numpy as np
from ring import outgoing

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['grid','tune','matrix'])
    parser.add_argument('--diameter',type=float,default=32)
    parser.add_argument('--feed',type=float,default=5.4)
    parser.add_argument('--execute',action='store_true')
    parser.add_argument('--folder',type=Path,required=True)
    opt=parser.parse_args()
    base=dict(thickness=1.2906,div=6,layers=4,diameter=opt.diameter,feed=opt.feed,tx=1)
    if opt.stage=='grid':
        jobs=[{**base,**test} for test in [{},{'div':8},{'div':10},{'layers':6},
                                            {'box':145},{'air':4},{'end':1e-7}]]
    elif opt.stage=='tune':
        jobs=[dict(base,div=9,diameter=d,feed=r) for d in [32,32.5,33,33.5,34] for r in [4.5,5.4,6.3]]
    else:
        jobs=[dict(base,tx=i) for i in range(1,9)]
    scene='board' if opt.stage=='matrix' else 'tile'
    if opt.execute:opt.folder.mkdir(exist_ok=False,parents=True)
    paths=[]
    for i,job in enumerate(jobs,1):
        p=opt.folder/f'{scene}{i}'
        args=[sys.executable,'dual.py',scene,str(p)]
        for k,v in job.items():args.extend(['--'+k,str(v)])
        print(subprocess.list2cmdline(args),flush=True)
        if opt.execute:
            with p.with_suffix('.log').open('w') as log:
                subprocess.run(args,check=True,stdout=log,stderr=subprocess.STDOUT)
            paths.append(p/'column.npz')
    if opt.execute and scene=='board':
        cols=[np.load(p) for p in paths]
        for c in cols:
            for name in ['x_mm','y_mm','z_mm','f_Hz']:
                np.testing.assert_array_equal(c[name],cols[0][name])
        s=np.stack([c['S_rx'] for c in cols],axis=-1)
        np.savez_compressed(opt.folder/'network.npz',S=s,f_Hz=cols[0]['f_Hz'])
        print('Max reciprocity error',abs(s-s.swapaxes(1,2)).max())
        print('Largest singular value',np.linalg.svd(s,compute_uv=False).max())
        # Sensitivity only. Substitute measured complex terminations when available.
        a=np.eye(8)[0]
        for reflect in [0,.5,-.5,.9,-.9]:
            b=outgoing(s,a,reflect*(1-a))
            print('Unused-port reflection',reflect,'driven reflection at 2442 MHz',b[342,0])

if __name__=='__main__':main()
