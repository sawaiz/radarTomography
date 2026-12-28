"""3-D phase/amplitude and nonlinear distorted-wave A16 forearm experiment."""
import numpy as np
from scipy import sparse
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.optimize import minimize
from .a16_arm import nodes, off, freqs, materials, C_MM_GHZ, fields, forward, out
from .a16_arm_inverse import xyz,roi,valid
from .a16_arm_cal import correct
from .a16_bone_data import dest

# 5 mm transverse, 10 mm axial voxel spacing. All four polarization pairs.
step=np.array([5,5,10])
origin=np.array([-65,-65,-150])
shape=(27,27,31)
world=np.moveaxis(np.indices(shape),0,-1)*step+origin
ij=np.where(np.triu(off))
start,end=nodes[ij[0]],nodes[ij[1]]
def trace(src,stop):
    # Sparse midpoint line integral on the new grid. Smooth the voxel basis
    # separately in the optimizer so the same basis works on both path sets.
    n=96
    delta=stop-src
    ds=np.linalg.norm(delta,axis=1)/n
    blocks=[]
    for i in range(0,len(src),4096):
        sl=slice(i,i+4096)
        pts=src[sl,None]+delta[sl,None]*((np.arange(n)+.5)/n)[None,:,None]
        q=np.rint((pts-origin)/step).astype('i')
        r,c=np.where(((q>=0)&(q<shape)).all(axis=2))
        idx=np.ravel_multi_index(q[r,c].T,shape)
        blocks.append(sparse.coo_matrix((ds[sl][r],(r,idx)),shape=(len(delta[sl]),np.prod(shape))).tocsr())
    return sparse.vstack(blocks,format='csr')

def material(f):
    er,s=materials[int(f>4),3]
    return 2j*np.pi*f/C_MM_GHZ*(np.sqrt(er+1j*s/(2*np.pi*f*1e9*8.854e-12))-1)
beta=np.array([material(f) for f in freqs])

def reduce_iq(empty,loaded):
    # Least squares through the origin over reciprocal pairs and feed states.
    def gather(a):
        u=a.reshape(12,2,128,2,128).transpose(0,1,3,2,4)
        return np.concatenate([u[...,ij[0],ij[1]],u[...,ij[1],ij[0]]],1)
    d,y=gather(empty),gather(loaded)
    p=(abs(d)**2).sum((1,2))
    t=(d.conj()*y).sum((1,2))/(p+1e-25)
    floor=np.linalg.norm(empty[:,valid],axis=1)[:,None]*10**(-50/20)/np.sqrt(valid.sum())
    snr=np.sqrt(p)/(floor+1e-20)
    return t.astype(complex),snr

def first_stage(t,snr):
    # Separate center-ray reconstruction to make the initialization reproducible
    # without using any reference image or simulator labels.
    # Only use the grid system matrix here. No simulated lengths needed.
    a=coarse_matrix()
    w=(snr>12)
    den=w.sum(0)
    y=(np.clip(-np.log(abs(t)+1e-10),-.5,5)/(-beta.real[:,None])*w).sum(0)/np.maximum(den,1)
    m=a[den>0]
    v=np.zeros(roi.shape)
    h=.95/np.max(m.T@(m@np.ones(m.shape[1])))
    for _ in range(45):
        v[roi]=np.maximum(0,v[roi]+h*(m.T@(y[den>0]-m@v[roi])))
        v=.85*v+.15*gaussian_filter(v,.7)
        v[~roi]=0
    return v

def coarse_matrix():
    n=224
    p=start[:,None]+(end-start)[:,None]*((np.arange(n)+.5)/n)[None,:,None]
    q=np.rint((p-xyz[0,0,0])/10).astype('i')
    r,c=np.where(((q>=0)&(q<roi.shape)).all(2))
    j=np.ravel_multi_index(q[r,c].T,roi.shape)
    return sparse.coo_matrix((np.linalg.norm(end-start,axis=1)[r]/n,(r,j)),shape=(len(start),roi.size)).tocsr()[:,roi.ravel()]

def seed(v):
    u=map_coordinates(v,((world-xyz[0,0,0])/10).transpose(3,0,1,2),order=1)
    smooth=gaussian_filter(u,(1.2,1.2,1.4))
    return np.clip((smooth-.08)/.28,0,1),smooth>.067

def blur(v):
    return gaussian_filter(v.reshape(shape),(.91,.91,.39),mode='reflect').ravel()

def penalty(x):
    v=x.reshape(shape)
    g=np.zeros_like(v)
    cost=0.
    for i,w in enumerate([1.,1.,2.]):
        a,b=np.moveaxis(v,i,0),np.moveaxis(g,i,0)
        diff=a[1:]-a[:-1]
        cost+=w*.5*np.sum(diff**2)
        b[1:]+=diff*w
        b[:-1]-=diff*w
    return cost,g.ravel()

def phase_target(t,snr,ids):
    # Adjacent-tone phase differences avoid integer-cycle ambiguity across the two bands.
    # Combine log amplitude and phase slopes as equivalent muscle path length.
    b=beta[ids,None]
    z=t[ids]
    noise=1/np.maximum(snr[ids],1)
    wt=1/(.045**2+(noise/np.maximum(abs(z),noise))**2)
    wt*=snr[ids]>10
    log=np.clip(np.log(abs(z)+1e-12),-6,.5)
    num=(wt*log*b.real).sum(0)
    den=(wt*b.real**2).sum(0)
    for band in [0,1]:
        idx=np.where((freqs[ids]>4)==band)[0]
        if len(idx)<2:continue
        dw=np.angle(z[idx[1:]]*z[idx[:-1]].conj())
        weights=np.minimum(wt[idx[1:]],wt[idx[:-1]])*.5
        slope=np.diff(b[idx].imag,axis=0)
        num+=(weights*dw*slope).sum(0)
        den+=(weights*slope**2).sum(0)
    return np.clip(num/(den+1e-12),-3,130),np.minimum(den,6.)

