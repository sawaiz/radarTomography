"""Equal-footprint arrays and point target sidelobe optimization."""
import numpy as np
from scipy.spatial.distance import pdist
from panel_human import array
from pathlib import Path
out=Path('results/tomography/wifi_panel')
out.mkdir(exist_ok=True,parents=True)
layouts=['regular','random','sparse','spiral']
base=array(10)
span=np.ptp(base[:,:2],axis=0)
def fit(x):
    return np.c_[span*((x-x.min(0))/np.ptp(x,axis=0)-.5),np.zeros(len(x))]
def main():
    rng=np.random.default_rng(613)
    rand=fit(base[:,:2]+rng.uniform(-.019,.019,(100,2)))
    j=np.arange(100);theta=np.pi*(3-np.sqrt(5))*j
    spiral=fit(np.c_[np.cos(theta),np.sin(theta)]*np.sqrt(j[:,None]+.5))
    # 224 randomly spaced mounting candidates. Select 100 sites by exchanging one at a time.
    points=[]
    while len(points)<224:
        x=rng.random(2)*span
        if all(np.linalg.norm(x-p)>.024 for p in points):points.append(x)
    pool=fit(np.array(points))
    # Plane wave point response. Normalize direction-cosine differences by wavelength.
    t=rng.uniform(0,2*np.pi,3200)
    r=np.r_[rng.uniform(1.12,6,1200),rng.uniform(6,19,2000)]
    u=np.c_[np.cos(t),np.sin(t)]*r[:,None]/span
    v=np.exp(2j*np.pi*pool[:,:2]@u.T).astype('F')
    idx=rng.choice(len(pool),100,replace=False)
    idx[:4]=np.r_[pool[:,:2].argmin(0),pool[:,:2].argmax(0)]
    idx=np.r_[np.unique(idx),np.setdiff1d(np.arange(len(pool)),idx)[:100-len(np.unique(idx))]]
    pins=set(np.r_[pool[:,:2].argmin(0),pool[:,:2].argmax(0)])
    def obj(q):
        # power response of sequential off-diagonal MIMO array
        p=np.abs((v[q].sum(0)**2-(v[q]**2).sum(0))/9900)**2
        return np.mean(p**2)**.5+.1*p.max()
    initial=obj(idx);best=initial
    a=v[idx].sum(0);b=(v[idx]**2).sum(0)
    for trial in range(10000):
        i=rng.integers(100);k=rng.integers(len(pool))
        if k in idx or idx[i] in pins:continue
        aa=a-v[idx[i]]+v[k];bb=b-v[idx[i]]**2+v[k]**2
        p=np.abs((aa**2-bb)/9900)**2
        loss=np.mean(p**2)**.5+.1*p.max()
        if loss<best:
            best=loss;idx[i]=k;a=aa;b=bb
    print('objective',initial,obj(idx))
    for name,xy in zip(layouts,[base,rand,fit(pool[idx,:2]),spiral]):
        assert np.allclose(np.ptp(xy[:,:2],axis=0),span)
        print(name,pdist(xy).min(),xy.mean(0))
        np.savetxt(out/(name+'.csv'),xy,header='x_m,y_m,z_m',comments='',delimiter=',')
if __name__=='__main__':main()
