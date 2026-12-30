"""Reconstruct the first held-out trial of each scenario on the original 10 mm grid."""
import numpy as np
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'torso32'))
from ring_image import steering,xyz,grid
from change_night import scores
out=Path('results/tomography/replay')
out.mkdir(exist_ok=True,parents=True)
root=Path('build/replay')
def reconstruct(band,path):
    m=np.load('build/night_final/'+path+'.npz')
    n,f,tx=m['nodes'],m['freq'],m['tx']
    e,s,i=m['data']
    scale=np.sqrt(np.mean(abs(e+s)**2))
    names=['clean','0_false','0_true','1_true','2_true','3_true']
    Y=np.zeros((len(names),13,32,256,2),np.complex64)
    for k,name in enumerate(names):
        y=i if k==0 else np.fromfile(root/(band+name+'.c8'),'<c8').reshape(i.shape)
        for j,t in enumerate(tx):Y[k,:,j][:,np.arange(256)!=t]=y[j]
    power=np.zeros((len(names),len(xyz)))
    for start in range(0,len(xyz),1536):
        d,p=steering(xyz[start:start+1536],n)
        h=p/d[:,:,None,None]
        a=h[:,tx,0].transpose(0,2,1)
        b=h.transpose(0,3,1,2).reshape(len(d),3,-1)
        den=(b*b).sum((1,2))*(a*a).sum((1,2))
        for j,tone in enumerate(f):
            phase=np.exp((2j*np.pi*tone/299.792458)*d)
            rx=b*np.repeat(phase,2,axis=1)[:,None,:]
            src=a*phase[:,None,tx]
            amp=rx.reshape(-1,512)@Y[:,j].reshape(-1,512).T
            gain=(amp.reshape(len(d),3,len(names),32)*src[:,:,None,:]).sum((1,3))
            power[:,start:start+len(d)]+=(abs(gain)**2/den[:,None]).T
    maps=dict(zip([band+x for x in names],np.sqrt(power/len(f)).reshape(-1,41,41,41)))
    prior=np.load('results/tomography/night1230/vector/rust32.npz')['subboth' if band=='lo' else 'highboth']
    np.testing.assert_allclose(maps[band+'clean'],prior,atol=prior.max()*1e-5)
    maps[band+'clean']/=scale
    return maps
maps={**reconstruct('hi','matrix_H'),**reconstruct('lo','rust915')}
stats=scores(maps)
for k,x in maps.items():
    ref=maps[k[:2]+'clean']
    stats[k].update(corr=np.corrcoef(x.ravel(),ref.ravel())[0,1],peak_db=20*np.log10(x.max()/ref.max()))
np.savez_compressed(out/'volumes.npz',grid=grid,**maps)
(out/'peaks.json').write_text(json.dumps(stats,indent=2)+'\n')
