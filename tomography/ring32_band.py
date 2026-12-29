"""Circular chest sensitivity and independent differential reconstruction."""
from ring32_inverse import *
from concurrent.futures import ProcessPoolExecutor
fs=[.433,.65,.915,1.2,1.8,2.437,5.18]
row=22
def job(f):
    dx=1.5 if f>4 else 2.5
    def inclusion(x,y,a):
        # 30 mm local region of lung replaced with muscle-equivalent material
        b=a.copy()
        b[((x-79)**2+(y-12)**2<=15**2)&(a==66)]=74
        return b
    ref,p,u,labels=fields(row,f,dx,return_field=True)
    delta=fields(row,f,dx,inclusion)-ref
    motion=fields(row,f,dx,shift=1)-ref
    # Independent repeat, then an optimistic synchronized differential readout.
    iq,g=acquire(ref,row,f)
    rep,_=acquire(ref,row,f,1)
    # Model 0.1 deg residual reference phase, 0.1% complex scale drift, same dwell and thermal noise.
    rng=np.random.default_rng(335)
    dist=cdist(sites(row),sites(row))+np.eye(64)
    thermal=10**((-174+10*np.log10(2048*3/.001)+8-15)/20)*4*np.pi*dist*f/299.792458
    def residual():
        gain=(1+.001*rng.normal(size=(64,1)))*np.exp(1j*np.deg2rad(.1)*rng.normal(size=(64,1)))
        return (g+ref)*(gain*gain.T-1)+thermal*g*(rng.normal(size=g.shape)+1j*rng.normal(size=g.shape))
    r=residual()-residual()
    # Project out the two rigid translations in an ideal known background.
    my=fields(row,f,dx,shift_y=1)-ref
    m=masks(row)[2]
    basis=np.stack([motion[m],my[m]],1)
    # Projection fitted to real-valued translation coefficients
    def remove(a):
        v=np.linalg.lstsq(np.r_[basis.real,basis.imag],np.r_[a[m].real,a[m].imag],rcond=None)[0]
        return a-v[0]*motion-v[1]*my
    candidate=(abs(p[:,0])<157)&(abs(p[:,1])<108)
    truth=((p[:,0]-79)**2+(p[:,1]-12)**2<=225)&(labels==66)
    k=2*np.pi*f/299.792458
    U=u.astype('F')
    norm=(abs(U)**2).sum(1)
    def migrate(y):
        # Precomputed background fields. The inversion is given no inclusion location.
        z=((U.conj()@(y*m).astype('F'))*U.conj()).sum(1)
        return abs(z)/np.maximum(norm,1e-15)
    maps={};rows=[]
    for name,a in [('ideal',delta),('repeat',iq-rep),('raw',delta+iq-rep),('tracked',delta+r),('motion',delta+r+motion),('projected',remove(delta+r+motion)),('null',remove(r+motion))]:
        v=migrate(a)
        maps[name]=v
        loc=p[np.argmax(v*candidate)]
        rows.append([f,name,auc(v[candidate],truth[candidate]),np.linalg.norm(loc-[79,12]),20*np.log10(v[truth].max()/v[candidate].max()),v[candidate].max()])
    np.savez_compressed(work/f'band_{f}.npz',p=p,truth=truth,**maps)
    normdb=lambda y:20*np.log10(np.linalg.norm(delta[m])/np.linalg.norm(y[m]))
    result=[f,dx,truth.sum()*dx**2,normdb(ref),normdb(iq-rep),normdb(motion),normdb(r)]
    print(np.round(result,3),flush=True)
    return result,rows
if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=2) as pool,(out/'band.csv').open('w') as a,(out/'diff.csv').open('w') as b:
        w=csv.writer(a);v=csv.writer(b)
        w.writerow(['GHz','mesh_mm','area_mm2','change_vs_scatter_dB','change_vs_repeat_dB','change_vs_1mm_dB','change_vs_tracked_dB'])
        v.writerow(['GHz','condition','differential_AUC','peak_miss_mm','true_peak_relative_dB','peak_value'])
        for r,rows in pool.map(job,fs):w.writerow(r);v.writerows(rows);a.flush();b.flush()
