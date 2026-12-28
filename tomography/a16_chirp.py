"""Fresh 65-tone transfer functions for TX 48 and 52, both ports, both bands."""
import numpy as np
from .a16_bones import dest, nodes, fields, materials, C_MM_GHZ,off
from .a16_arm import grid,phantom,rho,paths
from .a16_arm_shadow import rays
folder=dest/'sweep'
folder.mkdir(exist_ok=True)
tx=np.array([48,52])
ports=np.r_[tx,tx+128]
def field_matrix(g,r,k):
    return (g*np.exp(1j*np.float32(k)*r)[None,:,:,None]).transpose(3,0,1,2).reshape(3,256,-1)

def generate():
    pts=grid(4,17,32).reshape(-1,3)+[.8,.4,.7]
    lab=phantom(pts)
    pts,lab=pts[lab>0],lab[lab>0]
    leg=paths(pts)
    line=np.zeros((128,128,4))
    line[off]=rays()[0]
    line=line[tx]
    x=np.arange(-145,146,5)
    X,Y=np.meshgrid(x,x)
    plane=np.c_[X.ravel(),Y.ravel(),np.full(X.size,nodes[48,2])]
    delta=plane[None]-nodes[tx,None]
    dist=np.linalg.norm(delta,axis=2)
    lengths=np.zeros((2,len(plane),4))
    for j in range(2):
        sample=nodes[tx[j]]+delta[j,:,None]*((np.arange(160)+.5)/160)[None,:,None]
        lab2=phantom(sample.reshape(-1,3)).reshape(len(plane),160)
        for t in range(4):lengths[j,:,t]=(lab2==t+1).mean(1)*dist[j]
    for b,(lo,hi) in enumerate([(2.4,2.48),(5.725,5.875)]):
        freq=np.linspace(lo,hi,65)
        r,g=fields(pts,b)
        _,mapg=fields(plane,b)
        rd,h=fields(nodes[None],b,True)
        static=np.block([[np.sum(h[i]*h[j].transpose(1,0,2),axis=-1)*rd
                          for j in range(2)] for i in range(2)])*np.tile(off,(2,2))
        outputs=[]
        # Calibrate the arbitrary synthetic scatter scale to the old center-tone
        # on the selected links, then keep it fixed across the sweep.
        from .a16_arm import out
        prev=np.load(out/'rf.npz')['clean_lossy'][8 if b else 2,ports]
        for num,f in enumerate(freq):
            k=2*np.pi*f/C_MM_GHZ
            e,s=materials[b].T
            eps=e+1j*s/(2*np.pi*f*1e9*8.854e-12)
            extra=(np.sqrt(eps[1:])-1).astype('F')
            path=np.einsum('t,tij->ij',extra,leg)
            a=field_matrix(g,r,k)
            a.reshape(3,2,128,-1)[:]*=np.exp(1j*np.float32(k)*path)
            contrast=((eps[lab]-1)/(eps[3]-1)).astype('F')
            scat=sum((m[ports]*contrast)@m.T for m in a)*np.tile(off[tx],(2,2))
            if num==32:
                gain=np.linalg.norm(prev)/np.linalg.norm(scat)
                print(b,'center reproduction error',np.linalg.norm(scat*gain-prev)/np.linalg.norm(prev))
                assert np.linalg.norm(scat*gain-prev)/np.linalg.norm(prev)<.002
            direct=static[ports]*np.tile(np.exp(1j*k*rd[tx]),(2,2))
            through=direct*np.tile(np.exp(1j*k*(line@extra)),(2,2))
            # Map of incident vector field, before local re-radiation.
            wave=mapg[0,tx]*np.exp(1j*k*(dist+lengths@extra))[...,None]
            outputs.append((direct,through,scat,wave))
            del a
        d,h,s,m=[np.array(group,dtype='F') for group in zip(*outputs)]
        np.savez_compressed(folder/f'band{b}.npz',empty=d,through=h,scatter=s*gain,plane=m,
                            tx=tx,f_GHz=freq,x_mm=x,z_mm=nodes[48,2])
        del g,r
if __name__=='__main__':generate()
