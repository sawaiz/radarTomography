"""Experimental openEMS Python starter. Not run in the handoff environment.
python patch_openems.py
python patch_openems.py --pair
python patch_openems.py --pair --sphere
Use Python bindings from https://docs.openems.de/ . Writes to a fresh directory.
"""
import argparse, tempfile
from pathlib import Path
import numpy as np
from CSXCAD import ContinuousStructure
from openEMS import openEMS
ap=argparse.ArgumentParser()
ap.add_argument('--pair',action='store_true')
ap.add_argument('--sphere',action='store_true')
ap.add_argument('--tx',type=int,default=1)
ap.add_argument('--er',type=float,default=4.3)
ap.add_argument('--loss',type=float,default=.018)
ap.add_argument('--diameter',type=float,default=33.3)
ap.add_argument('--feed',type=float,default=3.8)
ap.add_argument('--step',type=float,default=1.)
a=ap.parse_args()
assert 1<=a.tx<=1+int(a.pair)
run=Path(tempfile.mkdtemp(prefix='em_',dir='.')).resolve()
print(run,flush=True)
d=60/np.tan(np.pi/32) if a.pair else 0
h=1.6
sim=openEMS(NrTS=100000,EndCriteria=1e-5)
sim.SetGaussExcite(2.44e9,.44e9)
sim.SetBoundaryCond(['PML_8']*6)
cs=ContinuousStructure()
sim.SetCSX(cs)
mesh=cs.GetGrid()
mesh.SetDeltaUnit(.001)
cu=cs.AddMetal('PEC')
sub=cs.AddMaterial('trialFR4',epsilon=a.er,kappa=2*np.pi*2.44e9*8.8541878128e-12*a.er*a.loss)
angles=np.arange(128)*2*np.pi/128
pts=a.diameter/2*np.array([np.cos(angles),np.sin(angles)])
for axis in 'xy':
 mesh.AddLine(axis,[-125,125,-29.5,29.5])
 mesh.AddLine(axis,np.linspace(-18,18,int(np.ceil(36/a.step))+1))
mesh.AddLine('z',[-120,d+120])
ports=[]
for i in range(1,2+int(a.pair)):
 z,sign=(0,1) if i==1 else (d,-1)
 rear=z-sign*h
 sub.AddBox(start=[-29.5,-29.5,min(z,rear)],stop=[29.5,29.5,max(z,rear)],priority=1)
 cu.AddBox(start=[-29.5,-29.5,rear],stop=[29.5,29.5,rear],priority=3)
 cu.AddPolygon(pts.tolist(),'z',z,priority=4)
 mesh.AddLine('z',np.linspace(min(z,rear),max(z,rear),6))
 # turn the second patch about the local vertical axis, keep ground -> patch voltage direction
 xy=[sign*a.feed,-a.feed]
 ports.append(sim.AddLumpedPort(i,50,xy+[rear],xy+[z],'z',float(i==a.tx),priority=5,edges2grid='xy'))
# Include the same mesh lines for blank and loaded cases.
if a.pair:
 mesh.AddLine('z',np.linspace(d/2-15,d/2+15,31))
if a.sphere:
 assert a.pair
 cu.AddSphere(center=[0,0,d/2],radius=10,priority=5)
mesh.SmoothMeshLines('all',4.,1.35)
cs.Write2XML(str(run/'geometry.xml'))
sim.Run(str(run),cleanup=False)
f=np.arange(2100,2781)*1e6
for port in ports:port.CalcPort(str(run),f)
inc=ports[a.tx-1].uf_inc
assert np.min(abs(inc))>1.e-6*np.max(abs(inc))
S=np.array([p.uf_ref/inc for p in ports]).T
np.savez(run/'column.npz',f_Hz=f,tx=a.tx,S_rx=S,incident=inc,reflected=np.array([p.uf_ref for p in ports]).T)
print('Deepest reflection minimum (MHz)',f[np.argmin(abs(S[:,a.tx-1]))]/1e6)
