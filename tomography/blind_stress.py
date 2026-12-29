"""Test cylinder transmission with bypass energy and unknown positions."""
from blind_score import *
def run(t):
    xy=cylinder();lin=lines(xy)
    i,j,M,_,_=lin
    off=offsets[t]
    true=inside(points,off).reshape(shape)
    rx,blank,_=acquire(xy,t,off,lin)
    rng=np.random.default_rng(1250+t)
    # A stationary alternate route appears in both empty and loaded measurements.
    extra=rng.uniform(.4,2.5,len(i))
    phase=rng.uniform(0,2*np.pi,len(i))
    alt=np.exp(1j*(phase[None]-k[:,None]*extra[None]))
    alt_full=np.zeros_like(blank)
    alt_full[:,i,j]=alt_full[:,j,i]=alt
    rows=[]
    for strength in [0,.10,.30,.60]:
        add=blank*alt_full*strength
        ratio=np.median(abs((rx+add)/(blank+add)),axis=0)
        ratio=(ratio+ratio.T)/2
        loss=np.clip(-np.log(ratio[i,j].clip(.001)),0,2.3)
        tx=invert(M,loss)
        # Fixed mid-level cutoff, no knowledge of target size
        guess=tx>.35*tx.max()
        iou=(guess&true).sum()/(guess|true).sum()
        rows.append([t,strength,auc(tx.max(0),true.any(0)),auc(tx.max(2),true.any(2)),auc(tx,true),iou])
    return rows
if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=2) as p,(out/'bypass.csv').open('w') as file:
        w=csv.writer(file);w.writerow(['trial','relative_field','front_auc','side_auc','volume_auc','fixed_IoU'])
        for r in p.map(run,range(5)):w.writerows(r)
