"""Single-scattering bistatic radar screen. Run from repo root with .venv/bin/python."""
import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.stats import rankdata
from scipy.optimize import brentq
from pathlib import Path
import csv,sys
out=Path('results/tomography/panel_human')
out.mkdir(exist_ok=True,parents=True)
cache=Path('build/panel_human')
cache.mkdir(exist_ok=True,parents=True)
bands=[2.437,5.18,12,24,60]
ranges=[1,2,3,5,10,20]
cases=['clean','thermal','phase1','phase5','phase10','phase30','leak','combined','better','worse']
step=.008
Y,X=np.mgrid[-135:136,-93:94]*step
def relief(x,y):
    # Projected ellipsoids and tapered limb capsules, dimensions in metres
    h=np.full_like(x,-1.)
    for a,b,w,l,d in [(0,.76,.098,.129,.095),(0,.605,.063,.10,.06),
                      (0,.36,.218,.30,.14),(0,.10,.163,.212,.12),(0,-.005,.186,.147,.12)]:
        q=1-((x-a)/w)**2-((y-b)/l)**2
        h=np.maximum(h,np.where(q>=0,d*np.sqrt(q.clip(0)), -1))
    for s in (-1,1):
        for a,b,c,e,r,t in [(.157,.514,.245,.455,.079,.058),(.24,.46,.377,.217,.058,.046),
            (.377,.217,.465,.025,.05,.031),(.465,.025,.494,-.093,.03,.04),
            (.088,-.028,.126,-.417,.096,.061),(.126,-.417,.168,-.775,.063,.039),
            (.168,-.775,.19,-.838,.04,.048)]:
            u=np.clip(((s*x-a)*(c-a)+(y-b)*(e-b))/((c-a)**2+(e-b)**2),0,1)
            q=(r+(t-r)*u)**2-(s*x-a-u*(c-a))**2-(y-b-u*(e-b))**2
            h=np.maximum(h,np.where(q>=0,np.sqrt(q.clip(0)),-1))
    return h
mask=relief(X,Y)>=0
grid=np.c_[X.ravel(),Y.ravel(),np.zeros(X.size)]
def array(n):
    j,i=np.indices((n,n)).reshape(2,-1)
    return .0644*np.c_[(i+.5*(j%2)-(n-.5)/2)*9.5/(n-.5),(j-(n-1)/2)*np.sqrt(3)/2*9/(n-1),np.zeros(n*n)]
def body(seed):
    rng=np.random.default_rng(seed)
    x,y=rng.uniform(-.55,.55,20000),rng.uniform(-.90,.90,20000)
    h=relief(x,y);ok=h>=0
    p=np.c_[x[ok],y[ok],.08-h[ok]]
    return p,np.exp(2j*np.pi*rng.random(len(p)))/np.sqrt(len(p))
def green(pts,xy,z,k):
    from scipy.spatial.distance import cdist
    r=cdist(pts+[0,0,z],xy)
    return (np.exp(-1j*k*r)/r).astype('F')
def focus(A,s):
    return ((A@s)*A).sum(1).reshape(X.shape)
def width(xy,z,k):
    r=np.linalg.norm(xy+[0,0,z],axis=1)
    def norm(a):return (a**-2).sum()**2-(a**-4).sum()
    def half(x):
        t=np.linalg.norm(xy+[x,0,z],axis=1)
        a=np.exp(1j*k*(t-r))/(r*t)
        return abs(a.sum()**2-a@a)**2/(norm(r)*norm(t))-.5
    return 200*brentq(half,0,2*np.pi/k*(z+.4))
def db(x):return 10*np.log10(np.maximum(x,1e-32))
def score(power):
    # ROC AUC, positives are projected target pixels. Fixed 2 cm RMS averaging.
    p=gaussian_filter(power,.02/step)
    n=mask.sum()
    auc=(rankdata(p)[mask.ravel()].sum()-n*(n+1)/2)/(n*(mask.size-n))
    return auc,db(p[mask].mean()/p[~mask].mean())
def solve(f,z,n,trials):
    xy=array(n);N=len(xy)
    lam=.299792458/f;k=2*np.pi/lam
    A=green(grid,xy,z,k).conj()
    d=np.linalg.norm(xy[:,None]-xy,axis=2)
    off=1-np.eye(N)
    leak=off*10**(-40/20)*(.0644/np.maximum(d,.03))*np.exp(-1j*k*d)
    noise=10**((-174+50+8-15)/20)
    scale=lam*10**((3+3-6)/20)/(4*np.pi)**1.5
    w=width(xy,z,k)
    rows=[]
    for rep in range(trials):
        rng=np.random.default_rng(4700+rep)
        p,b=body(180+rep)
        G=green(p,xy,z,k)
        s=((G.T*(b*scale).astype('F'))@G)*off
        def normal():return rng.normal(size=s.shape)
        # residual inter-node phase per TX or RX after nominal calibration
        phase=np.deg2rad(rng.normal(size=(N,1))+rng.normal(size=(1,N)))
        # blank subtraction, changes in leakage transfer between blank and scene
        delta=leak*((1+.003*normal())*np.exp(1j*np.deg2rad(.3)*normal())-1)
        thermal=(normal()+1j*normal())*noise*off*np.sqrt(N/100)
        def back(m):return focus(A,m.astype('F'))
        true=back(s);noiseimg=back(thermal);stray=back(delta)
        imgs={'clean':true,'thermal':true+noiseimg}
        for a in (1,5,10,30):
            imgs['phase'+str(a)]=back(s*np.exp(1j*phase*a))+noiseimg
        imgs.update(leak=imgs['thermal']+stray,combined=imgs['phase10']+stray,
                    better=imgs['phase10']+.1*stray,worse=imgs['phase10']+10*stray)
        powers=np.array([abs(imgs[c])**2 for c in cases])
        if rep==0:
            np.savez_compressed(cache/f'{n}_{f}_{z}.npz',power=powers,
                scene=s,iq=s*np.exp(1j*phase*10)+thermal+delta,xy=xy)
        for name,im in zip(cases,powers):
            auc,contrast=score(im)
            rows.append([n,f,z,rep,name,w,auc,contrast,db(np.mean(abs(s)**2))+15,db(np.mean(abs(delta)**2))+15])
    print(n,f,z,'width',round(w,2),'AUC',np.round(np.array([r[6] for r in rows]).reshape(-1,len(cases)).mean(0),2),flush=True)
    return rows
if __name__=='__main__':
    n=int(sys.argv[1]) if len(sys.argv)>1 else 10
    with (out/f'trials{n}.csv').open('w') as handle:
        writer=csv.writer(handle)
        writer.writerow('side,GHz,distance_m,trial,case,FWHM_cm,AUC,contrast_dB,echo_dBm,residual_leak_dBm'.split(','))
        for z in ([2] if n!=10 else ranges):
            for f in bands:
                writer.writerows(solve(f,z,n,5 if n==10 else 3)); handle.flush()
