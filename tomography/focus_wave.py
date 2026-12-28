"""Finite 3-D slab scalar Lippmann-Schwinger test. Same transmit power per shot."""
import numpy as np
from scipy.spatial.distance import cdist
from scipy.linalg import solve
from scipy.ndimage import map_coordinates,gaussian_filter
from scipy.optimize import minimize
from .focus_array import tissue,folder,layouts,positions,pattern,phantom,materials,C_MM_GHZ
from .a16_bones import world
from .a16_bone_report import diptest
F=2.44
def eps(f):
    er,s=materials[int(f>4)].T
    return er+1j*s/(2*np.pi*f*1e9*8.854e-12)

def lattice(step,n,h):
    return np.mgrid[-n:n+1,-n:n+1,-h:h+1].reshape(3,-1).T*step

def interaction(p,step,f):
    k=2*np.pi*f/C_MM_GHZ
    r=cdist(p,p)
    np.fill_diagonal(r,1.)
    K=(np.exp(1j*k*r)*(k*k*step**3/(4*np.pi*r))).astype('F')
    # Integral over a sphere with the cell volume.
    a=k*step*(3/(4*np.pi))**(1/3)
    np.fill_diagonal(K,np.exp(1j*a)*(1-1j*a)-1)
    return K

def inc(nodes,p,f):
    r,g=pattern(nodes,p,f>4)
    # Scalar V with measured-pattern proxy, reciprocal transmit and receive.
    return (np.linalg.norm(g[1],axis=2)*np.exp(2j*np.pi*f/C_MM_GHZ*r)/(4*np.pi)).T.astype('F')

def propagate(K,G,chi,step,f):
    mat=-K*chi[None,:]
    mat.flat[::len(mat)+1]+=1
    U=solve(mat,G,assume_a='gen',check_finite=False,overwrite_a=True)
    fac=(2*np.pi*f/C_MM_GHZ)**2*step**3
    return U,fac*(G.T@(chi[:,None]*U))

def scene(key,null,f=F,dx=4,h=4,rotate=False):
    p=lattice(dx,int(np.ceil(58/dx)),h)
    lab=tissue(p,rotate)
    if null:lab[lab==4]=3
    p=p[lab>0]
    chi=(eps(f)[lab[lab>0]]-1).astype('F')
    nodes=positions(key)
    K=interaction(p,dx,f)
    G=inc(nodes,p,f)
    U,S=propagate(K,G,chi,dx,f)
    res=np.linalg.norm(U-K@(chi[:,None]*U)-G)/np.linalg.norm(G)
    assert res<.0005
    print(key,'scene',dx,len(p),res,flush=True)
    return p,U,S

def init(key,null,variant=""):
    suffix=('_rot' if variant=='_rot' else '_null' if null else '')
    return dict(np.load(folder/(key+suffix+'.npz')))

def model(key,null,f=F,variant=""):
    v=init(key,null,variant)
    seed=gaussian_filter(v['initial'],(.75,.75,.75))
    use=(seed>.17)&(abs(world[...,2])<=15)
    p=world[use]
    g=inc(v['nodes'],p,f)
    return v,seed,use,p,g,interaction(p,5,f)

