"""Dyadic second-Born fit to the long-window H-transmit detector set."""
import numpy as np
import json,sys
from scipy.ndimage import laplace, gaussian_filter
from scipy.optimize import minimize
import nonlinear_night as base
from density import invert,pos,shape
from ring_image import AXES

out=base.ROOT/'vector'
out.mkdir(exist_ok=True)
def dyad(a,b,f,self_field=False):
    delta=a[:,None]-b
    dist=np.linalg.norm(delta,axis=2)
    if self_field:np.fill_diagonal(dist,1.)
    u=delta/dist[:,:,None]
    kr=2*np.pi*f*dist/299.792458
    q=1j/kr+1/kr**2
    # e^-ikr convention. Remove singular self-interaction.
    g=base.green(dist,f)
    if self_field:np.fill_diagonal(g,0)
    return ((g*(1-q))[:,:,None,None]*np.eye(3)+
            (g*(3*q-1))[:,:,None,None]*u[:,:,:,None]*u[:,:,None,:])

def run(use,vertical,split=False,sub=None):
    mask,p=base.outline(use)
    idx=np.where((mask>.06)&np.all(np.indices(shape)%2==0,axis=0))
    pts=pos[idx]
    A=base.A[use[base.far]]
    y=base.early[use&base.far]
    seed=mask*np.maximum(.12,gaussian_filter(invert(A,y),1))
    if sub is not None:
        from change_night import attenuation
        lower=mask*gaussian_filter(attenuation(sub,use),1)
        seed=.5*(seed+lower*np.linalg.norm(seed)/np.linalg.norm(lower))
    models=[]
    for i in base.tones:
        f=base.f[i]
        G=dyad(pts,pts,f,True).transpose(0,2,1,3).reshape(3*len(pts),-1)
        B=np.einsum('mnij,npj->minp',dyad(pts,base.n,f),AXES).reshape(len(G),-1)
        Y=np.zeros((len(base.tx),256,2),complex)
        Y[base.row,base.r,0]=base.late[:,i]
        Y[base.row,base.r,1]=vertical[:,i].ravel()
        models.append((-4j*G,B,B[:,2*base.tx].copy(),Y))
    def select(flag):
        M=np.zeros((len(base.tx),256),bool)
        M[base.row,base.r]=flag&base.near
        return M
    train,check=map(select,(use,base.test))
    blur=lambda v:gaussian_filter(v,.8)
    def wave(x,score=False):
        v=np.repeat(blur(x)[idx],3)[:,None]
        cost=0
        grad=np.zeros(shape)
        err=np.zeros(2)
        power=np.zeros(2)
        for G,B,T,Y in models:
            U=T+G@(v*T)
            P=((v*U).T@B).reshape(Y.shape)
            gain=np.vdot(P[train],Y[train])/np.vdot(P[train],P[train]).real
            if split:
                gain=(P[train].conj()*Y[train]).sum(0)/(abs(P[train])**2).sum(0)
            R=P*gain-Y
            if score:
                err+=(abs(R[check])**2).sum(0)
                power+=(abs(Y[check])**2).sum(0)
                continue
            R[~train]=0
            den=np.linalg.norm(Y[train])**2
            cost+=np.linalg.norm(R)**2/den
            adj=B@(gain*R.conj()).reshape(len(T.T),-1).T
            dv=(U*adj+T*(G@(v*adj))).reshape(len(pts),-1).sum(1)
            grad[idx]+=2*dv.real/den
        if score:return [*np.sqrt(err/power),np.sqrt(err.sum()/power.sum())]
        return cost/len(models),blur(grad)/len(models)
    def loss(v):
        x=v.reshape(shape)
        w,g=wave(x)
        err=A@v-y
        grad=2*(A.T@err).reshape(shape)/len(y)
        smooth=-laplace(x)
        prior=2*(1-mask)**2+.1
        cost=np.mean(err**2)+np.mean(.6*x*smooth+prior*(x-seed)**2)
        grad+=2*(.6*smooth+prior*(x-seed))/x.size
        return cost+.045*w,(grad+.045*g).ravel()
    v=seed.ravel()
    d=np.random.default_rng(52).standard_normal(len(v))*1e-6
    numerical=(loss(v+d)[0]-loss(v-d)[0])/2
    analytic=loss(v)[1]@d
    np.testing.assert_allclose(numerical,analytic,rtol=1e-4,atol=1e-12)
    sol=minimize(loss,v,jac=True,method='L-BFGS-B',bounds=[(0,2)]*len(v),
                 options={'maxiter':80,'gtol':1.e-6})
    print(sol.message,sol.nit,flush=True)
    assert sol.success
    x=sol.x.reshape(shape)
    info=dict(iterations=sol.nit,gradient=[numerical,analytic])
    if not use.all():
        pred=base.A[base.test[base.far]]@sol.x
        info['full_db']=np.sqrt(np.mean((pred-base.full[base.test&base.far])**2))*20/np.log(10)
        info['echo_H_V_joint']=wave(x,True)
        info['seed_H_V_joint']=wave(seed,True)
    return x,info

if __name__=='__main__':
    z=np.load(base.SRC/'vertical.npz')
    for k in ('freq','tx','peak_ns'):np.testing.assert_array_equal(z[k],base.d[k])
    split='--split' in sys.argv
    sub=np.load(base.SRC/'rust915.npz') if '--sub' in sys.argv else None
    if sub is not None:np.testing.assert_array_equal(sub['tx'],base.tx)
    suffix=('_split' if split else '')+('_sub' if sub is not None else '')
    _,validation=run(base.train,z['late'],split,sub)
    print(validation,flush=True)
    vector,results=run(np.ones_like(base.train),z['late'],split,sub)
    old=np.load(base.OUT/'density.npz')
    roi=(pos[...,0]/160)**2+(pos[...,1]/110)**2
    corr=lambda x,y:np.corrcoef(x.ravel(),y.ravel())[0,1]
    results.update(envelope=corr(vector,roi<=1),previous=corr(vector,old['nonlinear']))
    for radius in (1,.8,.6):
        inside=roi<=radius**2
        results[str(radius)]=corr(vector[inside],old['conductivity'][inside])
    np.savez_compressed(out/f'vector{suffix}.npz',vector=vector,pos_mm=pos)
    (out/f'scores{suffix}.json').write_text(json.dumps(dict(validation=validation,all_links=results),indent=2)+'\n')
    print(results)