class Scatter:
    """Single-scattering volume integral with incident and returning fields
    recomputed through the current complex optical paths. No multiple bounce."""
    def __init__(self,support,empty,loaded):
        sel=support.copy()
        sel[::2,:,:]=False
        sel[:,::2,:]=False
        self.idx=np.flatnonzero(sel.ravel())
        pts=world[sel]
        self.paths=trace(np.repeat(nodes,len(pts),0),np.tile(pts,(128,1)))
        self.ops=[]
        for i in (2,8):
            f=freqs[i]
            r,g=fields(pts,i==8)
            a=(g*np.exp(2j*np.pi*f/C_MM_GHZ*r)[None,:,:,None]).transpose(3,0,1,2).reshape(3,256,-1)
            raw=correct(empty[i:i+1],loaded[i:i+1],valid)[0]
            # Profile a single unknown complex antenna/scattering gain per band.
            self.ops.append((i,np.ascontiguousarray(a),raw/np.linalg.norm(raw)))
    def eval(self,x,ids):
        l=(self.paths@x).reshape(128,-1)
        v=x[self.idx]
        grad=np.zeros_like(x)
        val=0.
        for i,a,data in self.ops:
            if i not in ids: continue
            gain=np.exp(beta[i]*l)
            u=a*np.tile(gain,(2,1))
            s=forward(u,v)*valid
            c=np.vdot(s,data)/max(1e-30,np.vdot(s,s).real)
            res=c*s-data
            val+=.5*np.vdot(res,res).real
            h=c*(res.conj()+res.conj().T)
            q=sum((h@g)*g for g in u)
            grad[self.idx]+=.5*q.sum(0).real
            gl=(q.reshape(2,128,-1).sum(0)*(v*beta[i])).real
            grad+=self.paths.T@gl.ravel()
        return val,grad

def optimize(fun,initial,support,steps):
    traceval=[]
    def obj(y):
        x=np.zeros(initial.size)
        x[support.ravel()]=y
        val,g=fun(x)
        traceval.append(val)
        return val,g[support.ravel()]
    fit=minimize(obj,initial[support],jac=True,method='L-BFGS-B',bounds=[(0,1.18)]*support.sum(),
                 options=dict(maxiter=steps,ftol=1e-9,maxls=15))
    result=np.zeros(shape)
    result[support]=fit.x
    print(fit.nit,round(traceval[0],4),round(fit.fun,4),fit.message,flush=True)
    return result,np.array(traceval)

def run(tag,source,A,combined_only=False):
    rf=np.load(source/'rf.npz')
    empty=rf['empty']
    t,snr=reduce_iq(empty,np.load(source/'shadow_rf.npz')['loaded'])
    coarse=first_stage(t,snr)
    initial,support=seed(coarse)
    print(tag,'support',support.sum(),flush=True)
    sc=Scatter(support,empty,rf['lossy'])
    result=dict(coarse=coarse,initial=initial,support=support,world=world)
    for band,ids in [('B',np.arange(12)),('L',np.arange(5)),('H',np.arange(5,12))]:
        if combined_only and band!="B":continue
        target,wt=phase_target(t,snr,ids)
        wt=wt*(A@support.ravel()>0)
        def linear(x):
            residual=A@blur(x)-target
            cost,grad=penalty(x)
            return .5*np.dot(wt,residual**2)+9*cost,blur(A.T@(wt*residual))+9*grad
        phase,hist=optimize(linear,initial,support,60)
        result['phase_'+band]=phase
        result['phase_loss_'+band]=hist
        b=beta[ids,None]
        # Robust fit to the complex channel ratios in addition to the phase slope.
        w=(snr[ids]>10)/(abs(t[ids])**2*.09+1/np.maximum(snr[ids],1)**2+.0001)
        w*=wt[None,:]>0
        def nonlinear(x,use_sc=True):
            z=blur(x)
            path=A@z
            p=np.exp(b*path)
            error=p-t[ids]
            e=w*abs(error)**2
            misfit=.5*np.log1p(e).sum()/len(ids)
            df=((error.conj()*b*p).real*w/(1+e)).mean(0)
            r=path-target
            smooth,g=penalty(x)
            cost=misfit+.005*np.dot(wt,r*r)+.18*smooth
            grad=A.T@(df+.01*wt*r)
            if use_sc:
                s,gs=sc.eval(z,ids)
                cost+=4000*s
                grad+=4000*gs
            return cost,blur(grad)+.18*g
        if band=='B':
            x=phase.ravel().copy()
            d=np.random.default_rng(16).normal(size=len(x))*support.ravel()
            for fun in [linear,nonlinear,lambda v:sc.eval(v,ids)]:
                h=1e-5
                fd=(fun(x+h*d)[0]-fun(x-h*d)[0])/(2*h)
                exact=fun(x)[1]@d
                print('gradient',fd,exact,flush=True)
                assert np.isclose(fd,exact,rtol=3e-4,atol=1e-7)
            result['direct'],_=optimize(lambda x:nonlinear(x,False),phase,support,32)
        result['joint_'+band],result['joint_loss_'+band]=optimize(nonlinear,phase,support,32)
        np.savez_compressed(dest/(tag+'.npz'),**result)
if __name__=='__main__':
    A=trace(start,end)
    for tag,source in [('arm',out),('control',dest/'null')]:
        run(tag,source,A)
