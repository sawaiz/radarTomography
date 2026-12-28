"""A16 synthetic forearm, run from root with python -m tomography.a16_arm."""
from pathlib import Path
import json
import numpy as np
from scipy.ndimage import map_coordinates
from .run_a16_3d_interlayer import build_nodes_16x8, R_PCB, ROW_PITCH, C_MM_GHZ
from .body import TISSUE_PROPERTIES

root = Path(__file__).resolve().parents[1]
out = root/'results/tomography/a16_arm'
out.mkdir(parents=True,exist_ok=True)
nodes,rows = build_nodes_16x8()
gap = abs(rows[:,None]-rows)
off = ~np.eye(128,dtype=bool)
assert [int(((gap==d)&off).sum()) for d in range(8)] == [1920,3584,3072,2560,2048,1536,1024,512]
normal = -nodes.copy()/R_PCB
normal[:,2]=0
axes = np.stack([np.cross([0.,0.,1.],normal),np.tile([0,0,1.],(128,1))])
freqs = np.r_[np.linspace(2.4,2.48,5),np.linspace(5.725,5.875,7)]
# Low-band tissue table from body.py, high-band skin/fat/muscle from PIER C 127 Table 2.
# High-band cortical bone is deliberately just a sensitivity assumption.
materials = np.array([[TISSUE_PROPERTIES[n] for n in ['air','skin','fat','muscle','bone_cortical']],
                      [(1,0),(35.114,3.717),(4.9549,.29313),(48.485,4.9615),(10,1.1)]])
# Generic weak scattering density for the optimistic control and scoring.
rho=np.array([0,.72,.18,1.,.21])
def phantom(p):
    x,y,z=p.T
    x=x-5-.055*z
    y=y+4-4*np.sin(z/65)
    a=.42+.003*z
    u=x*np.cos(a)+y*np.sin(a)
    v=-x*np.sin(a)+y*np.cos(a)
    w=39+.062*z+3*np.cos(z/55)
    h=32+.052*z
    d=(1-np.hypot(u/w,v/h))*h
    label=np.select([d<0,d<2,d<7],[0,1,2],default=3)
    bone=(np.hypot(u+13+.014*z,v-3)<7.8)|(np.hypot(u-14,v+4-.024*z)<8.6)
    label[bone & (label==3)]=4
    label[abs(z)>125]=0
    return label

def grid(step,xy,z):
    return np.stack(np.meshgrid(*[np.arange(-n,n+1)*step for n in [xy,xy,z]],indexing='ij'),axis=-1)

def paths(pts):
    # Straight-ray path lengths by material. Sample a 2 mm label volume.
    m=phantom(grid(2,34,65).reshape(-1,3)).reshape(69,69,131)
    lengths=np.zeros((4,len(nodes),len(pts)),np.float32)
    for i,n in enumerate(nodes):
        delta=n-pts
        r=np.linalg.norm(delta,axis=1)
        # Exact ray exit from a bounding cylinder, then midpoint quadrature.
        v=delta/r[:,None]
        b=(v[:,:2]*pts[:,:2]).sum(1)
        a=(v[:,:2]**2).sum(1)
        end=(np.sqrt(b*b+a*(65**2-(pts[:,:2]**2).sum(1)))-b)/a
        end=np.minimum(end,(125*np.sign(v[:,2])-pts[:,2])/np.where(v[:,2]==0,1e-10,v[:,2]))
        end[v[:,2]==0]=r[v[:,2]==0]
        xyz=pts[:,None,:]+(v*end[:,None])[:,None,:]*((np.arange(48)+.5)/48)[None,:,None]
        labels=map_coordinates(m,(xyz/2+[34,34,65]).transpose(2,0,1),order=0)
        for t in range(4):
            lengths[t,i]=(labels==t+1).mean(1)*end
    return lengths

