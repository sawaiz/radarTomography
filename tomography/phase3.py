"""Reciprocal probe, complex conjugate retransmission, vector field and differential return."""
from phase_ring import *
import ctypes as c,time,sys
lib=c.CDLL(str((tmp/'yee.dylib').resolve()))
lib.run.restype=None
def ptr(a):return c.c_void_p(a.ctypes.data)
def geometry(dx,full=False):
    if full:return ring.nodes[np.arange(2048)%4==0]
    rows=np.array([0,4,9,13,18,22,27,31])
    ports=np.vstack([ring.nodes[64*j:64*j+64] for j in rows])
    return ports
def model(f,dx,pad=10,full=False):
    bound=np.ceil(np.array([705,705,940])/dx).astype(int)+pad
    dims=2*bound+1
    x,y,z=[np.arange(-n,n+1)*dx for n in bound]
    X,Y=np.meshgrid(x,y)
    eps=database()[f]
    labs=np.stack([body(X,Y,h) for h in z])
    # volume-average dielectric properties over subcells near interfaces
    mat=np.zeros(labs.shape,dtype='F')
    for k,h in enumerate(z):
        if abs(h)>910:mat[k]=1;continue
        region=np.s_[bound[1]-int(190/dx):bound[1]+int(190/dx)+1,bound[0]-int(535/dx):bound[0]+int(535/dx)+1]
        mat[k]=1
        q=np.zeros_like(X[region],complex)
        for u in (-.25,.25):
            for v in (-.25,.25):
                for w in (-.25,.25):
                    q+=eps[body(X[region]+dx*u,Y[region]+dx*v,h+dx*w)]
        mat[k][region]=q/8
    ports=geometry(dx,full)
    target=np.array([80,10,levels[22]])
    def idx(xyz):
        return np.ravel_multi_index(tuple((np.rint(xyz/dx).astype(int)+bound).T[::-1]),dims[::-1]).astype('i')
    ids=idx(ports);target_id=int(idx(target))
    assert len(np.unique(ids))==512
    coords=lambda ids:(np.stack(np.unravel_index(ids,dims[::-1]),1)[:,::-1]-bound)*dx
    # Diagnostic field volume covers central torso and arms at chest height.
    zz,yy,xx=np.meshgrid(z[abs(z-levels[22])<=235],y[abs(y)<=182],x[abs(x)<=525],indexing='ij')
    obs=idx(np.c_[xx.ravel(),yy.ravel(),zz.ravel()])
    p=coords(obs)
    center=coords([target_id])[0]
    return dims,mat,labs,ids,target_id,coords(ids),obs,p,center,zz.shape
