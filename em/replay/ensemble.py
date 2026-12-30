"""Three-tone independent repeatability check on the 10 mm supported search grid."""
import numpy as np
from pathlib import Path
import sys,json
from scipy.ndimage import map_coordinates
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'torso32'))
from ring_image import steering,xyz
out=Path('results/tomography/replay')
root=Path('build/replay')
v=np.load(out.parent/'night1230/nonlinear/density.npz')
pts=xyz[map_coordinates(v['outline'],((xyz+[200,200,196])/[20,20,28]).T,order=1)>.5]
m=np.load('build/night_final/matrix_H.npz')
tx=m['tx']
idx=[0,6,12]
f=m['freq'][idx]
Y=np.zeros((129,3,32,256,2),np.complex64)
for q in range(129):
    if q==128:y=m['data'][2][:,idx]*1e12
    else:y=np.fromfile(root/f'trial{q//32}_{q%32}.bin','<c8').reshape(32,3,255,2)
    for j,k in enumerate(tx):Y[q,:,j][:,np.arange(256)!=k]=y[j]
power=np.zeros((len(pts),len(Y)))
for start in range(0,len(pts),256):
    d,p=steering(pts[start:start+256],m['nodes'])
    h=p/d[:,:,None,None]
    a=h[:,tx,0].transpose(0,2,1)
    b=h.transpose(0,3,1,2).reshape(len(d),3,-1)
    den=(b*b).sum((1,2))*(a*a).sum((1,2))
    for j,tone in enumerate(f):
        phase=np.exp((2j*np.pi*tone/299.792458)*d)
        rx=b*np.repeat(phase,2,axis=1)[:,None,:]
        src=a*phase[:,None,tx]
        links=src.transpose(0,2,1)@rx
        amp=links.reshape(len(d),-1)@Y[:,j].reshape(len(Y),-1).T
        power[start:start+len(d)]+=abs(amp)**2/den[:,None]
peaks=pts[power.argmax(0)]
err=np.linalg.norm(peaks-[79,12,0],axis=1)
assert err[-1]<100
summary={'clean_mm':err[-1]}
for j in range(4):
    a,h,c=np.loadtxt(root/f'lo{j}.csv',skiprows=1,usecols=3,delimiter=',').reshape(3,-1)
    trigger=c[:32]>np.quantile(a,.95)
    q=err[32*j:32*j+32]
    summary[j]=dict(triggers=int(trigger.sum()),median_diagnostic_mm=np.median(q),
                    median_triggered_mm=np.median(q[trigger]) if trigger.any() else None,
                    inside=int(((q<=15)&trigger).sum()),errors_mm=q.tolist(),gate=trigger.tolist())
(out/'ensemble.json').write_text(json.dumps(summary,indent=2)+'\n')
print(err[-1],[(summary[j]['triggers'],summary[j]['median_triggered_mm']) for j in range(4)])
