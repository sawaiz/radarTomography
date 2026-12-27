"""Finite-difference benchmark for a dual-feed tile or four-disk board.
Run from the project root. Each output directory is used only once.
"""
import argparse
import json
from pathlib import Path
import platform
import time
import numpy as np
from openEMS import openEMS
from CSXCAD import ContinuousStructure

D = 60 / np.tan(np.pi / 32)
F = np.arange(2100, 2781) * 1e6


def run(a):
    t0 = time.time()
    path = Path(a.output).resolve()
    path.mkdir(parents=True, exist_ok=False)
    count = 4 if a.scene=='board' else 1
    if a.tx>count*2: raise ValueError('Missing port')
    d=0
    sim = openEMS(NrTS=a.steps, EndCriteria=a.end)
    sim.SetGaussExcite(2.44e9, .44e9)
    sim.SetBoundaryCond(['PML_8'] * 6)
    cs = ContinuousStructure()
    sim.SetCSX(cs)
    mesh = cs.GetGrid()
    mesh.SetDeltaUnit(.001)
    pec = cs.AddMetal("PEC")
    fr4 = cs.AddMaterial('trialFR4', epsilon=a.er,
                        kappa=2*np.pi*2.44e9*8.8541878128e-12*a.er*a.loss)
    # Symmetric grid includes +/-feed exactly. Adding feed lines to an
    # unrelated uniform grid could introduce CFL-limiting slivers.
    step = a.raster or a.feed / a.div
    half = int(np.ceil(17 / step))
    centers = (np.arange(count)-(count-1)/2)*a.pitch
    length = 125 if count==4 else 25
    mesh.AddLine('x', [-a.box,-25,25,a.box])
    mesh.AddLine('y', [-length-85,-length,length,length+85])
    local = np.arange(-half,half+1)*step
    if a.raster:
        local = np.unique(np.round(np.r_[local, -6.3,-5.4,-4.5,4.5,5.4,6.3],9))
    if a.square:
        edge=a.square/2
        assert a.feed<edge and edge<half*step
        local=np.sort(np.r_[local[abs(abs(local)-edge)>.4*step],-edge,edge])
    local=np.round(local,9)
    mesh.AddLine('x',local)
    for y in centers: mesh.AddLine('y',np.round(local+y,9))
    mesh.AddLine('z', [-a.box,a.box])
    phi = np.arange(128)*2*np.pi/128
    disk = .5*a.diameter*np.array([np.cos(phi), np.sin(phi)])
    ports = []
    rear = -a.thickness
    fr4.AddBox(start=[-25,-length,rear],stop=[25,length,0],priority=1)
    pec.AddBox(start=[-25,-length,rear],stop=[25,length,rear],priority=3)
    mesh.AddLine('z', np.linspace(rear,0,a.layers+1))
    for y in centers:
        if a.square:
            pec.AddBox(start=[-edge,y-edge,0],stop=[edge,y+edge,0],priority=4)
        else:
            pec.AddPolygon((disk+[[0],[y]]).tolist(),'z',0,priority=4)
        for xy in ([a.feed,round(float(y),9)],[0,round(float(y-a.feed),9)]):
            i=len(ports)+1
            ports.append(sim.AddLumpedPort(i,50,xy+[rear],xy+[0.],'z',float(i==a.tx),priority=5))
    mesh.SmoothMeshLines('all', a.air, 1.4)
    lines = [np.array(mesh.GetLines(ax)) for ax in 'xyz']
    for y in centers:
        for x,v in [(a.feed,y),(0,y-a.feed)]:
            assert min(abs(lines[0]-x))<1e-7 and min(abs(lines[1]-v))<1e-7
    shape = [len(g) for g in lines]
    print('Grid', shape, 'minimum steps', [np.diff(g).min() for g in lines], flush=True)
    assert min(np.diff(g).min() for g in lines) > .15
    meta = dict(vars(a), grid=shape, host=platform.node(), pitch_mm=a.pitch)
    (path/'setup.json').write_text(json.dumps(meta, indent=2))
    if a.pattern:
        if count>1:
            raise ValueError('Pattern is for an isolated tile')
        nf = sim.CreateNF2FFBox(frequency=[2.442e9])
    cs.Write2XML(str(path/'geometry.xml'))
    sim.Run(str(path), cleanup=False, numThreads=a.threads, dump_statistics=True)
    for p in ports:
        p.CalcPort(str(path), F, ref_impedance=50)
    inc, ref, volts, amps = [np.column_stack([getattr(p, name) for p in ports])
                             for name in ('uf_inc','uf_ref','uf_tot','if_tot')]
    drive = inc[:, a.tx-1]
    assert np.min(abs(drive)) > 1e-6*np.max(abs(drive))
    s = ref / drive[:,None]
    assert np.isfinite(s).all()
    # Raw time-domain voltage and current samples are retained in port_ut*
    # and port_it*, including their separate (staggered) timestamps.
    np.savez_compressed(path/'column.npz', f_Hz=F, tx=a.tx, S_rx=s,
                        incident=inc, reflected=ref, voltage=volts, current=amps,
                        x_mm=lines[0], y_mm=lines[1], z_mm=lines[2])
    sdb = 20*np.log10(abs(s[:,a.tx-1]))
    print('Minimum MHz/dB', F[sdb.argmin()]/1e6, sdb.min(),
          '2442 MHz', s[342], 'elapsed seconds', time.time()-t0, flush=True)
    if a.pattern:
        theta = np.arange(0., 181., 3.)
        az = np.arange(0., 361., 3.)
        ff = nf.CalcNF2FF(str(path), 2.442e9, theta, az, center=[0,0,0])
        np.savez_compressed(path/'pattern.npz', theta_deg=theta, phi_deg=az,
                            E_theta=ff.E_theta[0], E_phi=ff.E_phi[0],
                            Dmax=ff.Dmax[0], Prad=ff.Prad[0], Pinc=ports[0].P_inc[342])


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('scene', choices=['tile','board'])
    ap.add_argument('output')
    ap.add_argument('--tx', type=int, choices=range(1,9), default=1)
    ap.add_argument('--thickness', type=float,default=1.2)
    ap.add_argument('--div', type=int, default=3, help='cells per feed offset')
    ap.add_argument('--raster',type=float,help='fixed common lateral spacing for comparison')
    ap.add_argument('--layers', type=int, default=3)
    ap.add_argument('--box', type=float, default=110.)
    ap.add_argument('--air', type=float, default=5.)
    ap.add_argument('--feed', type=float, default=5.4)
    ap.add_argument('--pitch',type=float,default=61.4)
    ap.add_argument('--square',type=float,help='side in mm, overrides diameter')
    ap.add_argument('--diameter', type=float, default=33.3)
    ap.add_argument('--er', type=float, default=4.3)
    ap.add_argument('--loss', type=float, default=.018)
    ap.add_argument('--end', type=float, default=1e-6)
    ap.add_argument('--steps', type=int, default=50000)
    ap.add_argument('--threads', type=int, default=4)
    ap.add_argument('--pattern', action='store_true')
    run(ap.parse_args())
