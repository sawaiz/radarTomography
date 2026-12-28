"""Fit complex separable drift to the empty template, then image only the residual."""
import csv
import numpy as np
from .a16_arm_inverse import out,valid,operators,solve,score,xyz,roi,phantom,masks

def correct(empty,loaded,mask):
    # Alternating least squares per tone. Never use phantom or true gains.
    e=empty*mask
    y=loaded*mask
    rx=np.ones((len(e),1,256),'F')
    for _ in range(25):
        a=e*rx
        tx=(y*a.conj()).sum(2,keepdims=True)/(abs(a)**2).sum(2,keepdims=True)
        a=e*tx
        rx=(y*a.conj()).sum(1,keepdims=True)/(abs(a)**2).sum(1,keepdims=True)
    return y/(tx*rx)-e

def main():
    data=dict(np.load(out/'rf.npz'))
    labels=phantom(xyz.reshape(-1,3)).reshape(roi.shape)
    ops=operators()
    vs={}
    with open(out/'calibration.csv','w') as stream:
        writer=csv.writer(stream)
        writer.writerow(['case','band','channel','rows','r','outline_auc','inside_r','bone_dip','residual_error_vs_scatter_dB'])
        for count in (1,64):
            loaded=data['lossy']-(1-1/np.sqrt(count))*data['noise']
            for rows in ['all','same','near','cross']:
                mask=masks[rows]
                raw=correct(data['empty'],loaded,mask)
                meas=raw/np.linalg.norm(raw[:,mask],axis=1)[:,None,None]
                for band,ids in [('L',slice(5)),('H',slice(5,None)),('B',slice(None))]:
                    clean=data['clean_lossy'][ids][:,mask]
                    err=20*np.log10(np.linalg.norm(raw[ids][:,mask]-clean)/np.linalg.norm(clean))
                    v=solve(ops,meas,band,'quad',rows,6)
                    key=f'cal{count}_{band}_quad_{rows}'
                    vs[key]=v
                    metrics=score(v,labels)
                    writer.writerow([f'cal{count}',band,'quad',rows,*metrics,err])
                    stream.flush()
                    print(key,np.round(metrics,3),err,flush=True)
            np.savez_compressed(out/'calibrated.npz',**vs)
if __name__=='__main__':
    main()
