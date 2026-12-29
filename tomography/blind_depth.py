"""Axial point response, two-reflector and ambiguity tests with exact spherical phases."""
from blind3d import *
from scipy.signal import find_peaks
import csv
modes=['power','grouped','coherent']
gaps=np.r_[.05,.075,.10,.125,.15,.175,.20,.225,.25,.275,.30,.35,.40,.45,.5,.6,.7,.8,.9,1.,1.2,1.4,1.6,1.8,2,2.25,2.5,2.75,3.]
zs=np.arange(60,4801)*.005
def kernel(xy,z):
    r=cdist(np.c_[zs*0,zs*0,zs],xy)
    norm=np.sqrt((r**-2).sum(1)**2-(r**-4).sum(1))
    q=np.searchsorted(zs,z+np.r_[0,gaps]-.00001)
    result=[]
    for w in k:
        a=np.exp(1j*w*r)/r
        b=a[q].conj().T
        h=((a@b)**2-(a*a)@(b*b))/(norm[:,None]*norm[q])
        result.append(h)
    return np.array(result)
def power(a,mode):
    if mode=='power':return np.mean(abs(a)**2,axis=0)
    if mode=='grouped':return (abs(a[:4].sum(0))**2/4+abs(a[4:].sum(0))**2/5)/9
    return abs(a.mean(0))**2
def one(p,z):
    i=np.argmin(abs(zs-z))
    assert abs(p[i]-1)<1e-6
    left=np.flatnonzero(p[:i]<.5)
    right=np.flatnonzero(p[i:]<.5)
    if len(left) and len(right):
        lo=left[-1];hi=i+right[0]
        cross=lambda j:zs[j]+.005*(.5-p[j])/(p[j+1]-p[j])
        width=cross(hi-1)-cross(lo)
    else:width=np.nan
    peaks=find_peaks(p)[0]
    other=peaks[abs(zs[peaks]-z)>.03]
    if len(other):
        j=other[p[other].argmax()]
        return width,10*np.log10(p[j]),zs[j]-z
    return width,np.nan,np.nan
def testpair(y,z,d):
    # Two highest local peaks in a 0.5 m margin, one close to each true target.
    pk=find_peaks(y)[0]
    pk=pk[(zs[pk]>z-.5)&(zs[pk]<z+d+.5)]
    if len(pk)<2:return False
    a,b=np.sort(pk[np.argsort(y[pk])[-2:]])
    tol=min(.25*d,.15)+1e-6
    return abs(zs[a]-z)<=tol and abs(zs[b]-z-d)<=tol and y[a:b].min()<=.5*min(y[a],y[b])
def run():
    curves={}
    with (out/'depth.csv').open('w') as h,(out/'pairs.csv').open('w') as g:
        w=csv.writer(h);v=csv.writer(g)
        w.writerow(['layout','near_m','method','axial_fwhm_m','largest_secondary_dB','offset_m','first_75pct_m','sustained_75pct_m'])
        v.writerow(['layout','near_m','method','separation_m','resolved_fraction'])
        for name in names:
            for z in ranges:
                a=kernel(layout(name),z)
                for mode in modes:
                    p=power(a[:,:,0],mode)
                    curves[f'{name}_{z}_{mode}']=p.astype('f')
                    result=one(p,z)
                    frac=np.zeros(len(gaps))
                    for phi in 2*np.pi*np.arange(16)/16:
                        y=power(a[:,:,:1]+np.exp(1j*phi)*a[:,:,1:],mode)
                        for j,d in enumerate(gaps):frac[j]+=testpair(y[:,j],z,d)/16
                    for d,value in zip(gaps,frac):v.writerow([name,z,mode,d,value])
                    first=next((d for d,r in zip(gaps,frac) if r>=.75),np.nan)
                    robust=next((d for j,d in enumerate(gaps) if min(frac[j:])>=.75),np.nan)
                    w.writerow([name,z,mode,*result,first,robust])
            print(name,flush=True)
    np.savez_compressed(out/'profiles.npz',z=zs,**curves)
if __name__=='__main__':run()
