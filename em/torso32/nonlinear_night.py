"""Time-gated HH reconstruction. Run from the repository root with the two archives."""
import json
from pathlib import Path
import numpy as np
from scipy.spatial.distance import cdist
from scipy.ndimage import gaussian_filter, laplace
from scipy.optimize import least_squares, minimize
from scipy.special import expit
from density import pos, shape, rays, invert

ROOT=Path("results/tomography/night1230")
OUT=ROOT/"nonlinear"
SRC=Path("build/night_final")
OUT.mkdir(exist_ok=True)
d=np.load(SRC/"gated.npz")
m=np.load(SRC/"matrix_H.npz")
for k in ("tx","nodes","freq"):
    np.testing.assert_array_equal(d[k],m[k])
tx,n,f=d["tx"],d["nodes"],d["freq"]
t=np.repeat(tx,255)
row=np.repeat(np.arange(len(tx)),255)
r=np.array([np.delete(np.arange(len(n)),s) for s in tx]).ravel()
ang=np.arctan2(n[:,1],n[:,0])
sep=np.arccos(np.clip(np.cos(ang[t]-ang[r]),-1,1))
far=sep>=2*np.pi/3-1e-6
near=sep<=np.pi/6+1e-6
fold=lambda i:(i%32+3*(i//32))%5==0
test=fold(r)
train=~test & ~fold(t)
A=rays(n[t[far]],n[r[far]])
def split(arr):
    e,s=arr[:2].transpose(0,1,3,2).reshape(2,len(t),len(f)).astype(complex)
    return np.log(np.linalg.norm(e,axis=1)/np.linalg.norm(e+s,axis=1)),s
early,se=split(d["early"])
full,sf=split(m["data"][...,0])
late=sf-se
tones=list(range(len(f)))
report=dict(tones_GHz=f[tones].tolist(),gate_ns=[.4,.8])
for name,mask in [('early_paths',far),('echo_paths',near)]:
    report[name]=dict(total=int(mask.sum()),train=int((train&mask).sum()),test=int((test&mask).sum()),
                      median_late_scatter_energy_fraction=float(np.median(d["late_fraction"][:,1].ravel()[mask])))

def outline(use):
    # Line normal, signed offset and nearest layer at chord midpoint.
    a,b=n[t],n[r]
    h=(b-a)[:,[1,0]]*[1,-1]
    h/=np.maximum(1e-8,np.linalg.norm(h,axis=1,keepdims=True))
    offset=(a[:,:2]*h).sum(1)
    j=np.rint((t//32+r//32)/2).astype(int)
    keep=use&(abs(offset)>65)&(abs(offset)<210)
    def residual(v):
        p=v.reshape(8,4)
        radius=np.linalg.norm(p[j,:2]*h,axis=1)
        distance=abs(offset-(p[j,2:]*h).sum(1))
        return np.r_[((.45+(radius-distance)/100-early)[keep]),np.diff(p,axis=0).ravel()/12]
    fit=least_squares(residual,np.tile([130,130,0,0],8),loss='soft_l1',f_scale=.12,
                      bounds=(np.tile([60,60,-60,-60],8),np.tile([210,210,60,60],8)))
    p=fit.x.reshape(8,4)
    widths=np.array([np.interp(np.arange(15)/2,np.arange(8),v) for v in p.T])
    x,y,z=pos.transpose(3,0,1,2)
    a,b,c,e=widths
    return expit(8*(1-np.hypot((x-c)/a,(y-e)/b))),p

def green(dist,freq):
    return np.exp((-2j*np.pi*freq/299.792458)*dist)/dist

def fit(use,tag):
    mask,p=outline(use)
    ae=A[use[far]]
    target=early[far&use]
    raw=invert(ae,target)
    seed=mask*np.maximum(.12,gaussian_filter(raw,1))
    idx=np.where((mask>.06)&np.all(np.indices(shape)%2==0,axis=0))
    pts=pos[idx]
    dist=cdist(pts,pts)
    np.fill_diagonal(dist,1)
    models=[]
    for i in tones:
        G=green(dist,f[i])
        np.fill_diagonal(G,0)
        B=green(cdist(pts,n),f[i])
        models.append((G,B,late[:,i]))
    print(tag,len(pts),p.mean(0),flush=True)
    info=dict(ellipse_mm=p.tolist(),wave_cells=len(pts),scores={})
    report[tag]=info
    echo=near&use
    blur=lambda x:gaussian_filter(x,.8)
    def wave(x,c,score=False):
        v=blur(x)[idx]
        grad=np.zeros(shape)
        cost=err=power=0.
        for G,B,y in models:
            U=np.linalg.solve(np.eye(len(v))-c*G*v,B) if c else B
            pred=((U[:,tx].T*v)@B)[row,r]
            gain=np.vdot(pred[echo],y[echo])/np.vdot(pred[echo],pred[echo]).real
            res=gain*pred-y
            den=np.linalg.norm(y[echo])**2
            cost+=np.linalg.norm(res[echo])**2/den
            if score:
                check=test&near
                err+=np.linalg.norm(res[check])**2
                power+=np.linalg.norm(y[check])**2
            # Reciprocity gives dK=U.T diag(dv) U. Profiled gain is stationary.
            R=np.zeros((len(tx),len(n)),complex)
            R[row[echo],r[echo]]=res[echo].conj()
            grad[idx]+=2*(gain*(U[:,tx]*(U@R.T)).sum(1)).real/den
        if score:return float(np.sqrt(err/power))
        return cost/len(models),blur(grad)/len(models)
    def loss(v,c):
        x=v.reshape(shape)
        residual=ae@v-target
        cost=np.mean(residual**2)
        grad=2*(ae.T@residual).reshape(shape)/len(target)
        smooth=-laplace(x)
        prior=2*(1-mask)**2+.1
        cost+=np.mean(.6*x*smooth+prior*(x-seed)**2)
        grad+=2*(.6*smooth+prior*(x-seed))/x.size
        if c is not None:
            value,dw=wave(x,c)
            cost+=.045*value
            grad+=.045*dw
        return cost,grad.ravel()
    coupling=-4j
    if tag=="validation":
        v=seed.ravel()
        direction=np.random.default_rng(31).normal(size=v.size)
        eps=1e-6
        fd=(loss(v+eps*direction,coupling)[0]-loss(v-eps*direction,coupling)[0])/(2*eps)
        deriv=loss(v,coupling)[1]@direction
        np.testing.assert_allclose(fd,deriv,rtol=1e-4,atol=1e-8)
        info["gradient_check"]=[fd,deriv]
    maps=dict(full=invert(ae,full[far&use]),early=raw,seed=seed)
    for name,c in [('shape_only',None),('born',0),('nonlinear',coupling)]:
        sol=minimize(loss,seed.ravel(),args=(c,),method='L-BFGS-B',jac=True,
                     bounds=[(0,2)]*seed.size,options={'maxiter':80,'gtol':1.e-6})
        print(name,sol.nit,sol.message,flush=True)
        info[name]=dict(iterations=sol.nit,termination=str(sol.message))
        maps[name]=sol.x.reshape(shape)
    if tag=="validation":
        for key,x in maps.items():
            pred=A[test[far]]@x.ravel()
            db=lambda y:float(np.sqrt(np.mean((pred-y[test&far])**2))*20/np.log(10))
            info["scores"][key]=dict(early_db=db(early),full_db=db(full),
                                   born_echo_nrmse=wave(x,0,True),nonlinear_echo_nrmse=wave(x,coupling,True))
        print(info["scores"],flush=True)
    return dict(maps,outline=mask)

if __name__=="__main__":
    fit(train,"validation")
    maps=fit(np.ones(len(t),bool),"all_links")
    old=np.load(ROOT/"long/density.npz")
    np.testing.assert_allclose(maps['full'],old['transmission'],atol=1e-5)
    maps['short']=np.load(ROOT/"short/density.npz")['transmission']
    maps['conductivity']=old['conductivity']
    interior=(pos[...,0]/160)**2+(pos[...,1]/110)**2<=1
    for k,x in maps.items():
        corr=lambda a,b:float(np.corrcoef(a.ravel(),b.ravel())[0,1])
        report["all_links"]["scores"][k]=dict(envelope=corr(x,interior),internal=corr(x[interior],maps['conductivity'][interior]),
                                              core_by_radius={str(q):corr(x[keep],maps["conductivity"][keep]) for q in (.6,.7,.8,.9) for keep in [(pos[...,0]/160)**2+(pos[...,1]/110)**2<=q**2]},
                                              previous=corr(x,maps['full']))
    np.savez_compressed(OUT/"density.npz",**maps,pos_mm=pos)
    (OUT/"metrics.json").write_text(json.dumps(report,indent=2)+'\n')
    print(report["all_links"]["scores"])
