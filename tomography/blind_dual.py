"""Additional blind-range test. Use a 2.4 GHz sweep as an independent range cue."""
import blind3d as b
import numpy as np
import csv
from concurrent.futures import ProcessPoolExecutor
def run(name):
    xy=b.layout(name)
    test=np.random.default_rng(7042).uniform(.9,20.7,24)
    jobs=[(z,i+100) for i,z in enumerate(test)]+[(10.,j) for j in range(5)]
    pts=b.grid(b.coarse,np.arange(-10,11)*.102,np.arange(-7,8)*.102)
    def calc(f):
        b.bands=f;b.k=2*np.pi*f/.299792458
        iq=np.stack([b.simulate(xy,d,t,20 if len(f)==3 else 0) for d,t in jobs])
        # Reweight independent thermal variance for 12 equal time slots.
        for i,(z,t) in enumerate(jobs):
            rng=np.random.default_rng(96031+t+1000*len(f))
            noise=10**((-174+50+8-15)/20)*np.sqrt(12-len(f))
            iq[i]+=noise*(rng.normal(size=iq[i].shape)+1j*rng.normal(size=iq[i].shape))*(1-np.eye(100))
        p=b.backproject(pts,xy,iq).reshape(len(iq),len(b.coarse),-1,3)
        v=p[:,:,:,1 if len(f)==9 else 2]
        profile=np.partition(v,-12,axis=2)[:,:,-12:].mean(2)
        return profile/profile.max(1)[:,None]
    h=calc(b.freq[11:20]);l=calc(b.freq[[0,5,10]])
    rows=[]
    for i,(z,t) in enumerate(jobs):
        est=b.coarse[np.argmax(h[i]*np.sqrt(l[i]))]
        rows.append([name,t,z,b.coarse[np.argmax(h[i])],est,abs(est-z)])
    return rows
if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=4) as p,(b.out/'dual.csv').open('w') as handle:
        w=csv.writer(handle);w.writerow(['layout','trial','truth_m','high_only_m','dual_estimate_m','dual_error_m'])
        for rows in p.map(run,b.names):
            w.writerows(rows);handle.flush();print(rows[0][0],np.round([r[-1] for r in rows],2),flush=True)
