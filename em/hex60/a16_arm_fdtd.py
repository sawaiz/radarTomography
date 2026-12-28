"""Chimera low-band A16 system check. Dimensions in millimetres. Ports H,V interleaved."""
import numpy as np
from pathlib import Path
import time,sys,json
PITCH=64.4*np.sqrt(3)/2
R=64.4/(2*np.sin(np.pi/16))+16.37
FREQ=np.arange(2400,2481,dtype=float)*1e6

def grid(inner,outer):
    a=np.r_[np.arange(0,inner+.01,1.5),inner+2.,np.arange(inner+4.5,outer,2.5)]
    a=np.r_[a,a[-1]+3.,a[-1]+7+np.arange(15)*5.]
    return np.r_[-a[:0:-1],a]
X=grid(57,193)
Z=grid(129,241)
def snap(g,x):
    return float(g[np.argmin(abs(g-x))])

def forearm(cs,scene):
    if scene=='empty':return
    tissues=[cs.AddMaterial(name,epsilon=e,kappa=s) for name,e,s in
             [('Skin',38.018,1.459),('Fat',10.824,.267),('Muscle',52.742,1.732),('Cortex',11.387,.392)]]
    t=np.arange(48)*np.pi/24
    for z1,z2 in zip(Z[:-1],Z[1:]):
        z=(z1+z2)*.5
        if abs(z)>125:continue
        w=39+.062*z+3*np.cos(z/55);h=32+.052*z
        rot=.42+.003*z
        c,s=np.cos(rot),np.sin(rot)
        def ellipse(u,v,rx,ry,m):
            a=u+rx*np.cos(t);b=v+ry*np.sin(t)
            p=np.array([5+.055*z+c*a-s*b,-4+4*np.sin(z/65)+s*a+c*b])
            tissues[m].AddLinPoly(p.tolist(),'z',float(z1),float(z2-z1),priority=2+m)
        for m,d in enumerate([0,2,7]):
            ellipse(0,0,w*(1-d/h),h-d,m)
        if scene=='arm':
            ellipse(-13-.014*z,3,7.8,7.8,3)
            ellipse(14,-4+.024*z,8.6,8.6,3)

def tile(sim,pec,num,tx):
    row,slot=divmod(num,16)
    angle=(slot+.5*(row%2))*np.pi/8
    n=np.array([np.cos(angle),np.sin(angle)])
    t=np.array([n[1],-n[0]])
    z=(row-3.5)*PITCH
    d=int(np.argmax(abs(n)));q=1-d
    # Trace the PEC cross-section on the Yee mesh with connected, axis-aligned facets.
    def xyz(u,v,h):
        return [u,v,h] if d==0 else [v,u,h]
    def extent(af,u):
        return (af-abs(u))/np.sqrt(3)
    feeds=[]
    for gap,width,hole in [(0,58.8,0),(5.8,42,22),(14.735,42,22)]:
        r=R-gap
        lo,hi=sorted([snap(X,r*n[q]-width*.5*t[q]),snap(X,r*n[q]+width*.5*t[q])])
        lines=X[(X>=lo)&(X<=hi)]
        def coord(v):
            return (v-r*n[q])/t[q]
        def major(v):
            return snap(X,(r-v*n[q])/n[d])
        def piece(a,b,u):
            u=min(abs(u),width/2)
            top=extent(width,u)
            cut=extent(hole,u) if hole and u<hole*.5 else 0
            for z0,z1 in ([(-top,-cut),(cut,top)] if cut else [(-top,top)]):
                z0,z1=snap(Z,z+z0),snap(Z,z+z1)
                if z1>z0:pec.AddBox(start=xyz(min(a[0],b[0]),min(a[1],b[1]),z0),
                                    stop=xyz(max(a[0],b[0]),max(a[1],b[1]),z1),priority=10)
        prev=None
        for a,b in zip(lines[:-1],lines[1:]):
            m=major((a+b)*.5)
            piece((m,float(a)),(m,float(b)),coord((a+b)*.5))
            if prev is not None and m!=prev:piece((prev,float(a)),(m,float(a)),coord(a))
            prev=m
        if gap<6:
            feeds.append([float(lines[np.argmin(abs(lines-(R*n[q]+u*t[q])))]) for u in [16,0]])
    result=[]
    for pol in [0,1]:
        v=feeds[1][pol]
        # At a stair corner the closest point of the conductive facet is the port terminal.
        def terminal(r,outer):
            vals=[snap(X,(r-(v+delta)*n[q])/n[d]) for delta in [-1.25,1.25]]
            return sorted(vals,key=lambda val:val*n[d])[0 if outer else -1]
        a=terminal(R,True);b=terminal(R-5.8,False)
        if a==b:raise ValueError((num,pol,v,a,b))
        h=snap(Z,z+16*pol)
        pid=2*num+pol
        result.append(sim.AddLumpedPort(pid+1,50,xyz(a,v,h),xyz(b,v,h),'xy'[d],pid==tx,priority=20))
    return result

def run(scene,tx=128,steps=8000,recover=False):
    if sys.platform=='win32':
        import ctypes
        for lib in ['ucrtbase','msvcrt']:
            print(lib,ctypes.CDLL(lib)._setmaxstdio(2048),flush=True)
    from CSXCAD import ContinuousStructure
    from openEMS import openEMS
    path=Path(f'{scene}_p{tx}').resolve()
    path.mkdir(exist_ok=recover)
    t0=time.time()
    sim=openEMS(NrTS=steps,EndCriteria=1e-4)
    sim.SetGaussExcite(2.44e9,0.85e9)
    sim.SetBoundaryCond(['PML_8']*6)
    cs=ContinuousStructure()
    sim.SetCSX(cs)
    mesh=cs.GetGrid()
    mesh.SetDeltaUnit(.001)
    for axis,g in zip('xyz',[X,X,Z]):mesh.AddLine(axis,g)
    gridshape=[len(X),len(X),len(Z)]
    print(scene,gridshape,np.prod(gridshape),'TX',tx,flush=True)
    pec=cs.AddMetal('TilePEC')
    ports=[]
    for i in range(128):ports.extend(tile(sim,pec,i,tx))
    forearm(cs,scene)
    if not recover:
        cs.Write2XML(str(path/'geometry.xml'))
        print('Setup seconds',time.time()-t0,flush=True)
        sim.Run(str(path),cleanup=False,numThreads=4,dump_statistics=False)
        elapsed=time.time()-t0
    else:
        import re
        elapsed=float(re.search(r'FDTD wall ([0-9.]+)',Path(scene+'.log').read_text()).group(1))
    print('FDTD wall',elapsed,flush=True)
    valid=[]
    for i,port in enumerate(ports):
        try:port.CalcPort(str(path),FREQ,ref_impedance=50)
        except FileNotFoundError:
            print('missing port index',i,flush=True)
            continue
        valid.append(i)
    assert tx in valid and len(valid)>=250
    inc=ports[tx].uf_inc
    assert np.min(abs(inc))>0
    s=np.stack([ports[j].uf_ref/inc for j in valid],axis=1)
    assert np.isfinite(s).all()
    np.savez_compressed(path/'column.npz',f_Hz=FREQ,S=s,valid=valid,incident=inc,tx=tx,elapsed=elapsed)
    print('Done',scene,elapsed,'S11 dB',20*np.log10(abs(s[40,valid.index(tx)])),flush=True)

if __name__=='__main__':
    run(sys.argv[1],recover='--recover' in sys.argv)
