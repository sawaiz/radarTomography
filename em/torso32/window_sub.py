"""Reintegrate Rust fields on a duration comparable to the archived high band."""
from pathlib import Path
import numpy as np
root=Path('rust915')
with np.load(root/'matrix.npz') as m:
    tx,n,t,f=[m[k] for k in ('tx','nodes','time_s','freq')]
assert len(tx)==32
t=t[t<=13.065e-9]
basis=np.exp(-2j*np.pi*1e9*np.outer(f,t))*np.diff(t).mean()
spectra=[]
for key in tx:
    states=[]
    for scene in ['empty','torso','insert']:
        with np.load(root/f'sub_{key}H_{scene}'/'field.npz') as d:
            np.testing.assert_array_equal(d['time_s'][:len(t)],t)
            np.testing.assert_array_equal(d['rx'],np.delete(np.arange(len(n)),key))
            states.append(np.einsum('ft,rtp->frp',basis,d['field'][:,:len(t)]))
    e,a,b=states
    spectra.append([e,a-e,b-a])
np.savez_compressed(root/'matched.npz',tx=tx,nodes=n,freq=f,time_s=t,data=np.swapaxes(spectra,0,1))
print('Matched duration ns',t[-1]*1e9)
