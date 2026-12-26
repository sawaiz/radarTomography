"""Small checks against direct channel enumeration and saved solver results."""
import numpy as np
from pathlib import Path
from quick import geometry, gram
from ring import C, outgoing

u,g=gram(8,800,0,[0],[2.442e9])
pos,_=geometry(8,800)
row,col=np.where(np.arange(32)[:,None]//4!=np.arange(32)[None,:]//4)
h=np.exp(-2j*np.pi*2.442e9/C*np.linalg.norm(u[:,None,None]*np.array([1.,0,0])-pos.reshape(-1,3),axis=-1))
a=h[:,row]*h[:,col]
np.testing.assert_allclose(g,a.conj()@a.T/len(row),atol=1e-12)
p=np.load('results/aperture.npz')
for key in p:
    if key=='u_mm':continue
    v=p[key]
    np.testing.assert_allclose(v,v.conj().T,atol=1e-12)
    np.testing.assert_allclose(v.diagonal(),1.,atol=1e-12)
for field in Path('em').glob('*/column.npz'):
    d=np.load(field)
    np.testing.assert_allclose(d['S_rx'],d['reflected']/d['incident'][:,int(d['tx'])-1,None])
    assert np.isfinite(d['S_rx']).all()
s=np.array([[.15,.2j],[.2j,.25]])
a=np.array([1.,0])
gamma=np.array([0,.4j])
b=outgoing(s,a,gamma)
np.testing.assert_allclose(b,s@(a+gamma*b))
print('Passed scalar direct enumeration, all saved Gram diagonals and symmetry, complex port normalization, load feedback.')
