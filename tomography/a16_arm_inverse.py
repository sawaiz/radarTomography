"""Reconstruct the synthetic IQ archive without using the truth labels in the solver."""
import csv
import time
import numpy as np
from scipy.stats import rankdata
from .a16_arm import (out, fields, grid, freqs, gap, off, forward, adj,
                      C_MM_GHZ, rho, phantom, nodes)

xyz=grid(10,8,15)
roi=np.hypot(*xyz[...,:2].transpose(3,0,1,2))<=80
valid=np.tile(off,(2,2))
drow=np.tile(gap,(2,2))
masks={'all':valid,'same':valid&(drow==0),'near':valid&(drow<=1),'cross':drow>0}
channels={'HH':(slice(128),slice(128)),'VV':(slice(128,None),slice(128,None)),
          'HV':(slice(128),slice(128,None)),'VH':(slice(128,None),slice(128)),
          'co':(slice(None),slice(None)),'quad':(slice(None),slice(None))}
def operators():
    ops=[]
    for b in [0,1]:
        r,g=fields(xyz[roi],b)
        for f in freqs[(freqs>4)==b]:
            phase=np.exp(1j*np.float32(2*np.pi*f/C_MM_GHZ)*r)
            a=np.ascontiguousarray((g*phase[None,:,:,None]).transpose(3,0,1,2).reshape(3,256,-1))
            # Normalize each tone on the response of the full search cylinder.
            a/=np.sqrt(np.linalg.norm(forward(a,np.ones(roi.sum(),'f'))[valid]))
            ops.append(a)
    return ops

def solve(ops,data,band,pol,mask,iters):
    ix,iy=channels[pol]
    keep=masks[mask].copy()
    if pol=='co':
        keep[:128,128:]=keep[128:,:128]=False
    keep=keep[ix,iy]
    ids={'L':range(5),'H':range(5,12),'B':range(12)}[band]
    # Give each band equal total weight when fusing. Same weights across polarization masks.
    systems=[]
    for i in ids:
        wt=1/np.sqrt(5 if i<5 else 7)
        a=ops[i]
        systems.append((a[:,ix],a[:,iy],np.float32(wt)))
    def fwd(v):
        return np.stack([sum((x*v)@y.T for x,y in zip(left,right))*keep*w for left,right,w in systems])
    def back(res):
        return sum(sum(((m.conj()@y)*x).sum(0).real for x,y in zip(left,right))*w
                   for m,(left,right,w) in zip(res,systems))
    y=np.stack([data[i,ix,iy]*keep*w for i,(_,_,w) in zip(ids,systems)])
    if band=='L' and pol in ('quad','HV','HH'):
        u=np.random.default_rng(42).standard_normal(roi.sum()).astype('f')
        assert np.isclose(np.vdot(fwd(u),y).real,u@back(y),rtol=2e-4,atol=1e-6)
    # Early stopped real CGLS. Project negative values only for display/scoring.
    x=np.zeros(roi.sum(),'f')
    res=y.copy()
    p=back(res)
    d=p@p
    for j in range(iters):
        q=fwd(p)
        alpha=d/np.vdot(q,q).real
        x+=alpha*p
        res-=alpha*q
        if j+1<iters:
            g=back(res)
            dd=g@g
            p=g+(dd/d)*p
            d=dd
    vol=np.zeros(roi.shape,'f')
    vol[roi]=np.maximum(x,0)
    return vol

def score(vol,labels):
    val=vol[roi]
    truth=rho[labels[roi]]
    isarm=truth>0
    n=isarm.sum()
    auc=(rankdata(val)[isarm].sum()-n*(n+1)/2)/(n*(len(val)-n))
    muscle=vol[labels==3].mean()
    return [np.corrcoef(val,truth)[0,1],auc,np.corrcoef(val[isarm],truth[isarm])[0,1],
            1-vol[labels==4].mean()/max(muscle,1e-12)]

def main():
    start=time.time()
    data=dict(np.load(out/'rf.npz'))
    assert np.isfinite(data['lossy']).all() and np.allclose(data['nodes_mm'],nodes)
    for name in ['clean_control','clean_lossy','empty']:
        assert np.allclose(data[name],data[name].transpose(0,2,1),rtol=1e-4,atol=1e-8)
    noise=data['noise']
    drift=data['lossy']-data['empty']-data['clean_lossy']-noise
    with open(out/'links.csv','w') as stream:
        writer=csv.writer(stream)
        writer.writerow(['band','polarization','row_gap','pairs_per_tone','control_db','lossy_db','bone_delta_db','drift_db','noise_db'])
        for band,ids in [('L',slice(5)),('H',slice(5,None))]:
            for pol in ['HH','HV','VH','VV','quad']:
                i,j=channels[pol]
                for delta in [*range(8),'all']:
                    mask=(valid if delta=='all' else valid&(drow==delta))[i,j]
                    rms=lambda y:np.linalg.norm(y[ids,i,j][:,mask])
                    writer.writerow([band,pol,delta,mask.sum(),*[20*np.log10(rms(a)/rms(data['empty']) if rms(data['empty'])>0 else np.nan) for a in
                        [data['clean_control'],data['clean_lossy'],data['bone_delta'],drift,noise]]])
    ops=operators()
    labels=phantom(xyz.reshape(-1,3)).reshape(roi.shape)
    volumes={'xyz':xyz,'roi':roi,'labels':labels,'truth':rho[labels]}
    with open(out/'scores.csv','w') as stream:
        writer=csv.writer(stream)
        writer.writerow(['case','band','channel','rows','r','outline_auc','inside_r','bone_dip'])
        for mode,meas in [('control',data['control']-data['empty']),('lossy',data['lossy']-data['empty']),
                          ('clean',data['clean_lossy'])]:
            meas=meas/np.linalg.norm(meas[:,valid],axis=1)[:,None,None]
            for band in ['L','H','B']:
                tests=[(p,'all') for p in channels]+[('quad',m) for m in ['same','near','cross']]
                if mode=='clean': tests=[('quad','all')]
                for pol,mask in tests:
                    name='_'.join([mode,band,pol,mask])
                    v=solve(ops,meas,band,pol,mask,6)
                    volumes[name]=v
                    metrics=score(v,labels)
                    writer.writerow([mode,band,pol,mask,*metrics])
                    stream.flush()
                    print(round(time.time()-start,1),name,np.round(metrics,3),flush=True)
            np.savez_compressed(out/'volumes.npz',**volumes)

if __name__=='__main__':
    main()
