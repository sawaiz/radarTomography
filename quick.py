"""Inter-board measurements. Scalar PSF and separate vector bead simulation."""
from pathlib import Path
import numpy as np
import csv
from scipy.signal import find_peaks
from ring import C,F,Z,UP,dyadic
out=Path('results')
out.mkdir(exist_ok=True)

def geometry(n,d,pitch=61.4):
    a=2*np.pi*np.arange(n)/n
    radial=np.array([np.sin(a),np.cos(a),np.zeros(n)]).T
    right=np.array([np.cos(a),-np.sin(a),np.zeros(n)]).T
    xyz=d/2*radial[:,None]+pitch*np.arange(-1.5,2)[:,None]*UP
    return xyz,np.stack((right,-np.broadcast_to(UP,right.shape)),axis=1)

def gram(n,d,axis,zs,tones,pitch=61.4,center=(0,0,0)):
    # H^H H on a line. Square coherent one-way sums, remove every intra-board block.
    u=np.arange(-120,121,1.)
    q=np.asarray(center)+u[:,None]*np.eye(3)[axis]
    xyz,_=geometry(n,d,pitch)
    g=np.zeros((len(u),len(u)),complex)
    for z in zs:
        r=np.linalg.norm(q[:,None,None]-xyz-z*UP,axis=-1)
        for f in tones:
            a=np.exp((-2j*np.pi*f/C)*r).transpose(1,0,2)
            h=a.transpose(1,0,2).reshape(len(u),-1)
            g+=(h.conj()@h.T)**2
            # sum of same-board two-leg phase correlations
            same=(a[:,:,:,None]*a[:,:,None,:]).transpose(1,0,2,3).reshape(len(u),-1)
            g-=same.conj()@same.T
    return u,g/(len(zs)*len(tones)*16*n*(n-1))

def metrics(u,g):
    m=len(u)//2
    p=abs(g[:,m])**2
    def width(side):
        ix=np.flatnonzero(side<.5)
        if not len(ix):return np.nan
        j=ix[0]
        return j-1+(.5-side[j-1])/(side[j]-side[j-1])
    w=width(p[m:])+width(p[m::-1])
    split=np.nan
    for h in range(5,51):
        y=abs(g[:,m-h]+g[:,m+h])**2
        peaks=find_peaks(y)[0]
        if len(peaks)<2:continue
        i,j=sorted(peaks[np.argsort(y[peaks])[-2:]])
        if max(abs(u[i]+h),abs(u[j]-h))<=8 and y[i:j].min()<=min(y[i],y[j])*10**(-.3):
            split=2*h
            break
    return round(w,2),split,round(10*np.log10(p[abs(u)>=60].max()),2)

def scan(n,d):
    xyz,pol=geometry(n,d)
    centers=np.repeat(xyz.reshape(-1,3),2,axis=0)
    axes=np.repeat(pol[:,None],4,axis=1).reshape(-1,3)
    rx,tx=np.where(np.arange(8*n)[:,None]//8!=np.arange(8*n)[None,:]//8)
    k=2*np.pi*F/C
    q=np.array([[45,-35,12],[-45,35,-12]])
    e=np.einsum('fmrij,rj->fmri',dyadic(q[:,None]-centers,k),axes)
    er=2.5-.025j
    alpha=4*np.pi*np.array([6.,5.2])**3*(er-1)/(er+2)
    beta=k[:,None]**2*alpha/(4*np.pi)
    s=(1j*.75/k[:,None,None])*np.einsum('fmri,fmti,fm->frt',e,e,beta)
    np.testing.assert_allclose(s,s.swapaxes(1,2),atol=1e-14)
    direct=(1j*.75/k[:,None])*np.einsum('ri,frij,rj->fr',axes[rx],dyadic(centers[rx]-centers[tx],k),axes[tx])
    a=np.sqrt(.001)
    delta=s[:,rx,tx]
    np.savez_compressed(out/f'c3_{n}_{d}.npz',positions_mm=centers,axes=axes,targets_mm=q,
        rx=rx,tx=tx,f_Hz=F,a_sqrtW=a,b_empty_sqrtW=a*direct,b_loaded_sqrtW=a*(direct+delta),
        S_empty=direct,S_loaded=direct+delta,delta=delta)
    print(n,delta.shape,'rms dB direct, scattered',10*np.log10([np.mean(abs(x)**2) for x in (direct,delta)]))

if __name__=='__main__':
    data={}
    with (out/'widths.csv').open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['boards','diameter_mm','pitch_mm','heights','tones','axis','width_mm','first_split_mm','max_beyond_60_dB'])
        for n,d,pitch,zs,tones in ([(n,d,61.4,[0],[2.442e9]) for d in [300,609.19,1200] for n in [8,16,32,64,128] if d*np.tan(np.pi/n)>=50]+
                [(n,609.19,61.4,[0],F) for n in [8,32]]+
                [(32,609.19,p,[0],[2.442e9]) for p in (45,80)]+[(32,609.19,61.4,Z,[2.442e9])]):
            for ax in (0,2):
                u,g=gram(n,d,ax,zs,tones,pitch)
                row=[n,d,pitch,len(zs),len(tones),'xyz'[ax],*metrics(u,g)]
                print(row,flush=True)
                writer.writerow(row)
                key='_'.join(map(str,row[:6]))
                data[key]=g
    np.savez_compressed(out/'profiles.npz',u_mm=u,**data)
    for n in [8,32]:scan(n,609.19)