def fields(pts,band,paired=False):
    # Project local feed axes transverse to each path. Use the existing H
    # pattern magnitude and a rotated proxy for V. Angles in the tile frame.
    delta=(pts-nodes[:,None] if paired else pts[None]-nodes[:,None]).astype('f')
    r=np.linalg.norm(delta,axis=-1)
    if paired: np.fill_diagonal(r,1)
    v=delta/r[...,None]
    x,y=np.einsum('ijc,kic->kij',v,axes.astype('f'))
    z=np.einsum('ijc,ic->ij',v,normal.astype('f'))
    t=np.degrees(np.arccos(z.clip(-1,1)))/3
    p=np.degrees(np.arctan2(y,x))/3
    pattern=np.loadtxt(root/'results/a16_pattern'/('high.csv' if band else 'low.csv'),
                       delimiter=',',skiprows=1,usecols=2).reshape(61,121)
    g=[]
    for j,dot in enumerate([x,y]):
        amp=10**(map_coordinates(pattern,[t,(p-30*j)%120],order=1)/20)
        pol=axes[j,:,None,:].astype('f')-dot[...,None]*v
        pol/=np.maximum(np.linalg.norm(pol,axis=-1,keepdims=True),1e-6)
        g.append((amp/r)[...,None].astype('f')*pol)
    return r,np.array(g,dtype='f')

def forward(a,x):
    return sum((g*x)@g.T for g in a)

def adj(a,y):
    return sum(((y@g)*g).sum(0) for g in a).conj()

def create():
    rng=np.random.default_rng(814)
    fine=grid(4,17,32).reshape(-1,3)+[.8,.4,.7]
    lab=phantom(fine)
    fine,lab=fine[lab>0],lab[lab>0]
    print('Integration points',len(lab),flush=True)
    lengths=paths(fine)
    print('Computed tissue lengths',flush=True)
    # First axis is transmit port, second receive. Port order H0..127,V0..127.
    valid=np.tile(off,(2,2))
    blocks=[]
    for band in [0,1]:
        r,g=fields(fine,band)
        rd,h=fields(nodes[None],band,True)
        direct=np.block([[np.sum(h[i]*h[j].transpose(1,0,2),axis=-1)*rd
                          for j in range(2)] for i in range(2)])*valid
        for f in freqs[(freqs>4)==band]:
            k=2*np.pi*f/C_MM_GHZ
            e,s=materials[band].T
            eps=e+1j*s/(2*np.pi*f*1e9*8.854e-12)
            extra=np.einsum('t,tij->ij',(np.sqrt(eps[1:])-1).astype('F'),lengths)
            phase=np.exp(1j*np.float32(k)*r)
            a=np.ascontiguousarray((g*phase[None,:,:,None]).transpose(3,0,1,2).reshape(3,256,-1))
            weak=forward(a,rho[lab].astype('f'))*valid
            loss=np.exp(1j*np.float32(k)*extra)
            a.reshape(3,2,128,-1)[:]*=loss
            contrast=((eps-1)/(eps[3]-1)).astype('F')
            tissue=forward(a,contrast[lab])*valid
            # Hold paths fixed to isolate the contribution of the bone voxels.
            bone=forward(a,((lab==4)*(contrast[4]-1)).astype('F'))*valid
            d=direct*np.tile(np.exp(1j*np.float32(k)*rd),(2,2))
            rms=lambda x: np.mean(abs(x[valid])**2)**.5
            # Fix control scatter at -30 dB relative to empty for each tone.
            gain=10**(-30/20)*rms(d)/rms(weak)
            def drift():
                return (1+.005*rng.normal(size=256))*np.exp(1j*np.deg2rad(.5)*rng.normal(size=256))
            cal=drift()[:,None]*drift()[None,:]
            noise=(rng.normal(size=d.shape)+1j*rng.normal(size=d.shape))*rms(weak)*gain*.1/np.sqrt(2)*valid
            # Same receiver floor and drift for control and stress.
            loaded=[((d+gain*y)*cal+noise).astype('F') for y in (weak,tissue)]
            blocks.append(np.stack([d,*loaded,gain*weak,gain*tissue,gain*bone,noise],axis=0).astype('F'))
            print(f,'GHz',20*np.log10(rms(gain*tissue)/rms(d)),flush=True)
            del a
        del g,r
    np.savez(out/'rf.npz',f_GHz=freqs,nodes_mm=nodes,rows=rows,**dict(zip(
        ['empty','control','lossy','clean_control','clean_lossy','bone_delta','noise'],np.stack(blocks,1))))
if __name__=='__main__':
    create()
