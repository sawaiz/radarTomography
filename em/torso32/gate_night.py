"""Form complementary early and late HH spectra from the fixed-duration detector traces."""
from pathlib import Path
import numpy as np
import argparse

def export(root,output):
    with np.load(root/'matrix_H.npz') as m:
        tx,t,f,nodes,full=[m[k] for k in ('tx','time_s','freq','nodes','data')]
    basis=np.exp(-2j*np.pi*1e9*np.outer(f,t))*np.diff(t).mean()
    early=[]; peaks=[]; late_power=[]
    for j,key in enumerate(tx):
        states=[]
        for name in ('empty','torso','insert'):
            with np.load(root/'runs'/f'low_{key}H_{name}'/'field.npz') as d:
                for k,v in [('time_s',t),('f_GHz',f),('nodes_mm',nodes),('rx',np.delete(np.arange(256),key))]:
                    np.testing.assert_array_equal(d[k],v)
                assert int(d['tx'])==key and str(d['pol'])=='H'
                states.append(d['field'][:,:,0])
        e,b,i=states
        # Empty field alone determines timing. Use a smooth transition over 0.4 ns.
        peak=1e9*t[np.argmax(abs(e),axis=1)]
        gate=.5+.5*np.cos(np.pi*np.clip((t[None,:]*1e9-peak[:,None]-.4)/.4,0,1))
        traces=np.stack([e,b-e,i-b])
        spec=lambda z:np.einsum('ft,srt->sfr',basis,z)
        a=spec(traces*gate)
        l=spec(traces*(1-gate))
        for idx in range(3):
            gold=full[idx,j,:,:,0]
            assert np.linalg.norm(a[idx]+l[idx]-gold)<1e-6*np.linalg.norm(gold)
        early.append(a);peaks.append(peak)
        late_power.append(np.sum((traces*(1-gate))**2,axis=2)/np.maximum(1e-90,np.sum(traces**2,axis=2)))
    np.savez_compressed(output,tx=tx,freq=f,nodes=nodes,peak_ns=peaks,
                        late_fraction=late_power,early=np.swapaxes(early,0,1).astype('complex64'))
    print('Verified',len(tx)*255,'links',output,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    export(args.root,args.output)
