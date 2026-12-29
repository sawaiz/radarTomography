"""LightSim port of benchmark_rust's input. Compare calibrated responses, not raw volts."""
import numpy as np
from xml.etree.ElementTree import parse
import time,sys,json,os
import lightsim as ls
from benchmark_rust import work,states,generate

def run(state,device):
    xml=work/state/'geometry.xml'
    if not xml.exists():xml=generate(state)
    cs=parse(xml).find('ContinuousStructure')
    axes='xyz'
    edge=[np.fromstring(cs.find('RectilinearGrid/'+s+'Lines').text,sep=',')*.001 for s in 'XYZ']
    p=cs.find('Properties')
    corners=lambda e:np.array([float(e.get(c)) for c in 'XYZ'])*.001
    media=[];blocks=[]
    for obj in p.findall('Material'):
        name=obj.get('Name')
        prop=obj.find('Property')
        media.append(ls.Medium(name,eps=float(prop.get('Epsilon')),sigma=float(prop.get('Kappa'))))
        for prim in obj.find('Primitives'):
            if prim.tag=='LinPoly':
                z=float(prim.get('Elevation'))*.001
                shape=ls.PolySlab([[float(v.get(c))*.001 for c in ('X1','X2')] for v in prim],z,z+float(prim.get('Length'))*.001,'z')
            elif prim.tag=='Sphere':
                shape=ls.Sphere(corners(prim.find('Center')).tolist(),float(prim.get('Radius'))*.001)
            else:raise ValueError(prim.tag)
            blocks.append((int(prim.get('Priority')),ls.Structure(shape,name)))
    src=p.find('Excitation/Primitives/Box')
    pos=(corners(src.find('P1'))+corners(src.find('P2')))/2
    signal=ls.GaussianPulse(2.44e9,.95e9/np.sqrt(2),offset=4.25,phase=np.pi/2)
    monitors=[]
    for probe in p.findall('ProbeBox'):
        q=corners(probe.find('Primitives/Box/P1'))
        # Average the two neighboring E edges at each receiver node.
        for suffix,side in [('a',-1),('b',1)]:
            monitors.append(ls.ProbeMonitor(probe.get('Name')+suffix,(q+.00025*side).tolist(),components=['Ex','Ey','Ez']))
    sim=ls.Simulation(min=[a[0] for a in edge],max=[a[-1] for a in edge],mesh=ls.ExplicitMesh(*edge),
        run_time=900*7.70333e-12,boundaries={k:[ls.PML(8,inside=True)]*2 for k in axes},
        media=media,structures=[b for _,b in sorted(blocks,key=lambda b:b[0])],
        sources=[ls.PointDipole(pos.tolist(),'Ey',signal)],monitors=monitors)
    print('Running',state,device,flush=True)
    t=time.perf_counter()
    r=sim.run(device=device)
    simtime=time.perf_counter()-t
    samples=[]
    for probe in p.findall('ProbeBox'):
        row=[]
        for c in ['Ex','Ey','Ez']:
            a=[]
            for suffix in ['a','b']:
                times,q=r.time_series(probe.get('Name')+suffix,c)
                a.append(np.asarray(q).ravel())
            row.append(np.mean(a,axis=0))
        samples.append(np.array(row).T)
    elapsed=time.perf_counter()-t
    print(r.stats,elapsed,flush=True)
    path=work/state/'light'
    path.mkdir(exist_ok=True)
    np.savez_compressed(path/'series.npz',times=times,field=samples)
    (path/'elapsed.json').write_text(json.dumps(dict(elapsed=elapsed,sim=simtime,stats=r.stats),default=str))
if __name__=='__main__':
    print(ls.devices())
    for state in sys.argv[1:] or states:run(state,os.environ.get('LIGHTSIM_DEVICE','metal:0'))
