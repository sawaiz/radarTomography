"""Additional off-grid targets with unseen speckle seeds. No tuning to truth."""
from blind3d import *
import csv
def job(name):
    xy=layout(name)
    test=np.random.default_rng(7042).uniform(.9,20.7,24)
    iq=np.stack([simulate(xy,d,100+i) for i,d in enumerate(test)])
    s,seeds=search(xy,iq)
    return [[name,d,e,abs(e-d),10*np.log10(p.max()/p[abs(coarse-e)>1].max())] for d,e,p in zip(test,seeds,s[:,:,1])]
if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=3) as pool,(out/'holdout.csv').open('w') as h:
        w=csv.writer(h);w.writerow(['layout','truth_m','coarse_m','abs_error_m','margin_dB'])
        for rows in pool.map(job,names):
            w.writerows(rows);h.flush()
            print(rows[0][0],np.round([r[3] for r in rows],2),flush=True)
