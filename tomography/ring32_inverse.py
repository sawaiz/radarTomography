"""Wave data acquisition and distorted-Born iterative inversion with held-out channels."""
from ring32 import *
from scipy.ndimage import map_coordinates,gaussian_filter,distance_transform_edt
from scipy.stats import rankdata
def auc(p,m):
    n=m.sum()
    if not 0<n<m.size:return np.nan
    return (rankdata(p)[m.ravel()].sum()-n*(n+1)/2)/n/(m.size-n)
def acquire(s,row,f,repeat=0):
    k=2*np.pi*f/299.792458
    d=cdist(sites(row),sites(row))+np.eye(64)
    g=.25j*hankel1(0,k*d)
    rng=np.random.default_rng(146+row+int(f*1000)+10000*repeat)
    ph=np.exp(1j*np.deg2rad(10*(rng.normal(size=(64,1))+rng.normal(size=(1,64)))))
    drift=(1+.003*rng.normal(size=d.shape))*np.exp(1j*np.deg2rad(.3)*rng.normal(size=d.shape))-1
    ref=299.792458/f/(4*np.pi*d)
    noise=10**((-174+10*np.log10(3*2048/.001)+8-15)/20)/ref
    iq=ph*s+g*(1+drift+(rng.normal(size=d.shape)+1j*rng.normal(size=d.shape))*noise)
    return iq,g
def tx_interp(row,x,y,skip=0):
    img=np.load(work/f'transmission{skip}.npy')
    return map_coordinates(img,[np.full(x.shape,45+levels[row]/20),17+y/20,28+x/20],order=1,mode='constant')
def masks(row):
    gap=np.minimum(abs(np.arange(64)[:,None]-np.arange(64)),64-abs(np.arange(64)[:,None]-np.arange(64)))
    return gap>=22,(gap>=2)&(gap<=16),gap>=2
def inverse(row,kind,truth=None,tag='',steps=4):
    f=2.437;dx=2.5
    s=np.load(work/f'wave_{row}_{f}_{dx}.npy') if truth is None else truth
    iq,g=acquire(s,row,f)
    # For transmission compare loaded complex field including direct wave. For reflection use blank-subtracted IQ.
    usable=masks(row)[kind]
    data=iq-g
    rng=np.random.default_rng(21+row);hold=rng.random((64,64))
    test=usable&((hold+hold.T)<.56);train=usable&~test
    state={}
    def medium(x,y,_):
        if not state:
            v=tx_interp(row,x,y)
            mask=v>.012
            dep=dx*distance_transform_edt(mask)
            eps=np.ones(x.shape,complex)
            e=table()[f]
            eps[mask]=30+6j;eps[mask&(dep<=15)]=e[47];eps[mask&(dep<4)]=e[88]
            state.update(eps=eps,mask=mask,x=x,y=y,dep=dep,first=eps.copy())
        return state['eps']
    medium.blind=True
    hist=[];scores=[]
    for t in range(steps):
        pred,p,u,_=fields(row,f,dx,medium,True)
        err=data-pred
        rel=lambda m:np.linalg.norm(err[m])/np.linalg.norm(data[m])
        scores.append([rel(train),rel(test)])
        hist.append(state['eps'].copy())
        if t==steps-1:break
        # Adjoint normal-equation direction with local field-energy compensation.
        # No tissue labels or organ geometry enter the updates.
        U=u.astype('F')
        factor=(dx*2*np.pi*f/299.792458)**2*(1+.22j)
        residual=(err*train).astype('F')
        grad=(np.conj(factor)*((U.conj()@residual)*U.conj()).sum(1)).real
        illum=(abs(U)**2).sum(1)
        grad/=np.maximum(illum,np.percentile(illum,75)*.04)**1.5
        step=np.zeros(state['mask'].shape)
        step[state['mask']]=grad
        step=gaussian_filter(step,2)
        udir=step[state['mask']]
        du=factor*U.T@(udir[:,None]*U)
        scale=(np.vdot(du[train],err[train]).real/(np.linalg.norm(du[train])**2+1e-25))
        update=np.clip(.65*scale*udir,-7,7)
        e=state['eps'][state['mask']]+(1+.22j)*update
        state['eps'][state['mask']]=e.real.clip(3,70)+1j*e.imag.clip(.1,25)
    best=np.argmin(np.array(scores)[:,1])
    np.savez_compressed(work/f'inv_{row}_{kind}{tag}.npz',x=state["x"][:,0],y=state["y"][0],first=state['first'].real,estimate=hist[best].real,last=hist[-1].real,scores=scores,best=best)
    print('inverse',row,kind,tag,best,np.round(scores,3).tolist(),flush=True)
def go(args):inverse(*args)
if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(max_workers=2) as pool:list(pool.map(go,[(r,k) for r in [22,18,29,9] for k in [2,0,1]]))
