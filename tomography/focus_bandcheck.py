"""Both-band sensitivity check. Same thin central slab for both frequencies."""
import numpy as np
from scipy.spatial.distance import cdist
from .focus_wave import scene,positions,folder,inc,eps
from .focus_array import pattern
from .a16_bones import trace,C_MM_GHZ
from .focus_limits import write

def run():
    rows=[]
    for f in [2.44,5.80]:
        # Solve once with the union of both arrays, then take disjoint submatrices.
        nodes=np.vstack([positions('16'),positions('wide')])
        from types import FunctionType
        solve=FunctionType(scene.__code__,dict(scene.__globals__,positions=lambda key:nodes),argdefs=scene.__defaults__)
        p,U,M=solve('all',False,f,dx=2,h=2)
        _,_,null=solve('all',True,f,dx=2,h=2)
        for key,sl in [('16',slice(128)),('wide',slice(128,None))]:
            x=nodes[sl];n=len(x)
            targets=np.array([(a,b,0) for a in range(-24,25,8) for b in range(-24,25,8)])
            near=cdist(targets,p).argmin(1)
            seed=np.load(folder/(key+'.npz'))['initial']
            lengths=(trace(np.repeat(x,len(targets),0),np.tile(targets,(n,1)))@seed.ravel()).reshape(n,-1).T
            green=inc(x,targets,f)*np.exp(2j*np.pi*f/C_MM_GHZ*(np.sqrt(eps(f)[3])-1)*lengths)
            dist,h=pattern(x,x[None],f>4,True)
            D=(h[1]*h[1].transpose(1,0,2)).sum(2)*dist*np.exp(2j*np.pi*f*dist/C_MM_GHZ)/(4*np.pi)
            np.fill_diagonal(D,0)
            for mode in ['in_phase','phase','adaptive','oracle']:
                w=np.zeros((98,n),complex)
                for i in range(len(w)):
                    bank=np.arange(i%2,n,2)
                    a=green[i//2,bank]
                    v={'in_phase':np.ones_like(a),'phase':np.exp(-1j*np.angle(a)),
                       'adaptive':a.conj(),'oracle':U[near[i//2],sl][bank].conj()}[mode]
                    w[i,bank]=v/np.linalg.norm(v)
                mask=w==0
                field=abs(U[:,sl]@w.T)**2
                loc=np.arange(98)//2
                peak_err=np.linalg.norm(p[field.argmax(0)]-targets[loc],axis=1)
                rel=field[near[loc],np.arange(98)]/field.max(0)
                delta=(w@(M[sl,sl]-null[sl,sl]))*mask
                rows.append([key,f,mode,np.median(peak_err),np.median(10*np.log10(rel)),
                             20*np.log10(np.linalg.norm(delta)/np.linalg.norm((w@D)*mask))])
    write('thin_check','layout GHz mode median_error_mm median_target_to_peak_dB bone_change_vs_empty_dB',rows)
if __name__=='__main__':run()