def codes(p,U,n,mode):
    # Raster focus over the central 48 x 48 mm. Rotate half-duplex banks.
    W=np.zeros((n,n),'F')
    grid=np.array([(x,y,0) for x in range(-24,25,8) for y in range(-24,25,8)])
    loc=cdist(grid,p).argmin(1)
    for i in range(n):
        bank=np.arange(i%2,n,2)
        a=U[loc[(i//2)%len(grid)],bank]
        if mode=='flat':w=np.ones(len(bank))
        elif mode=='focus':w=np.exp(-1j*np.angle(a))
        elif mode=='adaptive':w=a.conj()
        W[i,bank]=w/np.linalg.norm(w)
    return W

def acquire(W,S,D,drift,noise):
    mask=abs(W)==0
    return (W@((S+D)*drift-D)+noise)*mask

def variant_scene(key,null,f,variant):
    if variant=='_fine':return scene(key,null,f,dx=3.2,h=5)
    return scene(key,null,f,rotate=variant=='_rot')

def main(key,null,variant=""):
    tag=key+('_null' if null else '')+variant
    rng=np.random.default_rng(42)
    v,seed,use,p,G,K=model(key,null,variant=variant)
    n=len(v['nodes'])
    truth,U,S=variant_scene(key,null,F,variant)
    d,h=pattern(v['nodes'],v['nodes'][None],False,True)
    D=(h[1]*h[1].transpose(1,0,2)).sum(2)*d*np.exp(2j*np.pi*F*d/C_MM_GHZ)/(4*np.pi)
    np.fill_diagonal(D,0)
    def err():
        return (1+.005*rng.normal(size=n))*np.exp(1j*np.deg2rad(.5)*rng.normal(size=n))
    drift=(err()[:,None]*err()[None]).astype('F')
    std=np.float32(.0031623*np.linalg.norm(D)/n*np.sqrt(n/128))
    def noise():return (std*(rng.normal(size=D.shape)+1j*rng.normal(size=D.shape))/np.sqrt(2)).astype('F')
    I=np.eye(n,dtype='F')
    seq=acquire(I,S,D,drift,noise())
    extra=noise()
    scale=1/np.linalg.norm(seq)**2
    contrast=np.complex64(eps(F)[3]-1)
    fac=contrast*(2*np.pi*F/C_MM_GHZ)**2*125
    def invert(x0,shots,count):
        def obj(x):
            x=x.astype('f')
            U,pred=propagate(K,G,x*contrast,5,F)
            loss=0.
            adj=np.zeros_like(pred)
            for W,Y in shots:
                # Model residual on receiving devices only.
                e=(W@pred-Y)*(W==0)
                loss+=.5*np.vdot(e,e).real*scale
                adj+=W.T@e.conj()
            grad=(fac*((U@adj)*U).sum(1)).real*scale
            # Neighbor differences in estimated density only, no bone template.
            z=np.zeros(seed.shape)
            z[use]=x
            reg=z-gaussian_filter(z,(.8,.8,.5))
            weight=.10/len(p)
            return loss+.5*weight*(z*reg).sum(),grad+weight*reg[use]
        if count==8 and key=='16' and not null:
            x=x0.astype(float);r=rng.normal(size=x.shape);s=2e-4
            fd=(obj(x+s*r)[0]-obj(x-s*r)[0])/(2*s)
            a=obj(x)[1]@r
            print('wave gradient',fd,a,flush=True)
            assert np.isclose(fd,a,rtol=.035,atol=.001)
        fit=minimize(obj,x0.astype(float),method='L-BFGS-B',jac=True,bounds=[(0,1.15)]*len(p),options={'maxiter':count,'ftol':1e-8})
        z=np.zeros(seed.shape);z[use]=fit.x
        print(tag,fit.nit,fit.fun,flush=True)
        return z
    start=invert(seed[use],[(I,seq)],8)
    est,_=propagate(K,G,start[use].astype('f')*contrast,5,F)
    result=dict(start=start,seed=seed,points=p,truth_points=truth,actual=U,estimate=est,S=S)
    for mode in ('repeat','flat','focus','adaptive'):
        W=I if mode=='repeat' else codes(p,est,n,mode)
        assert np.allclose((abs(W)**2).sum(1),1)
        Y=acquire(W,S,D,drift,extra)
        result[mode]=invert(start[use],[(I,seq),(W,Y)],14)
        result['W_'+mode]=W
        result['IQ_'+mode]=Y
    np.savez_compressed(folder/('wave_'+tag+'.npz'),**result)
if __name__=='__main__':
    for null in [False,True]:
        for key in layouts:main(key,null)
