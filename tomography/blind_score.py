from blind_cylinder import *
from scipy.stats import rankdata
import csv
def auc(im,mask):
    n=mask.sum()
    return (rankdata(im)[mask.ravel()].sum()-n*(n+1)/2)/n/(im.size-n)
cmodes=['local','reflection','shadow','fusion','oracle']
def cyl_eval():
    with (out/'cylinder_trials.csv').open('w') as h:
        w=csv.writer(h)
        w.writerow(['trial','mode','front_auc','side_auc','volume_auc','top_N_iou','true_z_m','estimated_z_m','abs_error_cm'])
        rows=[]
        for t,off in enumerate(offsets):
            body=inside(points,off).reshape(shape)
            for mode,p in zip(cmodes,np.load(cache/f'cyl_{t}.npz')['power']):
                n=body.sum()
                top=np.argpartition(p.ravel(),-n)[-n:]
                match=body.ravel()[top].sum()
                mass=np.maximum(p-np.percentile(p,97),0).sum((1,2))
                z=mass@cz/mass.sum()
                row=[auc(p.max(0),body.any(0)),auc(p.max(2),body.any(2)),auc(p,body),match/(2*n-match),off[2],z,100*abs(z-off[2])]
                rows.append(row);w.writerow([t,mode,*row])
    print('cylinder',np.array(rows).reshape(5,-1,7).mean(0).round(4))
def score():
    mask=human.relief(xs[None,:],ys[:,None])>=0
    surface=.08-human.relief(xs[None,:],ys[:,None])
    with (out/'blind_trials.csv').open('w') as h:
        w=csv.writer(h);w.writerow(['layout','scene_m','trial','coarse_m','refined_m','abs_error_cm','front_auc','median_surface_error_cm','p90_surface_error_cm','in_10cm','front_auc_coherent','peak_ratio_dB'])
        for name in names:
            scores=np.load(cache/(name+'_search.npz'))['scores'][:,:,1]
            for j,z in enumerate(ranges):
                rows=[]
                for t in range(5):
                    data=np.load(cache/f'{name}_{z}_{t}.npz')
                    power=data['power'];seed=float(data['seed'])
                    # strongest local coherent plane, gated by the grouped envelope
                    p=power[:,:,:,2]
                    profile=np.partition(p.reshape(len(dz),-1),-30,axis=1)[:,-30:].mean(1)
                    estimate=seed+dz[profile.argmax()]
                    front=power[:,:,:,1].max(0)
                    err=abs(seed+dz[p.argmax(0)]-z-surface)[mask]*100
                    s=scores[j*5+t]
                    ratio=10*np.log10(s.max()/s[abs(coarse-seed)>1].max())
                    row=[seed,estimate,abs(estimate-z)*100,auc(front,mask),np.median(err),np.percentile(err,90),np.mean(err<=10),auc(p.max(0),mask),ratio]
                    rows.append(row);w.writerow([name,z,t,*row])
                a=np.array(rows)
                print(name,z,'errors',a[:,2].round(1),'auc',round(a[:,3].mean(),3),'median surface err',round(np.median(a[:,4]),1),'in10',round(a[:,6].mean(),3))
if __name__=='__main__':cyl_eval();score()