def run(f,dx,methods,pad=10,full=False):
    start=time.time()
    dims,mat,labs,ports,target,pos,obs,p,center,shape=model(f,dx,pad,full)
    print('grid',dims,center,labs.flat[target],shape,flush=True)
    C=.56
    dt=C*dx/299.792458
    nt=int(np.ceil((23+1.8/f)/dt))
    t=dt*np.arange(nt)
    omega=2*np.pi*f
    ft=np.exp(-1j*omega*t)
    arg=omega*t-5.5
    pulses=np.stack([(1-arg*arg)*np.exp(-arg**2/2),-arg*np.exp(-arg**2/2)])
    # Normalize basis pulses to yield unit real and imaginary Fourier coefficients.
    F=pulses@ft
    pulses=np.linalg.solve(np.stack([F.real,F.imag],1),pulses)
    weight=np.stack([ft.real,ft.imag],1).astype('f')
    def shot(src,w,change=False,save=False):
        medium=mat
        if change:
            medium=mat.copy()
            sub=obs[(np.linalg.norm(p-center,axis=1)<=16)&(labs.ravel()[obs]==66)]
            medium.ravel()[sub]=database()[f][74]
        loss=omega*medium.imag*dt*.5
        a=np.ascontiguousarray((medium.real-loss)/(medium.real+loss),dtype='f')
        b=np.ascontiguousarray(C/(medium.real+loss),dtype='f')
        src=np.asarray(src,dtype='i').copy(order='C')
        pulse=(np.outer(pulses[0],w.real)+np.outer(pulses[1],w.imag)).astype('f')
        rx=np.r_[ports,target].astype('i')
        trace=np.zeros((nt,len(rx)),'f')
        field=np.zeros((3,2,len(obs)),'f')
        lib.run(*map(int,dims),pad,c.c_float(C),nt,ptr(a),ptr(b),len(src),ptr(src),ptr(pulse),len(rx),ptr(rx),ptr(trace),len(obs) if save else 0,ptr(obs),ptr(weight),ptr(field))
        assert np.isfinite(trace).all() and np.isfinite(field).all()
        print('elapsed',round(time.time()-start,1),'tail',np.round(20*np.log10(np.linalg.norm(trace[-60:,:-1])/np.linalg.norm(trace[:,:-1])),2),flush=True)
        return ft@trace,3*(field[:,0]+1j*field[:,1])
    tag=f'{f}_{dx}_{pad}'+('_full' if full else '')
    path=tmp/f'probe_{tag}.npy'
    if path.exists():h=np.load(path)
    else:
        h=shot([target],np.ones(1))[0][:-1]
        np.save(path,h)
    for count,method in methods:
        file=out/f'maxwell_{tag}_{count}_{method}.npz'
        if file.exists():continue
        ids=np.arange(0,512,512//count);g=h[ids]
        chosen=ids
        if method=='split':
            chosen=ids[::2];g=h[chosen]
        w=unit(g.conj())
        if method in ('return','noisy','blank'):
            chosen=ids[1::2]
            g=h[chosen]
            incident=np.load(out/f'maxwell_{tag}_{count}_split.npz')['rx'][chosen]
            scattered=np.load(out/f'delta_{tag}_{count}.npy')[chosen]
            rng=np.random.default_rng(642)
            error=incident*((1+.001*rng.normal(size=len(g)))*np.exp(1j*np.deg2rad(.1)*rng.normal(size=len(g)))-1)
            w=unit((scattered if method=='return' else error if method=='blank' else error+scattered).conj())
        if method=='nulls':
            # Soft nulls at axial offsets, and at the largest competing z-field peak.
            pc=np.load(out/f'maxwell_{tag}_{count}_pc.npz')
            cut=(labs.ravel()[obs]!=5)&(abs(p[:,0])<200)&(np.linalg.norm(p-center,axis=1)>65)
            peak=obs[(cut*abs(pc['field'][2])).argmax()]
            offset=int(dims[0]*dims[1]*round(100/dx))
            B=[]
            for sid in [target-offset,target+offset,peak]:
                fn=tmp/f'null_{tag}_{sid}.npy'
                if not fn.exists():np.save(fn,shot([sid],np.ones(1))[0][:-1])
                B.append(unit(np.load(fn)[ids]))
            B=np.array(B)
            w=unit(w-B.conj().T@np.linalg.solve(B@B.conj().T+.025*np.eye(len(B)),B@w))
        if method=='phase':w=unit(np.exp(-1j*np.angle(g)))
        if method=='air':
            d=np.linalg.norm(pos[ids]-center,axis=1);w=unit(np.exp(1j*omega*d/299.792458)/d)
        if method=='tracked':
            w*=np.exp(1j*np.deg2rad(np.random.default_rng(342).normal(size=len(w))*10))
        r,field=shot(ports[chosen],w,save=True)
        err=abs(r[-1]-g@w)/np.linalg.norm(g)
        print(count,method,'reciprocity',err,'gain vs max',20*np.log10(abs(r[-1])/np.linalg.norm(g)),flush=True)
        np.savez_compressed(file,field=field,shape=shape,p=p,labels=labs.ravel()[obs],center=center,
           transfer=h,tx=chosen,ports=pos,w=w,rx=r,reciprocity=err)
        if method=='split':
            rr,_=shot(ports[chosen],w,True)
            np.save(out/f'delta_{tag}_{count}.npy',rr-r)
if __name__=='__main__':
    f,dx=map(float,sys.argv[1:3])
    run(f,dx,[(int(s.split('-')[0]),s.split('-')[1]) for s in sys.argv[3:]],full=bool(__import__("os").getenv("RING_FULL")))
