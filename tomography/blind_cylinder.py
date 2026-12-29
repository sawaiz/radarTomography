"""A19 full-body envelope. Transmission and reflection share one complex acquisition."""
from blind3d import *
from scipy import sparse
from scipy.ndimage import map_coordinates
radius=.6726065231564948
height=1.7289331161152534
cx=np.arange(-20,21)*.03;cy=np.arange(-33,34)*.03;cz=np.arange(-17,18)*.03
shape=(len(cz),len(cy),len(cx))
points=grid(cz,cy,cx)
def cylinder():
    i=np.arange(100)
    row=np.rint(31*i/99);slot=np.rint((64*i*.38196601125)%64)%64
    angle=2*np.pi*(slot+.5*(row%2))/64
    return np.c_[radius*np.cos(angle),height*(row/31-.5),radius*np.sin(angle)]
def lines(xy):
    i,j=np.triu_indices(len(xy),1)
    a,b=xy[i],xy[j]
    d=np.linalg.norm(b-a,axis=1)
    t=(np.arange(201)+.5)/201
    q=a[:,None]+t[None,:,None]*(b-a)[:,None]
    idx=np.rint((q-[cx[0],cy[0],cz[0]])/.03).astype(int)
    ok=((idx>=0)&(idx<[len(cx),len(cy),len(cz)])).all(2)
    f=np.ravel_multi_index(idx[ok][:,[2,1,0]].T,shape)
    k=np.nonzero(ok)[0]
    M=sparse.csr_matrix((d[k]/len(t),(k,f)),shape=(len(i),len(points)))
    return i,j,M,q,d
def invert(M,loss):
    # Nonnegative SART with smoothing, treating saturated shadows as capped line integrals.
    row=np.maximum(M.sum(axis=1).A1,.03)
    col=M.sum(axis=0).A1
    u=np.zeros(M.shape[1])
    for _ in range(22):
        u+=.85*(M.T@((loss-M@u)/row))/np.maximum(col,.06)
        u=gaussian_filter(u.clip(0).reshape(shape),.68).ravel()
    return u.reshape(shape)
def inside(p,offset):
    x,y,z=(p-offset).T
    return np.abs(z)<=human.relief(x,y)
def shadows(p,xy,offset):
    # Midpoint samples through a 5 mm rasterized cross-section.
    step=.005
    xx,yy=np.meshgrid(np.arange(-115,116)*step,np.arange(-185,186)*step)
    h=human.relief(xx,yy)
    A=p-offset
    B=xy-offset
    outlen=np.zeros((len(p),len(xy)))
    for j,b in enumerate(B):
        shift=b-A
        d=np.linalg.norm(shift,axis=1)
        t=(np.arange(96)+.5)/96
        # No body material beyond farthest side of bounding box. Sample along each ray.
        pos=A[:,None]+shift[:,None]*t[None,:,None]
        thickness=map_coordinates(h,[pos[:,:,1]/step+185,pos[:,:,0]/step+115],order=1,cval=-1)
        outlen[:,j]=d*(np.abs(pos[:,:,2])<=thickness).mean(1)
    return outlen
def acquire(xy,t,offset,lin):
    i,j,M,q,d=lin
    chord=inside(q.reshape(-1,3),offset).reshape(len(i),-1).mean(1)*d
    length=np.zeros((100,100));length[i,j]=length[j,i]=chord
    rng=np.random.default_rng(4700+t)
    p,b=human.body(180+t)
    p[:,2]-=.08
    # A random half contributes to each face, with the same total diffuse scattering budget.
    p[::2,2]*=-1
    p+=offset
    dist=cdist(p,xy);occ=shadows(p,xy,offset)
    D=cdist(xy,xy)+np.eye(100);off=1-np.eye(100)
    phase=np.exp(1j*np.deg2rad(10*(rng.normal(size=(100,1))+rng.normal(size=(1,100)))))
    drift=(1+.003*rng.normal(size=D.shape))*np.exp(1j*np.deg2rad(.3)*rng.normal(size=D.shape))-1
    noise=10**((-174+50+8-15)/20)*np.sqrt(len(k))
    rx=[];blank=[];oracle=[]
    for w in k:
        g=wave(dist,w)*np.exp((-100-5j*w)*occ).astype('F')
        s=(g.T*(b*(2*np.pi/w)/(4*np.pi)**1.5).astype('F'))@g
        direct=np.exp(-1j*w*D)/(2*w*D)
        residual=.01*.0644/D*np.exp(-1j*w*D)*drift+(rng.normal(size=D.shape)+1j*rng.normal(size=D.shape))*noise
        tx=np.exp((-100-5j*w)*length)
        rx.append((direct*tx+phase*s+residual)*off)
        blank.append(direct)
        oracle.append((phase*s+residual)*off)
    return np.array(rx),np.array(blank),np.array(oracle)
def reconstruct(xy,lin,rx,blank,oracle):
    i,j,M,_,_=lin
    ratio=np.median(abs(rx/blank),axis=0)
    ratio=(ratio+ratio.T)/2
    loss=np.clip(-np.log(ratio[i,j].clip(.001)),0,2.3)
    tx=invert(M,loss)
    # Geometric same-side subset uses local pairs for reflected fields.
    cos=xy[:,[0,2]]@xy[:,[0,2]].T/radius**2
    near=(cos>.5)*(1-np.eye(len(xy)))
    # Blocked links excluded from the reflection estimate using observed transfer.
    reflected=(rx-blank)*(ratio>.7)*(1-np.eye(100))
    iq=np.array([(rx-blank)*near,reflected,oracle],dtype='F')
    p=backproject(points,xy,iq)[:,:,-1].reshape(3,*shape)
    def norm(a):return a/max(np.percentile(a,99.8),1e-30)
    local,refl,ideal=[norm(gaussian_filter(a,.74)) for a in p]
    trans=norm(tx)
    return np.stack([local,refl,trans,.5*refl+.5*trans,ideal])
offsets=np.array([[.018,.012,.037],[-.025,.03,-.083],[0,-.037,.121],[.02,0,-.062],[-.013,.027,.009]])
def go(t):
    xy=cylinder();lin=lines(xy);offset=offsets[t]
    raw=acquire(xy,t,offset,lin)
    rec=reconstruct(xy,lin,*raw)
    np.savez(cache/f'cyl_{t}.npz',power=rec)
    print(t,rec.shape,np.max(rec),flush=True)
if __name__=='__main__':
    xy=cylinder();print('min spacing',pdist(xy).min(),flush=True)
    np.savetxt(out/'cylinder.csv',xy,header='x_m,y_m,z_m',comments='',delimiter=',')
    with ProcessPoolExecutor(max_workers=2) as pool:list(pool.map(go,range(5)))
