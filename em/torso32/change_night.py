"""Vector differential migration with optional line-integrated attenuation."""
from pathlib import Path
import json,sys
import numpy as np
from scipy.ndimage import map_coordinates
from ring_image import xyz,grid,steering
from density import pos,rays,invert

root=Path('results/tomography/night1230')
out=root/'vector'
def migrate(m,x):
    tx,f,n=m['tx'],m['freq'],m['nodes']
    S=np.zeros((len(f),len(tx),len(n),2),np.complex64)
    for j,k in enumerate(tx):
        S[:,j][:,np.arange(len(n))!=k]=m['data'][2,j]
    power=np.zeros((3,len(xyz)))
    for start in range(0,len(xyz),1024):
        pts=xyz[start:start+1024]
        d,p=steering(pts,n)
        loss=np.zeros_like(d)
        # Integrate the torso-only attenuation map before using the difference.
        for u in (np.arange(16)+.5)/16:
            q=pts[:,None]*(1-u)+n*u
            loss+=map_coordinates(x,((q-pos[0,0,0])/[20,20,28]).transpose(2,0,1),order=1)
        atten=np.exp(-loss*d/1600)
        for j in range(3):
            pp=p[:,:,:1] if j==0 else p
            h=pp/d[:,:,None,None]
            if j==2:h=h*atten[:,:,None,None]
            b=h.transpose(0,3,1,2).reshape(len(d),3,-1)
            a=h[:,tx,0].transpose(0,2,1)
            den=(b*b).sum((1,2))*(a*a).sum((1,2))
            for i,tone in enumerate(f):
                phase=np.exp((2j*np.pi*tone/299.792458)*d)
                rx=b*np.repeat(phase,h.shape[2],axis=1)[:,None,:]
                source=a*phase[:,None,tx]
                W=S[i,:,:,:h.shape[2]].reshape(len(tx),-1)
                amp=((rx.reshape(len(d)*3,-1)@W.T).reshape(source.shape)*source).sum((1,2))
                power[j,start:start+len(d)]+=abs(amp)**2/den
    return np.sqrt(power/len(f)).reshape(3,41,41,41)

def attenuation(m,use=None):
    t=np.repeat(m['tx'],255)
    r=np.array([np.delete(np.arange(256),k) for k in m['tx']]).ravel()
    n=m['nodes']
    angle=np.arctan2(n[:,1],n[:,0])
    far=np.cos(angle[t]-angle[r])<=-.5+1e-6
    if use is not None:far &= use
    e,s=m['data'][:2,...,0]
    amp=lambda a:np.linalg.norm(a,axis=1).ravel()
    obs=np.log(amp(e)/amp(e+s))
    return invert(rays(n[t[far]],n[r[far]]),obs[far])

def scores(images):
    dist=np.linalg.norm(xyz-[79,12,0],axis=1)
    stats={}
    for k,img in images.items():
        a=img.ravel()
        idx=np.argmax(a)
        stats[k]=dict(peak_mm=xyz[idx].tolist(),miss_mm=float(dist[idx]),
            peak_inside_sphere=float(a[dist<=15].max()/a.max()),half_max_voxels=int((a>=a.max()*.5).sum()))
    return stats

if __name__=='__main__':
    m=dict(np.load('build/night_final/matrix_H.npz'))
    if len(sys.argv)==1:
        maps=dict(zip(['HH','HV_both','weighted'],migrate(m,np.load(out/'vector.npz')['vector'])))
        prior=np.load(root/'insert.npz')['images']
        np.testing.assert_allclose(maps['HH'],prior[1],atol=prior[1].max()*1e-4)
        maps['short']=prior[0]
        label='change'
    else:
        sub=dict(np.load(sys.argv[1]))
        count=len(sub['tx'])
        np.testing.assert_array_equal(m['tx'][:count],sub['tx'])
        m.update(tx=m['tx'][:count],data=m['data'][:,:count])
        maps={}
        label=f'rust{count}'
        losses={}
        for name,data in [('high',m),('sub',sub)]:
            losses[name]=attenuation(data)
            for k,v in zip(['HH','both','weighted'],migrate(data,losses[name])):
                maps[name+k]=v
        maps['joint']=np.sqrt(sum((maps[k]/maps[k].max())**2 for k in ('highboth','subboth')))
        np.savez_compressed(out/(label+'_loss.npz'),**losses,pos_mm=pos)
    np.savez_compressed(out/(label+'.npz'),**maps,grid=grid)
    report=scores(maps)
    print(report)
    (out/(label+'.json')).write_text(json.dumps(report,indent=2)+'\n')
