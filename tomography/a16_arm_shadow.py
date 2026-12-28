"""Alternative observable. Straight-ray transmission with diffraction deliberately omitted."""
import csv
import numpy as np
from scipy.sparse import coo_matrix
from scipy.ndimage import gaussian_filter
from .a16_arm import out,nodes,materials,freqs,phantom,C_MM_GHZ,off
from .a16_arm_inverse import xyz,roi,score,masks,channels

def rays():
    i,j=np.where(off)
    # Subsample the finite beam by five parallel central chords.
    n=224
    d=nodes[j]-nodes[i]
    ds=np.linalg.norm(d,axis=1)/n
    u=d/np.linalg.norm(d,axis=1)[:,None]
    a=np.cross(u,[0,0,1.])
    a[np.linalg.norm(a,axis=1)<1e-10]=[1,0,0]
    a/=np.linalg.norm(a,axis=1)[:,None]
    b=np.cross(u,a)
    lengths=np.zeros((len(i),4))
    blocks=[]
    for start in range(0,len(i),512):
        sl=slice(start,start+512)
        p=nodes[i[sl],None]+d[sl,None]*((np.arange(n)+.5)/n)[None,:,None]
        for offset in [0,a[sl,None]*6,-a[sl,None]*6,b[sl,None]*6,-b[sl,None]*6]:
            lab=phantom((p+offset).reshape(-1,3)).reshape(-1,n)
            for k in range(1,5):
                lengths[sl,k-1]+=(lab==k).sum(1)*ds[sl]/5
        q=np.rint((p-xyz[0,0,0])/10).astype(int)
        row,col=np.where(((q>=0)&(q<roi.shape)).all(2))
        idx=np.ravel_multi_index(q[row,col].T,roi.shape)
        blocks.append(np.stack([start+row,idx,ds[start+row]]))
    row,col,val=np.concatenate(blocks,1)
    A=coo_matrix((val,(row.astype(int),col.astype(int))),shape=(len(i),roi.size)).tocsr()[:,roi.ravel()]
    return lengths,A

def main():
    data=dict(np.load(out/'rf.npz'))
    lengths,A=rays()
    d=data['empty']
    loaded=[]
    for k,f in enumerate(freqs):
        e,s=materials[int(f>4),1:].T
        index=np.sqrt(e+1j*s/(2*np.pi*f*1e9*8.854e-12))
        phase=np.zeros(off.shape,'F')
        phase[off]=np.exp(2j*np.pi*f/C_MM_GHZ*(lengths@(index-1)))
        # Retain loaded-scene scattering, additive noise and gain errors.
        clean=data['clean_lossy'][k]
        original=d[k]+clean
        gain=np.divide(data['lossy'][k]-data['noise'][k],original,
                       out=np.ones_like(original),where=abs(original)>1e-14)
        loaded.append((d[k]*np.tile(phase,(2,2))+clean)*gain+data['noise'][k])
    loaded=np.stack(loaded)
    np.savez(out/'shadow_rf.npz',loaded=loaded)
    labels=phantom(xyz.reshape(-1,3)).reshape(roi.shape)
    volumes={}
    with open(out/'shadow.csv','w') as stream:
        writer=csv.writer(stream)
        writer.writerow(['case','band','channel','rows','r','outline_auc','inside_r','bone_dip','unique_directed_links'])
        for band,ids in [('L',range(5)),('H',range(5,12)),('B',range(12))]:
            for pol,rows in [(p,'all') for p in channels]+[('quad',m) for m in ['same','near','cross']]:
                sel=masks[rows].copy()
                if pol=='co': sel[:128,128:]=sel[128:,:128]=False
                elif pol!='quad':
                    sub=np.zeros_like(sel)
                    sub[channels[pol]]=True
                    sel&=sub
                # Combine received log-magnitude changes across tones and feeds on each chord.
                num=np.zeros(off.shape)
                den=num.copy()
                for i in ids:
                    ref=abs(d[i])
                    floor=np.linalg.norm(d[i])/np.sqrt(4*off.sum())*10**(-50/20)
                    w=sel*(ref>10*floor)
                    y=np.clip(np.log((ref+1e-15)/np.maximum(abs(loaded[i]),floor)),-.5,5)
                    e,s=materials[int(i>=5),3]
                    f=freqs[i]
                    alpha=2*np.pi*f/C_MM_GHZ*np.sqrt(e+1j*s/(2*np.pi*f*1e9*8.854e-12)).imag
                    num+=(y*w).reshape(2,128,2,128).sum((0,2))/alpha
                    den+=w.reshape(2,128,2,128).sum((0,2))
                ok=den[off]>0
                M=A[ok]
                y=(num[off][ok]/den[off][ok])
                v=np.zeros(roi.shape)
                # Positive iterative line inversion, isotropic smoothing between steps.
                step=.95/np.max(M.T@(M@np.ones(M.shape[1])))
                for _ in range(45):
                    v[roi]=np.maximum(0,v[roi]+step*(M.T@(y-M@v[roi])))
                    v=.85*v+.15*gaussian_filter(v,.7)
                    v[~roi]=0
                volumes[f'shadow_{band}_{pol}_{rows}']=v
                writer.writerow(['shadow',band,pol,rows,*score(v,labels),ok.sum()])
                print(band,pol,rows,np.round(score(v,labels),3),ok.sum())
    np.savez_compressed(out/'shadow.npz',**volumes)
if __name__=='__main__':
    main()
