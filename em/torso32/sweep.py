"""openEMS CLI. All 256 TX sites and simultaneous point E receivers.
python sweep.py --suite or --tx 128 --pol H --band low [--empty]
"""
import argparse,sys,os,time,json,subprocess,re,shutil
from pathlib import Path
import numpy as np

from xml.etree.ElementTree import Element,SubElement,ElementTree
base=Path(__file__).resolve().parent
x=np.arange(256)
az=(x%32+.5*((x//32)%2))*np.pi/16
radius=64.4/(2*np.sin(np.pi/32))+16.37
nodes=np.c_[radius*np.cos(az),radius*np.sin(az),(x//32-3.5)*64.4*np.sqrt(3)/2]
H=np.c_[np.sin(az),-np.cos(az),np.zeros(256)]
V=np.tile([0.,0.,1.],(256,1))
def tag(p,name,**kw):
    return SubElement(p,name,**{k:str(v) for k,v in kw.items()})
def box(p,a,b,priority=1):
    q=tag(tag(p,'Primitives'),'Box',Priority=priority)
    for key,v in zip(['P1','P2'],[a,b]):tag(q,key,**dict(zip('XYZ',v)))
def array(z):return ','.join(map(str,z))
def grid(a,limit,dx,air):
    g=list(np.arange(0,a+.1,dx))
    while g[-1]<limit:g.append(g[-1]+min(air,1.4*(g[-1]-g[-2])))
    g.extend(g[-1]+air*np.arange(1,15))
    g=np.array(g)
    return np.r_[-g[:0:-1],g]

def setup(path,band,tx,pol,empty,limit,insert=False,*,end_criteria=.001):
    lo=band=='low'
    f=2.44e9 if lo else 5.8e9
    width=.95e9 if lo else 1.50e9
    dx=4 if lo else 2
    air=9 if lo else 5.5
    if band=="sub":
        f,width,dx,air=915e6,450e6,8,16
    grids=[grid(a,l,dx,air) for a,l in [(176,356),(120,356),(204,214)]]
    snapped=np.stack([g[np.abs(g[:,None]-v).argmin(0)] for g,v in zip(grids,nodes.T)],axis=1)
    assert len(np.unique(snapped,axis=0))==256
    root=Element('openEMS')
    fd=tag(root,'FDTD',NumberOfTimesteps=limit,endCriteria=end_criteria,f_max=int(f+width))
    tag(fd,'Excitation',Type=0,f0=int(f),fc=int(width))
    tag(fd,'BoundaryCond',**{k+s:'PML_8' for k in 'xyz' for s in ['min','max']})
    cs=tag(root,'ContinuousStructure',CoordSystem=0)
    props=tag(cs,'Properties')
    if not empty:
        from native import add_torso
        material=np.load(base/'materials.npz')
        if band=="sub":
            material=dict(names=material["names"],sub=np.loadtxt(base/"materials915.csv",delimiter=","))
        add_torso(props,material,band)
        if insert:
            # 30 mm muscle-equivalent sphere inside the right-hand simulated lung.
            eps,sigma=material[band][3]
            obj=tag(props,'Material',Name='LungChange')
            tag(obj,'Property',Epsilon=eps,Kappa=sigma)
            sphere=tag(tag(obj,'Primitives'),'Sphere',Priority=25,Radius=15)
            tag(sphere,'Center',X=79,Y=12,Z=0)
    for k,v in enumerate((H if pol=='H' else V)[tx]):
        if abs(v)<1e-7:continue
        vec=np.zeros(3);vec[k]=v
        src=tag(props,'Excitation',Type=0,Name='Source'+str(k),Excite=array(vec))
        a=snapped[tx];b=a.copy()
        b[k]=grids[k][np.searchsorted(grids[k],a[k])+1]
        box(src,a,b,5)
    for i,p in enumerate(snapped):
        if i!=tx:box(tag(props,'ProbeBox',Name=f'e{i}',Type=2,Weight=1),p,p,3)
    mesh=tag(cs,'RectilinearGrid',DeltaUnit=.001,CoordSystem=0)
    for k,g in zip('XYZ',grids):tag(mesh,k+'Lines').text=array(g)
    ElementTree(root).write(path/'geometry.xml')
    info=dict(grid=[len(g) for g in grids],cells=int(np.prod([len(g) for g in grids])),band=band,tx=tx,pol=pol,empty=empty,limit=limit)
    (path/'setup.json').write_text(json.dumps(info))
    print(info,flush=True)
    return snapped,info
def solve(root,band,tx,pol,empty,steps,insert=False,wifi=False,*,fixed=False,solver=None):
    if insert and empty:raise ValueError('Insert requires torso')
    path=root/(band+'_'+str(tx)+pol+('_empty' if empty else '_insert' if insert else '_torso'))
    result=path/'field.npz'
    if fixed and (band not in ('low','sub') or steps<=0 or steps%4):
        raise ValueError('Fixed low-band runs require a positive multiple of four steps')
    if result.exists():
        if fixed:
            with np.load(result) as d:
                if (band!='sub' and len(d['time_s'])!=steps//4) or d['field'].dtype!=np.float64:
                    raise ValueError(f'Incompatible cached run in {path}')
        return
    path.mkdir(parents=True,exist_ok=True)
    t=time.monotonic()
    snapped,info=setup(path,band,tx,pol,empty,steps or (1700 if band=='low' else 3300),insert,end_criteria=1e-20 if fixed else .001)
    with open(path/'run.log','w') as log:
        subprocess.run((solver or ['openEMS'])+['geometry.xml','--numThreads=4'],stdout=log,stderr=subprocess.STDOUT,cwd=path,check=True)
    simtime=time.monotonic()-t
    text=(path/'run.log').read_text(errors='replace')
    if 'unknown property' in text.lower() or 'error,' in text.lower() or 'unused primitive' in text.lower():raise RuntimeError(text[-2200:])
    f=np.linspace(2.4,2.48,5) if band=='low' else np.linspace(5.725,5.875,7)
    if wifi:f=np.r_[2.4,2.407+.005*np.arange(1,12),2.48]
    if band=="sub":f=np.linspace(.735,1.095,13)
    ids=np.delete(np.arange(256),tx)
    samples=np.stack([np.loadtxt(path/f'e{i}',comments='%') for i in ids])
    assert samples.shape[2]==4 and np.isfinite(samples).all() and abs(samples[:,:,1:]).max()>0
    # Some openEMS builds also write the terminal sample. Keep the same
    # half-open interval [0, steps) on all platforms.
    if fixed and band=="sub":
        if samples.shape[1]<100 or samples[0,-1,0]<18e-9:raise RuntimeError("Short sub-GHz window")
    elif fixed:
        if samples.shape[1] not in (steps//4, steps//4+1):
            raise RuntimeError(f"Unexpected sample count in {path}: {samples.shape[1]}")
        samples=samples[:,:steps//4]
    time_s=samples[0,:,0]
    assert np.allclose(time_s[None,:],samples[:,:,0],atol=1e-17)
    e=samples[:,:,1:]
    waveform=np.stack([(e*H[ids,None,:]).sum(2),e[:,:,2]],axis=-1)
    iq=np.einsum('ft,rtp->frp',np.exp(-2j*np.pi*1e9*np.outer(f,time_s)),waveform)*np.mean(np.diff(time_s))
    np.savez_compressed(path/'temp.npz',rx=ids,tx=tx,pol=pol,f_GHz=f,nodes_mm=snapped,time_s=time_s,
                        iq=iq,field=waveform if fixed else waveform.astype('f'),elapsed=simtime)
    os.replace(path/'temp.npz',result)
    for i in ids:(path/f'e{i}').unlink()
    print('Finished',path.name,simtime,'s',iq.shape,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--suite',action='store_true')
    p.add_argument('--empty',action='store_true')
    p.add_argument('--band',choices=['low','high','both'],default='low')
    p.add_argument('--tx',type=int,default=128,choices=range(256),metavar='0..255')
    p.add_argument('--pol',choices=['H','V'],default='H')
    p.add_argument('--steps',type=int,default=0)
    p.add_argument('--output',type=Path,default=Path('runs'))
    a=p.parse_args()
    for band in (['low','high'] if a.band=='both' else [a.band]):
        for tx in (range(256) if a.suite else [a.tx]):
            for pol in ('HV' if a.suite else [a.pol]):
                solve(a.output.resolve(),band,tx,pol,a.empty,a.steps)
