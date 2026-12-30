"""Rust ems sensitivity models for the photographed red C3 board. Units mm."""
import os,subprocess
from pathlib import Path
import numpy as np
from xml.etree.ElementTree import Element,SubElement,ElementTree

def add(p,name,**attrs):
    return SubElement(p,name,{k:str(v) for k,v in attrs.items()})
def box(p,a,b):
    b1=add(add(p,'Primitives'),'Box',Priority=5)
    for k,v in [('P1',a),('P2',b)]:add(b1,k,**dict(zip('XYZ',v)))
def axis(inner):
    g=list(range(inner+1))
    for step in (2,3,4,5):g.append(g[-1]+step)
    g.extend(range(g[-1]+6,301,6))
    return np.r_[-np.array(g[:0:-1]),g]
def model(path,mode):
    root=Element('openEMS')
    fd=add(root,'FDTD',NumberOfTimesteps=3600,endCriteria='1e-14',f_max=3600000000)
    add(fd,'Excitation',Type=0,f0=2440000000,fc=1050000000)
    add(fd,'BoundaryCond',**{k+s:'PML_8' for k in 'xyz' for s in ['min','max']})
    cs=add(root,'ContinuousStructure',CoordSystem=0)
    props=add(cs,'Properties')
    if mode!='free':
        box(add(props,'Metal',Name='Ground'),[-11,-9,-1],[8,9,-1])
        box(add(props,'Metal',Name='USB'),[-12,-4,-1],[-5,4,2])
        if 'lead' in mode:
            box(add(props,'Metal',Name='Shield'),[-60,-1,-1],[-12,1,1])
    y=mode.startswith('y') or mode=='free'
    src=add(props,'Excitation',Name='Feed',Type=0,Excite='0,1,0' if y else '1,0,0')
    box(src,[10,-3,1] if y else [9,0,1],[10,3,1] if y else [11,0,1])
    grids=[axis(14),axis(10),axis(4)]
    az,el=np.meshgrid(np.deg2rad(np.arange(0,360,10)),np.deg2rad(np.arange(-90,91,10)))
    u=np.stack([np.cos(az)*np.cos(el),np.sin(az)*np.cos(el),np.sin(el)],axis=-1)
    target=np.array([140,200])[:,None,None,None]*u+[10,0,1]
    pts=np.stack([g[np.abs(g-target[...,k,None]).argmin(-1)] for k,g in enumerate(grids)],-1)
    unique,idx=np.unique(pts.reshape(-1,3),axis=0,return_inverse=True)
    for i,p in enumerate(unique):box(add(props,'ProbeBox',Name=f'p{i}',Type=2,Weight=1),p,p)
    mesh=add(cs,'RectilinearGrid',DeltaUnit='.001',CoordSystem=0)
    for k,g in zip('XYZ',grids):add(mesh,k+'Lines').text=','.join(map(str,g))
    ElementTree(root).write(path/'geometry.xml')
    print(mode,[len(g) for g in grids],len(unique),flush=True)
    return unique,idx.ravel(),pts.shape[:-1]
def run(mode):
    path=Path(mode)
    path.mkdir(exist_ok=True)
    pts,idx,shape=model(path,mode)
    with open(path/'log','w') as log:
        subprocess.run((['wsl.exe','-e','/home/sawaiz/ringbench1229/ems'] if os.name=='nt' else [os.environ['EMS_BIN']])+['geometry.xml','--numThreads=4'],cwd=path,stdout=log,stderr=subprocess.STDOUT,check=True)
    z=np.stack([np.loadtxt(path/f'p{i}',comments='%') for i in range(len(pts))])
    assert np.isfinite(z).all() and np.all(z[:,:,0]==z[0,:,0])
    t=z[0,:,0]
    v=pts-[10,0,1]
    r=np.linalg.norm(v,axis=1)
    u=v/r[:,None]
    F=np.array([2.412,2.437,2.462])
    E=np.einsum('ft,ptk->fpk',np.exp(-2j*np.pi*1e9*np.outer(F,t)),z[:,:,1:])
    E-=u*(E*u).sum(-1,keepdims=True)
    power=(abs(E)**2).sum(-1)*r**2
    P=power[:,idx].reshape(len(F),*shape)
    assert np.all(P.max(axis=(-2,-1))>0)
    np.savez_compressed(mode+'.npz',power=P,f=F,end_ns=t[-1]*1e9)
    print(mode,t[-1]*1e9,flush=True)
if __name__=='__main__':
    for mode in ('free','y','x','y_lead','x_lead'):
        if not Path(mode+'.npz').exists():run(mode)
