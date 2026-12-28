"""Numerical diffraction controls, sensitivity to slab discretization and pointing."""
import csv
import numpy as np
from scipy.spatial.distance import cdist
from .focus_wave import scene,inc,positions,folder
from .focus_array import pattern,freqs,phantom
from .a16_bones import world
from .a16_bone_report import diptest,metrics,ref,rho

def write(name,header,rows):
    with open(folder/(name+'.csv'),'w') as stream:
        w=csv.writer(stream);w.writerow(header.split());w.writerows(rows)

def diffraction():
    curves={};samples=[]
    x=np.arange(-80,80.01,.5)
    pts=np.c_[x,np.zeros((len(x),2))]
    for key in ['16','wide']:
        nodes=positions(key)
        for f in [2.44,5.80]:
            g=inc(nodes,pts,f).astype(complex)
            # Normalized matched filter for a point using every off-diagonal link.
            def response(q):
                v=g@q.conj()
                return (v*v-(g*g)@(q.conj()**2))
            norm=np.sqrt((abs(g)**2).sum(1)**2-(abs(g)**4).sum(1))
            psf=abs(response(g[160])/norm/norm[160])**2
            half=2*x[160+np.where(psf[160:]<=.5)[0][0]]
            def pair(sep):
                y=abs((response(g[160-sep])+response(g[160+sep]))/norm)**2
                return y/y.max()
            def resolved(sep):
                y=pair(sep)
                centers=[x[np.argmax(y[:160])],x[161+np.argmax(y[161:])]]
                return y[160]<.5 and np.max(np.abs(np.array(centers)-[-sep/2,sep/2]))<=5
            first=next((d for d in range(10,101) if resolved(d)),None)
            samples.append([key,f,299.792458/f,half,first,10*np.log10(pair(28)[160]),resolved(28)])
            curves[key+str(f)+'point']=psf
            curves[key+str(f)+'pair']=pair(28)
    np.savez(folder/'psf.npz',x=x,**curves)
    write('psf','layout GHz lambda_air_mm single_FWHM_mm first_pair_mm_by_3dB_rule valley_dB_28mm splits_28mm',samples)

def check_mesh():
    rows=[]
    for key in ['16','wide']:
        old=np.load(folder/('wave_'+key+'.npz'))
        S=old['S']
        W=old['W_adaptive'][48]
        for dx,h in [(4,4),(3.6,4),(3.2,5)]:
            if dx==4:p,u,s=old['truth_points'],old['actual'],S
            else:p,u,s=scene(key,False,dx=dx,h=h)
            mask=~np.eye(len(S),dtype=bool)
            delta=np.linalg.norm((s-S)[mask])/np.linalg.norm(S[mask])
            pwr=abs(u@W)**2
            target=np.argmin(np.linalg.norm(p,axis=1))
            rows.append([key,dx,len(p),delta,np.linalg.norm(p[np.argmax(pwr)]),10*np.log10(pwr[target]/pwr.max())])
            print(rows[-1],flush=True)
    write('mesh','layout step_mm cells relative_field_change_from_4mm peak_error_mm center_vs_max_dB',rows)

def point():
    data=[]
    for k in ['16','wide']:
        a=dict(np.load(folder/('wave_'+k+'.npz')))
        p=a['truth_points']
        target=np.array([(x,y,0) for x in range(-24,25,8) for y in range(-24,25,8)])
        loc=cdist(target,p).argmin(1)
        for mode in ('flat','focus','adaptive','oracle'):
            w=a['W_'+mode] if mode!='oracle' else a['W_focus'].copy()
            if mode=='oracle':
                for i in range(len(w)):
                    bank=w[i]!=0
                    g=a['actual'][loc[(i//2)%49],bank].conj()
                    w[i,bank]=g/np.linalg.norm(g)
            # Use the same first 98 shots across layouts so each point has two banks.
            power=abs(a['actual']@w[:98].T)**2
            ind=np.arange(98)//2
            peak=p[power.argmax(0)]
            err=np.linalg.norm(peak-target[ind],axis=1)
            rel=power[loc[ind],np.arange(98)]/power.max(0)
            data.append([k,mode,np.median(err),np.mean(err<=10),np.median(10*np.log10(rel))])
    write('pointing','layout weights median_peak_error_mm fraction_within_10mm median_target_vs_peak_dB',data)

def report():
    comp=[];scores=[]
    for k in ['16','wide','dense']:
        for null in [False,True]:
            tag=k+('_null' if null else '')
            a=dict(np.load(folder/(tag+'.npz')))
            for b in 'LHB':
                for d in [.04,.06,.08,.10,.12]:
                    comp.append([tag,b,d,*metrics(k,a[b],a['initial'],null,threshold=d)[1:]])
            if k=='dense':continue
            base=dict(np.load(folder/('wave_'+tag+'.npz')))
            sweep=dict(np.load(folder/('chirp_'+tag+'.npz')))
            for v,labels in [(base,['repeat','flat','focus','adaptive']),(sweep,['sweep','phase','adaptive'])]:
                for label in labels:
                    z=v[label]
                    l=ref[:,:,15].copy()
                    m=l==3;bone=l==4
                    if null:l[bone]=3
                    # Repeat the center slice to avoid dilution by artificial slab boundaries.
                    y=np.repeat(z[:,:,15:16],31,axis=2)
                    ratio=1-y[:,:,15][bone].mean()/y[:,:,15][m].mean()
                    corr=np.corrcoef(y[:,:,15][l>0],rho[l[l>0]])[0,1]
                    for d in [.06,.10]:
                        pts=diptest(y,base['seed'],d)[9]
                        from scipy.ndimage import label as components
                        from scipy.optimize import linear_sum_assignment
                        regions,n=components(bone)
                        center=np.array([world[:,:,15,:2][regions==j].mean(0) for j in [1,2]])
                        dist=cdist(center,pts)
                        idx=linear_sum_assignment(dist)
                        matches=int((dist[idx]<=10).sum())
                        scores.append([tag,('tone_' if v is base else 'chirp_')+label,d,corr,ratio,len(pts),matches])
    write('volume','layout band threshold volume_r inside_r bone_dip sites any_pair matched_pair no_extra',comp)
    write('wave','layout mode threshold inside_r bone_dip candidate_count matching_sites',scores)
if __name__=='__main__':
    diffraction();point();report();check_mesh()
