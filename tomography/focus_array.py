"""Common A16/A32 comparison. Run as python -m tomography.focus_array."""
from . import a16_bones as old
from .a16_arm import fields,phantom,materials,C_MM_GHZ,freqs,ROW_PITCH,R_PCB
from .a16_bones import world,shape,seed,phase_target,trace,blur,penalty,optimize,beta
from .a16_bone_report import metrics
import numpy as np
from scipy import sparse
import csv
folder=old.out.parent/'focus32'
folder.mkdir(exist_ok=True)
layouts={'16':(16,R_PCB),'dense':(32,R_PCB),'wide':(32,64.4/(2*np.sin(np.pi/32))+16.37)}
def positions(key):
    n,r=layouts[key]
    i=np.arange(8*n)
    a=2*np.pi/n*(i%n+.5*((i//n)%2))
    return np.c_[r*np.cos(a),r*np.sin(a),(i//n-3.5)*ROW_PITCH]

def pattern(nodes,p,b,paired=False):
    from . import a16_arm as lib
    normal=-nodes.copy()
    normal[:,2]=0
    normal/=np.linalg.norm(normal,axis=1)[:,None]
    axes=np.stack([np.cross([0,0,1.],normal),np.tile([0.,0.,1.],(len(nodes),1))])
    from types import FunctionType
    return FunctionType(fields.__code__,dict(vars(lib),nodes=nodes,axes=axes,normal=normal))(p,b,paired)

def tissue(p,rotate=False):
    if not rotate:return phantom(p)
    # Rotate only the two inclusions about the arm centerline.
    x,y,z=p.T
    cx,cy=5+.055*z,-4+4*np.sin(z/65)
    a=.42+.003*z
    u=(x-cx)*np.cos(a)+(y-cy)*np.sin(a)
    v=-(x-cx)*np.sin(a)+(y-cy)*np.cos(a)
    bone=(np.hypot(v+13+.014*z,-u-3)<7.8)|(np.hypot(v-14,-u+4-.024*z)<8.6)
    labels=phantom(p)
    labels[labels==4]=3
    labels[(labels==3)&bone]=4
    return labels

def lengths(start,end,rotate=False):
    delta=end-start
    dist=np.linalg.norm(delta,axis=1)
    u=delta/dist[:,None]
    a=np.cross(u,[0,0,1.])
    a[np.linalg.norm(a,axis=1)<1e-8]=[1,0,0]
    a/=np.linalg.norm(a,axis=1)[:,None]
    b=np.cross(u,a)
    total=np.zeros((len(u),4))
    n=224
    for i in range(0,len(u),512):
        sl=slice(i,i+512)
        p=start[sl,None]+delta[sl,None]*((np.arange(n)+.5)/n)[None,:,None]
        for offset in (0,a[sl,None]*6,-a[sl,None]*6,b[sl,None]*6,-b[sl,None]*6):
            lab=tissue((p+offset).reshape(-1,3),rotate).reshape(len(p),n)
            for k in range(4):total[sl,k]+=(lab==k+1).mean(1)*dist[sl]/5
    return total

def data(nodes,ij,l,null):
    # Project four reciprocal dual-pol links. Use the same receiver floor at all radii.
    i,j=ij
    if null:
        l=l.copy()
        l[:,2]+=l[:,3]
        l[:,3]=0
    rng=np.random.default_rng(814)
    ts=[];sn=[]
    for b in (0,1):
        dist,h=pattern(nodes,nodes[None],b,True)
        d=np.stack([(h[p,i,j]*h[q,j,i]).sum(1)*dist[i,j] for p in (0,1) for q in (0,1)])
        d=np.r_[d,d]
        power=(d*d).sum(0)
        floor=np.linalg.norm(np.load(old.out/'rf.npz')['empty'][8 if b else 2])/np.sqrt(old.valid.sum())*10**(-50/20)
        # Twice as many TX slots in a fixed sweep => half dwell per port.
        floor*=np.sqrt(len(nodes)/128)
        e,s=materials[b,1:].T
        for f in freqs[(freqs>4)==b]:
            idx=np.sqrt(e+1j*s/(2*np.pi*f*1e9*8.854e-12))
            ratio=np.exp(2j*np.pi*f/C_MM_GHZ*(l@(idx-1)))
            def err():
                return (1+.005*rng.normal(size=(2,len(nodes))))*np.exp(1j*np.deg2rad(.5)*rng.normal(size=(2,len(nodes))))
            tx,rx=err(),err()
            drift=np.stack([tx[p,u]*rx[q,v] for u,v in ((i,j),(j,i)) for p in (0,1) for q in (0,1)])
            noise=(rng.normal(size=d.shape)+1j*rng.normal(size=d.shape))*floor/np.sqrt(2)
            y=ratio*d*drift+noise
            ts.append((y*d).sum(0)/(power+1e-25))
            sn.append(np.sqrt(power)/floor)
    return np.array(ts),np.array(sn)

def compare(key,rotate=False):
    nodes=positions(key)
    ij=np.triu_indices(len(nodes),1)
    start,end=nodes[ij[0]],nodes[ij[1]]
    print(key,len(start),flush=True)
    l=lengths(start,end,rotate)
    A=trace(start,end)
    from types import FunctionType
    coarse=FunctionType(old.coarse_matrix.__code__,dict(vars(old),start=start,end=end))()
    first=FunctionType(old.first_stage.__code__,dict(vars(old),coarse_matrix=lambda:coarse))
    for null in ([False] if rotate else [False,True]):
        t,snr=data(nodes,ij,l,null)
        init,support=seed(first(t,snr))
        result=dict(initial=init,support=support,nodes=nodes,t=t.astype('F'),snr=snr.astype('f'))
        for band,ids in [('B',np.arange(12)),('L',np.arange(5)),('H',np.arange(5,12))]:
            target,wt=phase_target(t,snr,ids)
            wt*=A@support.ravel()>0
            wt*=8128/len(start)
            def linear(x):
                r=A@blur(x)-target
                cost,g=penalty(x)
                return .5*np.dot(wt,r*r)+9*cost,blur(A.T@(wt*r))+9*g
            phase,_=optimize(linear,init,support,60)
            result[band]=phase
            print(key,null,band,metrics(key,phase,init,null),flush=True)
        np.savez_compressed(folder/(key+('_rot' if rotate else '_null' if null else '')+'.npz'),**result)
if __name__=='__main__':
    for key in layouts:compare(key)
