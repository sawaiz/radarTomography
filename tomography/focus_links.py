"""Full sequential RF link suite. python -m tomography.focus_links [--fresh] [--wave]."""
import time
started=time.perf_counter()
import numpy as np
import platform,json,argparse
from .focus_array import folder,positions,lengths,pattern,freqs,materials,C_MM_GHZ
from .focus_torso import out, sample_lengths,database
from .focus_wave import lattice,phantom,interaction,propagate,eps
from .focus_limits import write
dest=folder/'links'
dest.mkdir(exist_ok=True)

def common(key):
    nodes=positions('16' if key=='arm16' else 'wide')
    n=len(nodes)
    i,j=np.triu_indices(n,1)
    return nodes,i,j

def sweep(key,fresh):
    start=time.perf_counter()
    nodes,i,j=common(key)
    n=len(nodes)
    target=dest/(key+'_paths.npz')
    loaded=target.exists() and not fresh
    if not loaded:
        if key=='torso32':
            labels=np.load(out/'torso.npz')['labels']
            L=sample_lengths(nodes[i],nodes[j],labels)
        else:
            L=lengths(nodes[i],nodes[j])
        np.savez(target,lengths=L,nodes=nodes)
    else:
        z=np.load(target)
        assert np.allclose(z['nodes'],nodes)
        L=z['lengths']
    tpath=time.perf_counter()
    if key=='torso32':
        er=database()
    else:
        e,s=materials[(freqs>4).astype(int),1:].transpose(2,0,1)
        er=e+1j*s/(2*np.pi*freqs[:,None]*1e9*8.854e-12)
    # [frequency, tx node, tx H/V, rx node, rx H/V]. No self-reception.
    empty=np.zeros((12,n,2,n,2),'F')
    through=np.zeros_like(empty)
    iq=np.zeros_like(empty)
    mask=~np.eye(n,dtype=bool)
    rng=np.random.default_rng(814)
    import csv
    rows=[]
    for b in (0,1):
        dist,h=pattern(nodes,nodes[None],b,True)
        D=np.einsum('pijc,qjic->ipjq',h,h)*dist[:,None,:,None]
        D*=mask[:,None,:,None]
        floor=np.linalg.norm(D)/np.sqrt(4*n*(n-1))*10**(-50/20)
        for k in np.flatnonzero((freqs>4)==b):
            w=2j*np.pi*freqs[k]/C_MM_GHZ
            empty[k]=D*np.exp(w*dist[:,None,:,None])
            z=np.exp(w*(L@(np.sqrt(er[k])-1)))
            a=np.zeros((n,n),'F')
            a[i,j]=a[j,i]=z
            through[k]=empty[k]*a[:,None,:,None]
            def gain():
                return (1+.005*rng.normal(size=(n,2)))*np.exp(1j*np.deg2rad(.5)*rng.normal(size=(n,2)))
            noise=(rng.normal(size=D.shape)+1j*rng.normal(size=D.shape))*floor/np.sqrt(2)
            iq[k]=(through[k]*gain()[:,:,None,None]*gain()[None,None,:,:]+noise)*mask[:,None,:,None]
            for p in (0,1):
                for q in (0,1):
                    target_iq=through[k,:,p,:,q][mask]
                    ref=empty[k,:,p,:,q][mask]
                    rows.append([key,freqs[k],'HV'[p]+'HV'[q],len(ref),
                        20*np.log10(np.linalg.norm(target_iq)/np.linalg.norm(ref)),
                        np.mean(abs(target_iq)>3*floor)])
    tsim=time.perf_counter()
    np.savez(dest/(key+'.npz'),nodes_mm=nodes,f_GHz=freqs,empty=empty,through=through,received=iq,rx_mask=mask)
    stored=time.perf_counter()
    for data in [empty,through,iq]:
        assert np.isfinite(data).all() and not np.any(data[:,np.arange(n),:,np.arange(n),:])
    matrix=through.reshape(12,2*n,2*n)
    assert np.allclose(matrix,matrix.transpose(0,2,1),rtol=1e-5,atol=1e-9)
    assert (np.count_nonzero(iq,axis=(3,4))==2*(n-1)).all()
    assert len(rows)==48
    summary=dict(nodes=n,scenes=key,complex_readings=12*4*n*(n-1),cached=loaded,
        path_s=tpath-start,rf_s=tsim-tpath,archive_s=stored-tsim,total_s=stored-start,
        with_checks_s=time.perf_counter()-start)
    print(summary,flush=True)
    return summary,rows

def wave():
    # Factor once per tone, reuse across all transmitter ports and both layouts.
    t=time.perf_counter()
    nodes=np.vstack([positions('16'),positions('wide')])
    p=lattice(4,15,4)
    lab=phantom(p)
    p=p[lab>0]
    matrices=[]
    for f in freqs[:5]:
        chi=(eps(f)[lab[lab>0]]-1).astype('F')
        K=interaction(p,4,f)
        r,h=pattern(nodes,p,False)
        G=(np.linalg.norm(h,axis=-1)*np.exp(2j*np.pi*f*r/C_MM_GHZ)/(4*np.pi)).reshape(-1,len(p)).T.astype('F')
        _,S=propagate(K,G,chi,4,f)
        matrices.append(S.reshape(2,len(nodes),2,len(nodes)).transpose(1,0,3,2))
    for tag,sl in [('arm16',slice(128)),('arm32',slice(128,None))]:
        M=np.stack(matrices)[:,sl,:,sl,:].copy()
        n=M.shape[1]
        M[:,np.arange(n),:,np.arange(n),:]=0
        assert np.allclose(M,M.transpose(0,3,4,1,2),atol=1e-7)
        np.savez(dest/(tag+'_scalar.npz'),nodes_mm=nodes[sl],f_GHz=freqs[:5],scatter=M)
    return time.perf_counter()-t

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--fresh',action='store_true')
    parser.add_argument('--wave',action='store_true')
    args=parser.parse_args()
    times=dict(host=platform.machine(),import_s=time.perf_counter()-started)
    rows=[]
    for case in ['arm16','arm32','torso32']:
        times[case],r=sweep(case,args.fresh)
        rows+=r
    write('links/bands','case GHz polarization links rms_change_dB fraction_above_3x_noise',rows)
    times['total_three_s']=time.perf_counter()-started
    if args.wave:times['arm_scalar_both_s']=wave()
    times['all_s']=time.perf_counter()-started
    print(times,flush=True)
    (dest/('fresh.json' if args.fresh else 'cached.json')).write_text(json.dumps(times,indent=2))
if __name__=='__main__':main()
