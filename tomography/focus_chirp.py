"""3-D multiple scattering with simultaneous opposed chirps, phase and amplitude steering."""
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.optimize import minimize
from scipy.ndimage import gaussian_filter
from scipy.spatial.distance import cdist
from .focus_wave import (model,propagate,variant_scene,eps,pattern,folder,C_MM_GHZ,F)
from .a16_bones import world

tones=np.linspace(2.40,2.48,5)
def design():
    # 2 us complex baseband, 1 ns sampling. Five cardinal splines per chirp.
    t=np.arange(2001)
    u=t/2000
    a=CubicSpline(np.linspace(0,1,5),np.eye(5))(u)
    phase=2*np.pi*.08*(t*t/4000-t/2)
    plus=a*np.exp(-1j*phase[:,None])
    minus=a[::-1]*np.exp(1j*phase[:,None])
    return np.hstack([plus,minus])/np.sqrt(2)
def weights(P,U,n,mode):
    # Every shot assigns half the devices to RX, two quarters to TX.
    targets=np.array([(x,y,0) for x in range(-24,25,8) for y in range(-24,25,8)])
    loc=cdist(targets,P).argmin(1)
    W=np.zeros((2,n,n),'F')
    for i in range(n):
        bank=np.arange(i%2,n,2)
        for j in range(2):
            subset=bank[j::2]
            a=U[loc[(i//2)%len(loc)],subset]
            w=np.exp(-1j*np.angle(a)) if mode=='phase' else a.conj()
            W[j,i,subset]=w/np.linalg.norm(w)
    return W

def run(key,null,variant=""):
    tag=key+('_null' if null else '')+variant
    old=np.load(folder/f'wave_{tag}.npz')
    initial=old['start']
    n=len(old['S'])
    rng=np.random.default_rng(814)
    eye=np.eye(n,dtype='F')
    def drift():
        return (1+.005*rng.normal(size=n))*np.exp(1j*np.deg2rad(.5)*rng.normal(size=n))
    cal=(drift()[:,None]*drift()[None]).astype('F')
    samples=[]
    outputs={}
    for f in tones:
        v,seed,use,P,G,K=model(key,null,f,variant)
        if f==F:
            p,u,S=old['truth_points'],old['actual'],old['S']
        else:p,u,S=variant_scene(key,null,f,variant)
        contrast=np.complex64(eps(f)[3]-1)
        estimate,_=propagate(K,G,initial[use].astype('f')*contrast,5,f)
        dist,h=pattern(v['nodes'],v['nodes'][None],False,True)
        D=(h[1]*h[1].transpose(1,0,2)).sum(2)*dist*np.exp(2j*np.pi*f*dist/C_MM_GHZ)/(4*np.pi)
        np.fill_diagonal(D,0)
        data=cal*(D+S)-D
        samples.append((G,K,contrast,contrast*(2*np.pi*f/C_MM_GHZ)**2*125,data))
        if f==F:
            W1=weights(P,estimate,n,'phase')
            W2=weights(P,estimate,n,'adaptive')
        for mode in ('phase','adaptive'):
            weights_f=weights(P,estimate,n,mode)
            # Field at each actual point for the center raster spot.
            focus=weights_f[:,48,:]
            outputs[mode+str(len(samples))]=(u@focus.T).astype('F')
    B=design()
    gram=(B.conj().T@B)/len(B)
    # Sufficient statistics for the two coded channels with white receiver noise.
    # Per acquisition fixed total energy. Five sequential tones split dwell equally.
    sigma=np.linalg.norm(D)/n*.0031623*np.sqrt(n/128)
    def noise(m):
        return ((rng.normal(size=(m,n,n))+1j*rng.normal(size=(m,n,n)))*sigma/np.sqrt(2)).astype('F')
    seq_noise=noise(5)*np.sqrt(5)
    mixed_noise=(np.linalg.cholesky(np.linalg.inv(gram))@noise(10).reshape(10,-1)).reshape(10,n,n).astype('F')
    scale=1/np.linalg.norm(samples[2][-1])**2
    for mode in ('sweep','phase','adaptive'):
        W=eye[None] if mode=='sweep' else (W1 if mode=='phase' else W2)
        mask=(abs(W).sum(0)==0)
        assert np.allclose((abs(W)**2).sum(2),1)
        # Fixed steering across each sweep avoids position-dependent clock offsets.
        y=np.stack([w@s[-1] for w in W for s in samples])
        y=(y+(seq_noise if mode=='sweep' else mixed_noise))*mask
        def obj(x):
            x=x.astype('f')
            pred=[];us=[]
            for freq,(G,K,c,fac,_) in zip(tones,samples):
                U,Q=propagate(K,G,c*x,5,freq)
                us.append(U)
                pred.append(Q)
            r=(np.stack([w@q for w in W for q in pred])-y)*mask
            a=r/5 if mode=='sweep' else (gram.astype('F')@r.reshape(10,-1)).reshape(r.shape)
            cost=.5*scale*np.vdot(r,a).real
            grad=np.zeros(len(x))
            for i,U in enumerate(us):
                adj=sum(w.T@a[j*5+i].conj() for j,w in enumerate(W))
                grad+=scale*(samples[i][3]*((U@adj)*U).sum(1)).real
            z=np.zeros(seed.shape);z[use]=x
            reg=z-gaussian_filter(z,(.8,.8,.5))
            weight=.1/len(x)
            return cost+.5*weight*(z*reg).sum(),grad+weight*reg[use]
        if mode=='adaptive' and not null:
            x=initial[use];d=np.random.default_rng(91).normal(size=len(x));step=.0003
            fd=(obj(x+step*d)[0]-obj(x-step*d)[0])/(2*step)
            actual=obj(x)[1]@d
            print('gradient',fd,actual,flush=True)
            assert np.isclose(fd,actual,rtol=.03,atol=.0002)
        fit=minimize(obj,initial[use],method='L-BFGS-B',bounds=[(0,1.15)]*len(P),jac=True,
                     options=dict(maxiter=14,ftol=1e-8))
        z=np.zeros(seed.shape);z[use]=fit.x
        print(tag,mode,fit.nit,fit.fun,flush=True)
        outputs[mode]=z
    np.savez_compressed(folder/('chirp_'+tag+'.npz'),**outputs,points=p,targets=P,condition=np.linalg.cond(B),tones=tones)
if __name__=='__main__':
    for null in [False,True]:
        for key in ['16','wide']:run(key,null)
