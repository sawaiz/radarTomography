from ring32 import *
import ctypes as ct
from scipy.ndimage import gaussian_filter
lib=ct.CDLL(str((work/'rays.dylib').resolve()))
ptr=lambda a:ct.c_void_p(a.ctypes.data)
def propagate():
    path=work/'paths.npy'
    if path.exists():return np.load(path)
    start=time.time()
    vol=np.empty((721,161,433),'B')
    for j in range(len(vol)):
        vol[j]=body(np.arange(-216,217)[None,:]*2.5,np.arange(-80,81)[:,None]*2.5,(j-360)*2.5)
    ids,num=np.unique(vol,return_counts=True)
    np.savetxt(out/'voxel_counts.csv',np.c_[ids,num],delimiter=',',header='row,voxels',comments='',fmt='%i')
    assert set(ids)==set(tissues),(set(tissues)-set(ids))
    print('phantom',time.time()-start,flush=True)
    np.save(work/'phantom.npy',vol)
    coeff=np.stack([1j*2*np.pi*f/299.792458*(np.sqrt(e)-1) for f,e in list(table().items())[:3]],1).copy(order='C')
    dest=np.zeros((len(nodes)*(len(nodes)-1)//2,3,2),'f')
    lib.trace(len(nodes),ptr(nodes),ptr(vol),ptr(coeff),ptr(dest))
    print('trace',time.time()-start,flush=True)
    q=dest.view('F').reshape(-1,3)
    assert q.real.max()<=1e-6 and np.isfinite(q).all()
    np.save(path,q)
    return q
def reconstruct(q,skip=0):
    i,j=np.triu_indices(len(nodes),1)
    rng=np.random.default_rng(552);n=2048//(1+skip)
    losses=[]
    for h,(f,e) in enumerate(list(table().items())[:3]):
        length=np.linalg.norm(nodes[i]-nodes[j],axis=1)
        ref=299.792458/f/(4*np.pi*length)
        noise=10**((-174+10*np.log10(3*n/.001)+8-15)/20)/ref
        drift=(1+.003*rng.normal(size=len(q)))*np.exp(1j*np.deg2rad(.3)*rng.normal(size=len(q)))
        measured=np.exp(q[:,h])*drift+(rng.normal(size=len(q))+1j*rng.normal(size=len(q)))*noise
        losses.append(-np.log(abs(measured).clip(.002,1)))
    # Weighted low-band optical depth, cap and treat clipped measurements as lower bounds
    data=np.minimum(.8*losses[0]+.1*losses[1]+.1*losses[2],6).astype('f')
    img=np.zeros((91,35,57),'f');base=np.zeros_like(img)
    for it in range(18):
        corr=np.zeros_like(img)
        lib.update(len(nodes),ptr(nodes),ptr(data),ptr(img),ptr(base),ptr(corr),it,skip)
        img=gaussian_filter((img+1.3*corr/np.maximum(base,10)).clip(0),.37)
        if it%5==0:print('tx',n,it,img.max(),flush=True)
    return img
if __name__=='__main__':
    t=time.time();q=propagate()
    for skip in [0,1]:
        np.save(work/f'transmission{skip}.npy',reconstruct(q,skip))
        print('elapsed',time.time()-t)
