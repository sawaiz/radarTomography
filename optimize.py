"""Chimera full-wave queue. One Python process per excitation. Restartable."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import sys,subprocess,time,json,shutil,csv,os
root=Path('study')
root.mkdir(exist_ok=True)
def score(p):
    with np.load(p/'column.npz') as r:
        f=r['f_Hz']/1e6
        s=abs(r['S_rx'][:,int(r['tx'])-1])
        y=20*np.log10(s)
        a=y[(f>=2400)&(f<=2480)]
        assert len(a)==81 and np.isfinite(a).all()
        return [float(v) for v in (f[s.argmin()],y.min(),a[0],a[40],a[-1],a.max(),10*np.log10((10**(.1*a)).mean()))]
def solve(case):
    name,params=case
    p=root/name
    if not (p/'column.npz').exists():
        if p.exists():p.rename(root/(name+'_partial_'+str(time.time_ns())))
        options=dict(thickness=1.2906,div=6,layers=4,diameter=32,feed=5.4,tx=1,threads=2)
        options.update(params)
        scene=options.pop('scene','tile')
        cmd=[sys.executable,'dual.py',scene,str(p)]
        for k,v in options.items():cmd.extend(['--'+k,str(v)])
        print(time.ctime(),name,cmd,flush=True)
        with (root/(name+'.log')).open('w') as log:
            subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True)
    metrics=score(p)
    print(time.ctime(),name,'done',metrics,flush=True)
    return metrics
def pool(jobs,n=4):
    with ThreadPoolExecutor(n) as executor:
        return list(executor.map(solve,jobs))
def initial():
    # Same six numerical perturbations as campaign.py. Reuse completed P0 reference.
    if not (root/'reference').exists():shutil.copytree('em/jlc',root/'reference')
    cases=[('reference',{}),('mesh8',dict(div=8)),('mesh10',dict(div=10)),('layers6',dict(layers=6)),('box145',dict(box=145)),('air4',dict(air=4)),('decay',dict(end=1e-7))]
    # Fixed 0.6 mm raster for all diameters, with a central half step at 4.5.
    cases.extend((f'd{d:g}_r{r:g}',dict(diameter=d,feed=r,div=9,raster=.6)) for d in (33,32.5,33.5,32,34) for r in (5.4,6.3,4.5))
    return cases
if __name__=='__main__':pool(initial())
