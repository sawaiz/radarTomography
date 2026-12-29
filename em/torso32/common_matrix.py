"""Export openEMS H/V scattering using one shared time window across all states."""
from pathlib import Path
import numpy as np
from suite import order

def collect_matrix(root):
    keys=[(tx,pol) for tx in order()[:64] for pol in 'HV']
    paths=[root/f'low_{tx}{pol}_{state}'/'field.npz' for tx,pol in keys
           for state in ('empty','torso','insert')]
    times=[]
    with np.load(paths[0]) as ref:
        freq,nodes=ref['f_GHz'],ref['nodes_mm']
    for path in paths:
        with np.load(path) as d:
            times.append(d['time_s'])
            if not np.array_equal(freq,d['f_GHz']) or not np.array_equal(nodes,d['nodes_mm']):
                raise ValueError(path)
    t=min(times,key=len)
    if not all(np.array_equal(x[:len(t)],t) for x in times) or not np.all(np.diff(t)>0):
        raise ValueError('Incompatible sample grids')
    basis=np.exp(-2j*np.pi*1e9*np.outer(freq,t))*np.mean(np.diff(t))
    fields=[]
    for path,(tx,pol) in zip(paths,[k for k in keys for _ in range(3)]):
        with np.load(path) as d:
            if int(d['tx'])!=tx or str(d['pol'])!=pol or not np.array_equal(d['rx'],np.delete(np.arange(256),tx)):
                raise ValueError(path)
            v=d['field'][:,:len(t)]
            if not np.isfinite(v).all() or v.shape!=(255,len(t),2):
                raise ValueError(path)
            fields.append(np.einsum('ft,rtp->frp',basis,v))
    e,b,i=np.array(fields).reshape(128,3,len(freq),255,2).transpose(1,0,2,3,4)
    meta=dict(nodes=nodes,tx=np.array(keys[::2])[:,0].astype(int),time_s=t,
              counts=[len(x) for x in times])
    print('Global window',len(t),t[-1], 'change dB',20*np.log10(np.linalg.norm(i-b)/np.linalg.norm(b-e)))
    for name,idx in [('all',np.arange(len(freq))),('mid',[np.argmin(abs(freq-2.437))])]:
        np.savez_compressed('matrix_'+name+'.npz',**meta,freq=freq[idx],
            data=np.stack([e,b-e,i-b])[:,:,idx].astype('complex64'))
if __name__=='__main__':
    collect_matrix(Path('runs'))
