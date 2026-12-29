"""Pair identical RF scenes across layouts. Fixed total energy per acquisition strategy."""
import panel_human as m
from wifi_layouts import out,layouts
alllayouts=layouts+["wideRandom","wideRegular"]
from scipy.spatial.distance import cdist
from scipy.ndimage import gaussian_filter
from scipy.stats import rankdata
import numpy as np
import csv,sys,time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
cache=Path('build/wifi_human')
cache.mkdir(exist_ok=True,parents=True)
ch=np.r_[1:12,36:49:4,149:166:4,0]
freq=np.r_[np.where(ch[:-1]<15,2407,5000)+5*ch[:-1],24000]/1000
cases=['low','high','all','coherent','balanced','two','highBetter','highFlat','allMatch','highMatch','high4','high2','weighted','highCoherent']
mask=m.mask
grid=m.grid
def metrics(power):
    p=gaussian_filter(power.reshape(mask.shape),.02/m.step)
    n=mask.sum()
    auc=(rankdata(p)[mask.ravel()].sum()-n*(n+1)/2)/(n*(mask.size-n))
    return auc,m.db(p[mask].mean()/p[~mask].mean()),p
def wave(r,k):
    a=k*r
    return ((np.cos(a)-1j*np.sin(a))/r).astype('F')
def solve(job):
    name,z=job
    start=time.time()
    source=name[4:].lower() if name.startswith('wide') else name
    xy=np.loadtxt(out/(source+'.csv'),delimiter=',',skiprows=1)*(2 if name.startswith('wide') else 1)
    d=cdist(xy,xy)
    off=1-np.eye(100)
    coupling=off*.01*.0644/np.maximum(d,.03)
    noise=10**((-174+50+8-15)/20)
    rngs=[np.random.default_rng(4700+i) for i in range(5)]
    scenes=[m.body(180+i) for i in range(5)]
    dist=[cdist(p+[0,0,z],xy) for p,b in scenes]
    phase=np.array([np.exp(1j*np.deg2rad(10*(rng.normal(size=(100,1))+rng.normal(size=(1,100))))) for rng in rngs])
    drift=np.array([(1+.003*rng.normal(size=d.shape))*np.exp(1j*np.deg2rad(.3)*rng.normal(size=d.shape))-1 for rng in rngs])
    thermal0=np.array([(rng.normal(size=d.shape)+1j*rng.normal(size=d.shape))*noise*off for rng in rngs])
    pix=cdist(grid+[0,0,z],xy)
    cube=np.empty((3,21,5,len(grid)),dtype='F')
    widths=[]
    for j,f in enumerate(freq):
        lam=.299792458/f;k=2*np.pi/lam
        A=wave(pix,-k)
        widths.append(m.width(xy,z,k))
        def focus(s):return ((A@s.astype('F'))*A).sum(1)
        leak=coupling*np.exp(-1j*k*d)
        for t,(_,b) in enumerate(scenes):
            G=wave(dist[t],k)
            s=(G.T*(b*lam/(4*np.pi)**1.5).astype('F'))@G
            therm=thermal0[t] if j in [5,11,20] else (rngs[t].normal(size=d.shape)+1j*rngs[t].normal(size=d.shape))*noise*off
            cube[:,j,t]=focus(s*phase[t]*off),focus(leak*drift[t]),focus(therm)
    s,l,a=cube
    # channel 6,36 and 24 GHz use the previous single-tone noise for exact controls.
    # Use independent noise for all channels of the fused scan.
    single=abs(s+l+a)**2
    rows=[];pictures={}
    def record(method,power,w=''):
        for t,p in enumerate(power):
            auc,contrast,img=metrics(p)
            rows.append([name,z,method,t,w,auc,contrast])
            if t==0:pictures[method]=img
    for j,c in enumerate(ch):
        record('ch'+str(c) if c else '24GHz',single[j],widths[j])
    # Regenerate independent ch36 thermal noise before any fusion.
    for j in (11,):
        A=wave(pix,-2*np.pi*freq[j]/.299792458)
        for t,rng in enumerate(rngs):
            a[j,t]=focus((rng.normal(size=d.shape)+1j*rng.normal(size=d.shape))*noise*off)
    match=np.loadtxt(out.parent/'panel10/match.csv',delimiter=',',skiprows=1)[:,2]
    eta=1-10**(match/10)
    del single
    for case in cases:
        ids={'low':np.arange(11),'two':np.array([5,11]),'high4':np.arange(11,15),'high2':np.array([11,19])}.get(case,np.arange(11,20) if case.startswith('high') else np.arange(20))
        weight=np.ones(len(ids))/len(ids)
        if case=='balanced':weight=np.r_[np.full(11,.5/11),np.full(9,.5/9)]
        if case=='weighted':weight=np.r_[np.full(11,.15/11),np.full(9,.85/9)]
        e=eta[ids,None,None] if case.endswith('Match') else 1
        field=(s[ids]*np.asarray(e,dtype='f')+l[ids]*(.1 if case=='highBetter' else 1)+a[ids]*np.float32(np.sqrt(len(ids))))*freq[ids,None,None].astype('f')
        weight=weight.astype('f')
        if case=='highFlat':
            field=field*(np.linalg.norm(grid+[0,0,z],axis=1)/z)**4
        w=weight[:,None,None]
        record(case,abs((field*w).sum(0))**2 if case.lower().endswith('coherent') else (abs(field)**2*w).sum(0))
    np.savez_compressed(cache/f'{name}_{z}.npz',**pictures)
    with (cache/f'{name}_{z}.csv').open('w') as h:csv.writer(h).writerows(rows)
    print(name,z,round(time.time()-start,2),flush=True)
if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=4) as pool:
        list(pool.map(solve,[(n,z) for z in [2,5,1,3,10,20] for n in alllayouts]))
