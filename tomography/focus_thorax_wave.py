"""Independent scalar two-dimensional Helmholtz check of chest shielding."""
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import splu
from scipy.special import hankel1
from scipy.spatial.distance import cdist
from scipy.ndimage import map_coordinates
from .focus_torso import out,anatomy,database,nodes,C_MM_GHZ,freqs
from .focus_limits import write

def gridder(half,dx,k):
    n=int(np.ceil(half/dx))
    margin=int(np.ceil(45/dx))
    coord=np.arange(-n-margin,n+margin+1)*dx
    def stretch(q):
        return 1+1j*(15/(45*k))*np.clip((abs(q)-half)/45,0,1)**2
    m=len(coord)
    d=sparse.diags([-np.ones(m),np.ones(m)],[0,1],shape=(m-1,m),format='csr')/dx
    return coord,-d.T@sparse.diags(1/stretch(coord[:-1]+dx/2))@d,sparse.diags(stretch(coord))
def solve(f,eps,dx,control=False):
    k=f*2*np.pi/C_MM_GHZ
    x,Lx,Sx=gridder(177,dx,k)
    y,Ly,Sy=gridder(127,dx,k)
    X,Y=np.meshgrid(x,y,indexing='ij')
    tissue=anatomy(X,Y,0)
    if control:tissue[tissue>=3]=3
    mask=tissue>0
    q=eps[tissue]-1
    L=sparse.kron(Lx,Sy)+sparse.kron(Sx,Ly)+k*k*(sparse.kron(Sx,Sy)+sparse.diags(q.ravel()))
    p=np.c_[X[mask],Y[mask]]
    ports=nodes[:32,:2]
    g=.25j*hankel1(0,k*cdist(p,ports))
    rhs=np.zeros((X.size,32),complex)
    rhs[mask.ravel()]=-k*k*q[mask,None]*g
    op=splu(L.tocsc(),permc_spec='MMD_AT_PLUS_A')
    scatter=np.column_stack([op.solve(rhs[:,i]) for i in range(32)])
    resid=np.linalg.norm(L@scatter-rhs)/np.linalg.norm(rhs)
    print(f,dx,X.shape,resid,flush=True)
    assert resid<1e-6
    U=g+scatter[mask.ravel()]
    S=(k*dx)**2*g.T@(q[mask,None]*U)
    assert np.linalg.norm(S-S.T)/np.linalg.norm(S)<1e-5
    return p,U,S

def main():
    dielectric=database()
    v=np.load(out/'torso.npz')
    pe=np.array([[-14,8],[72,2],[-72,2],[0,-50],[0,0],[0,92]])
    labels=['heart lumen','right-side lung','left-side lung','vertebra','center','chest wall']
    rows=[]
    for ix,dx in [(2,2.),(8,1.25)]:
        f=freqs[ix]
        p,U,S=solve(f,dielectric[ix],dx)
        _,_,null=solve(f,dielectric[ix],dx,True)
        ports=nodes[:32,:2]
        dist=cdist(pe,ports)
        est=v['low' if f<4 else 'high'][:,:,20]
        ray=pe[:,None,None]+(ports[None,:,None]-pe[:,None,None])*((np.arange(100)+.5)/100)[None,None,:,None]
        lengths=map_coordinates(est,(ray/10+[20,16]).transpose(3,0,1,2),order=1).mean(2)*dist
        predicted=.25j*hankel1(0,2*np.pi*f/C_MM_GHZ*dist)*np.exp(2j*np.pi*f/C_MM_GHZ*(np.sqrt(dielectric[ix,3])-1)*lengths)
        sel=cdist(pe,p).argmin(1)
        wset={}
        for name,est in [('air',np.exp(2j*np.pi*f/C_MM_GHZ*dist)),('phase',predicted),('adaptive',predicted),('oracle',U[sel])]:
            w=est.conj()
            if name in ['air','phase']:w=np.exp(1j*np.angle(w))
            w[:,1::2]=0
            w/=np.linalg.norm(w,axis=1,keepdims=True)
            powr=abs(U@w.T)**2
            wset[name]=w
            for i,t in enumerate(labels):
                rows.append([f,t,name,np.linalg.norm(p[powr[:,i].argmax()]-pe[i]),
                             10*np.log10(powr[sel[i],i]/powr[:,i].max()),
                             20*np.log10(np.linalg.norm((w[i]@(S-null))[1::2])/np.linalg.norm((w[i]@S)[1::2]))])
        np.savez_compressed(out/('chest_'+str(ix)+'.npz'),points=p,fields=U.astype('F'),S=S,uniform=null,targets=pe,**wset)
    write('torso/steering','GHz target method peak_miss_mm target_vs_peak_dB change_vs_scatter_dB',rows)
if __name__=='__main__':main()
