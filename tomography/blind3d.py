"""Blind range, near-field 3-D backprojection with 100 sequential radios."""
from pathlib import Path
import numpy as np
from scipy.spatial.distance import cdist,pdist
from scipy.ndimage import gaussian_filter
from concurrent.futures import ProcessPoolExecutor
import time,sys
import panel_human as human
from wifi_human import wave, freq
out=Path('results/tomography/blind3d')
cache=Path('build/blind3d')
for d in (out,cache):d.mkdir(exist_ok=True,parents=True)
bands=freq[11:20]
k=2*np.pi*bands/.299792458
names=['flat','angled','curved','door']
ranges=human.ranges
coarse=np.arange(.513,22.01,.05)
xs=np.arange(-25,26)*.03
ys=np.arange(-36,37)*.03
dz=np.arange(-12,13)*.03
def layout(name):
    xy=2*np.loadtxt(out.parent/'wifi_panel/random.csv',delimiter=',',skiprows=1)
    x,y,z=xy.T
    if name=='angled':z[:]=abs(x)*np.tan(np.deg2rad(35))
    if name=='curved':z[:]=.75-np.sqrt(.75**2-x*x)
    if name=='door':
        # Two staggered tracks down each jamb plus header
        pts=[]
        for side in (-1,1):
            for j in range(2):
                for i in range(21):
                    pts.append((side*(.54+.095*j),-1.05+.098*i+.044*j,0))
        pts.extend((u,1.05,0) for u in np.linspace(-.51,.51,16))
        xy=np.array(pts)
    xy[:,2]-=xy[:,2].mean()
    assert xy.shape==(100,3) and pdist(xy).min()>.063
    return xy
def grid(z,y,x):
    return np.stack(np.meshgrid(z,y,x,indexing='ij'),axis=-1)[...,[2,1,0]].reshape(-1,3)
def simulate(xy,depth,trial,noise_shift=0):
    p,b=human.body(180+trial)
    dist=cdist(p+[0,0,depth],xy)
    rng=np.random.default_rng(4700+trial)
    off=1-np.eye(100)
    d=cdist(xy,xy)
    phase=np.exp(1j*np.deg2rad(10*(rng.normal(size=(100,1))+rng.normal(size=(1,100)))))
    drift=(1+.003*rng.normal(size=d.shape))*np.exp(1j*np.deg2rad(.3)*rng.normal(size=d.shape))-1
    leak=.01*.0644/np.maximum(d,.03)*drift
    noise=10**((-174+50+8-15)/20)*np.sqrt(len(k))
    # Same thermal noise sequence as wifi_human.py for the nine-channel fusion
    def rnd():return rng.normal(size=d.shape)+1j*rng.normal(size=d.shape)
    draws=[rnd() for _ in range(20+noise_shift)][noise_shift:]
    matrices=[]
    for j,w in enumerate(k):
        g=wave(dist,w)
        s=(g.T*(b*(2*np.pi/w)/(4*np.pi)**1.5).astype('F'))@g
        iq=phase*s+leak*np.exp(-1j*w*d)+noise*draws[19 if j==0 else j+10]
        matrices.append((iq*off).astype('F'))
    return np.stack(matrices)
def backproject(points,xy,iq):
    # iq dimensions are scene, frequency, tx, rx. No target coordinates.
    res=np.empty((len(iq),len(points),3),'f')
    for start in range(0,len(points),12000):
        r=cdist(points[start:start+12000],xy)
        r2=r**-2
        norm=np.sqrt(r2.sum(1)**2-(r2*r2).sum(1)).astype('f')
        lo=np.zeros((len(iq),len(r)),'F')
        hi=np.zeros_like(lo);ind=np.zeros(lo.shape,'f')
        for j,w in enumerate(k):
            a=wave(r,-w)
            for i,s in enumerate(iq[:,j]):
                h=((a@s)*a).sum(1)*np.float32(bands[j])/norm
                ind[i]+=abs(h)**2
                if j<4:lo[i]+=h
                else:hi[i]+=h
        res[:,start:start+len(r),0]=ind/9
        res[:,start:start+len(r),1]=(abs(lo)**2/4+abs(hi)**2/5)/9
        res[:,start:start+len(r),2]=abs(lo+hi)**2/81
    return res
def search(xy,iq):
    # coarse 3D search, pool strongest 12 voxels over the transverse field
    pts=grid(coarse,np.arange(-10,11)*.102,np.arange(-7,8)*.102)
    power=backproject(pts,xy,iq).reshape(len(iq),len(coarse),-1,3)
    score=np.partition(power,-12,axis=2)[:,:,-12:].mean(2)
    return score,coarse[score[:,:,1].argmax(1)]
def fine(xy,iq,seed):
    vox=backproject(grid(dz+seed,ys,xs),xy,iq[None]).reshape(len(dz),len(ys),len(xs),3)
    return gaussian_filter(vox,(.45,2/3,2/3,0))
def run(name):
    start=time.time()
    xy=layout(name)
    np.savetxt(out/(name+'.csv'),xy,header='x_m,y_m,z_m',comments='',delimiter=',')
    jobs=[(depth,t) for depth in ranges for t in range(5)]
    iq=np.stack([simulate(xy,*job) for job in jobs])
    print(name,'forward',time.time()-start,flush=True)
    scores,seed=search(xy,iq)
    np.savez(cache/(name+'_search.npz'),scores=scores,seed=seed)
    print(name,'search',time.time()-start,seed.reshape(-1,5),flush=True)
    for i,(depth,t) in enumerate(jobs):
        vol=fine(xy,iq[i],seed[i])
        np.savez(cache/f'{name}_{depth}_{t}.npz',power=vol,seed=seed[i])
        if t==4:print(name,depth,time.time()-start,flush=True)
if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=4) as pool:
        list(pool.map(run,sys.argv[1:] or names))
