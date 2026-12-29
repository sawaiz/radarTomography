"""Exterior phasor reconstruction. Only Chimera probe spectra and geometric priors enter fit."""
from pathlib import Path
import csv
import numpy as np
from sweep import H,V

root=Path('results/tomography/phase_ring')
out=root/'reconstruction'
out.mkdir(exist_ok=True)
snap=np.load(root/'detector_snapshot.npz')
nodes=snap['nodes']
axes=np.stack([H,V],axis=1)
f=np.where(np.isclose(snap['freq'],2.437))[0].item()
k0=2*np.pi*2.437/299.792458
keys=['128H','124V','216H']
# Coarse equivalent electric currents inside the known outer envelope, no tissue labels.
grid=np.mgrid[-120:121:40,-80:81:40,-180:181:40].reshape(3,-1).T
def radius(q):
    return np.hypot(q[...,0]/160,q[...,1]/110)
sources=grid[radius(grid)<=.82]
def green(points,src,k):
    # e^(+iwt); outgoing vector dipole dyadic. Overall scale absorbed by fitted moments.
    r=points[:,None,:]-src[None,:,:]
    d=np.maximum(np.linalg.norm(r,axis=2),1.)
    n=r/d[:,:,None]
    u=1/(k*d)
    v=np.exp(-1j*k*d)/d
    a=v*(1-1j*u-u*u)
    b=v*(-1+3j*u+3*u*u)
    g=(n[:,:,:,None]*n[:,:,None,:])*b[:,:,None,None]
    for j in range(3):g[:,:,j,j]+=a
    return g.transpose(0,2,1,3).reshape(len(points),3,-1)
def direct(points,tx,pol,k):
    vec=(H if pol=='H' else V)[tx]
    # Each soft source component extends one +axis air cell in the mesh.
    return np.einsum('nij,j->ni',green(points,nodes[tx]+4.5*np.eye(3),k).reshape(len(points),3,3,3).diagonal(axis1=2,axis2=3),vec)
def rel(a,b):
    return np.linalg.norm(a-b)/np.linalg.norm(b)
def fit(key):
    tx=int(key[:-1]); pol=key[-1]
    i=[''.join(x) for x in snap['keys']].index(key)
    e,s,_=snap['fields'][i,:,f].astype(complex)
    ids=np.delete(np.arange(256),tx)
    basis=axes[ids]
    def project(g):
        return np.einsum('nij,njk->nik',basis,g).reshape(510,-1)
    # Fixed, spatially interleaved validation split. Hold out both components and both scenes.
    val=((ids%32+3*(ids//32))%5==0)
    def train(mask):
        best=None
        for scale in np.linspace(.98,1.035,23):
            k=k0*scale
            u=np.einsum('nij,nj->ni',basis,direct(nodes[ids],tx,pol,k))
            gain=np.vdot(u[mask],e[mask])/np.vdot(u[mask],u[mask])
            err=rel(u[mask]*gain,e[mask])
            if best is None or err<best[0]:best=err,k,gain,u*gain
        _,k,gain,pred=best
        b=project(green(nodes[ids],sources,k))
        a=b[np.repeat(mask,2)]
        aa=a@a.conj().T
        lam=.05*np.trace(aa).real/len(aa)
        weights=a.conj().T@np.linalg.solve(aa+lam*np.eye(len(aa)),s[mask].ravel())
        return k,gain,weights,pred,(b@weights).reshape(255,2)
    k,g,w,u,v=train(~val)
    metrics=[key,int(val.sum()),rel(u[val],e[val]),rel(v[val],s[val]),rel(u[val]+v[val],(e+s)[val]),rel(u[val],(e+s)[val])]
    k,g,w,u,v=train(np.ones(255,bool))
    print(key,metrics,'k/k0',k/k0,'fit',rel(u,e),rel(v,s),flush=True)
    return (tx,pol,k,g,w),metrics+[k/k0]
def predict(q,model,empty=False):
    tx,pol,k,g,w=model
    a=direct(q,tx,pol,k)*g
    if not empty:
        for i in range(0,len(q),1024):
            a[i:i+1024]+=(green(q[i:i+1024],sources,k)@w)
    return a
def valid(q,tx,empty=False):
    return (np.linalg.norm(q[...,:2],axis=-1)<=345)&(np.linalg.norm(q-nodes[tx],axis=-1)>=65)&(empty|(radius(q)>=1.08))
def main():
    results=[fit(key) for key in keys]
    with (out/'holdout.csv').open('w',newline='') as fh:
        c=csv.writer(fh,lineterminator='\n')
        c.writerow(['tx','held_out_rx','empty_nrmse','scatter_nrmse','total_nrmse','direct_only_total_nrmse','fitted_k_over_k0'])
        c.writerows([r[1] for r in results])
    xyz=np.mgrid[-340:341:10,-340:341:10,-190:191:10].transpose(1,2,3,0)
    volumes=[]
    for j,(model,_) in enumerate([results[0]]+results):
        mask=valid(xyz,model[0],j==0)
        volume=np.full(xyz.shape,np.nan+0j,np.complex64)
        volume[mask]=predict(xyz[mask],model,j==0)
        volumes.append(volume)
    np.savez_compressed(out/'volume.npz',fields=volumes,x=xyz[:,0,0,0],y=xyz[0,:,0,1],z=xyz[0,0,:,2],cases=['128H empty']+keys)
if __name__=='__main__':
    main()
