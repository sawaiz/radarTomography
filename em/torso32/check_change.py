"""Synthetic point-scatterer test for the ordering, phase and steering convention."""
import numpy as np
from change_night import migrate
from ring_image import AXES,xyz
from density import shape
from sweep import nodes

tx=np.array([0,38,77,109,144,183,220,243])
target=np.array([-60,40,-30])
d=target-nodes
radius=np.linalg.norm(d,axis=1)
u=d/radius[:,None]
electric=np.cross(u[:,None],np.cross(AXES,u[:,None]))
freq=np.array([2.437])
field=electric*np.exp(-2j*np.pi*freq[0]*radius/299.792458)[:,None,None]/radius[:,None,None]
s=np.zeros((3,len(tx),1,255,2),complex)
for i,k in enumerate(tx):
    s[2,i,0]=field[np.arange(256)!=k]@field[k,0]
images=migrate(dict(data=s,nodes=nodes,tx=tx,freq=freq),np.zeros(shape))
for x in images:np.testing.assert_array_equal(xyz[x.argmax()],target)
np.testing.assert_allclose(images[1],images[2])
print('Point-scatterer phase, position and zero-loss check passed')
