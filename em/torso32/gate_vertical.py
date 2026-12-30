"""Project V scattering onto the HH empty-path gate without retiming."""
from pathlib import Path
import numpy as np
root=Path('fixed_1700_H32')
m=np.load(root/'matrix_H.npz')
t=m['time_s']
basis=np.exp(-2j*np.pi*1e9*np.outer(m['freq'],t))*np.diff(t).mean()
peaks=np.load('gated.npz')['peak_ns']
late=[]
for j,key in enumerate(m['tx']):
    def trace(scene):
        with np.load(root/'runs'/f'low_{key}H_{scene}'/'field.npz') as d:
            np.testing.assert_array_equal(d['time_s'],t)
            np.testing.assert_array_equal(d['rx'],np.delete(np.arange(256),key))
            return d['field'][:,:,1]
    s=trace('torso')-trace('empty')
    gate=.5-.5*np.cos(np.pi*np.clip((t[None,:]*1e9-peaks[j,:,None]-.4)/.4,0,1))
    spec=lambda w:np.einsum('ft,rt->fr',basis,w)
    np.testing.assert_allclose(spec(s),m['data'][1,j,:,:,1],atol=np.linalg.norm(spec(s))*1e-8)
    late.append(spec(s*gate))
np.savez_compressed('vertical.npz',late=late,tx=m['tx'],freq=m['freq'],peak_ns=peaks)
