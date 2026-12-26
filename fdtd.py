"""Finite-difference benchmark for the Rev D disk and the opposing 1/17 pair.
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
    if a.tx == 2 and a.scene == 'single':
        raise ValueError('A single patch only has port 1')
    pair = a.scene != 'single'
    d = D if pair else 0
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
    step = a.feed / a.div
    half = int(np.ceil(17 / step))
    for axis in 'xy':
        mesh.AddLine(axis, [-a.box, -29.5, 29.5, a.box])
        mesh.AddLine(axis, np.arange(-half, half+1)*step)
    mesh.AddLine('z', [-a.box, d+a.box])
    phi = np.arange(128)*2*np.pi/128
    disk = .5*a.diameter*np.array([np.cos(phi), np.sin(phi)])
    ports = []
    for i, (z, sign) in enumerate([(0., 1), (d, -1)][:1+int(pair)], start=1):
        rear = z-sign*1.6
        lo, hi = sorted((rear, z))
        fr4.AddBox(start=[-29.5,-29.5,lo], stop=[29.5,29.5,hi], priority=1)
        pec.AddBox(start=[-29.5,-29.5,rear], stop=[29.5,29.5,rear], priority=3)
        pec.AddPolygon(disk.tolist(), 'z', z, priority=4)
        mesh.AddLine('z', np.linspace(lo, hi, a.layers+1))
        # Local x is tile right from behind, local y is up. Rotate about y.
        xy = [sign*a.feed, -a.feed]
        ports.append(sim.AddLumpedPort(i, 50, xy+[rear], xy+[z], 'z',
                                      float(i == a.tx), priority=5))
    if pair:
        mesh.AddLine('z', d/2+np.arange(-6,7)*1.9)
    if a.scene == 'sphere':
        pec.AddSphere(center=[0,0,d/2], radius=10, priority=5)
    mesh.SmoothMeshLines('all', a.air, 1.4)
    lines = [np.array(mesh.GetLines(ax)) for ax in 'xyz']
    shape = [len(g) for g in lines]
    print('Grid', shape, 'minimum steps', [np.diff(g).min() for g in lines], flush=True)
    for g in lines[:2]:
        for feed in (a.feed, -a.feed):
            assert min(abs(g-feed)) < 1e-8
    assert min(np.diff(g).min() for g in lines) > .15
    meta = dict(vars(a), grid=shape, host=platform.node(), diameter_ring_mm=D)
    (path/'setup.json').write_text(json.dumps(meta, indent=2))
    if a.pattern:
        if pair:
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
    ap.add_argument('scene', choices=['single','empty','sphere'])
    ap.add_argument('output')
    ap.add_argument('--tx', type=int, choices=[1,2], default=1)
    ap.add_argument('--div', type=int, default=2, help='cells per 3.8 mm')
    ap.add_argument('--layers', type=int, default=3)
    ap.add_argument('--box', type=float, default=110.)
    ap.add_argument('--air', type=float, default=5.)
    ap.add_argument('--feed', type=float, default=3.8)
    ap.add_argument('--diameter', type=float, default=33.3)
    ap.add_argument('--er', type=float, default=4.3)
    ap.add_argument('--loss', type=float, default=.018)
    ap.add_argument('--end', type=float, default=1e-6)
    ap.add_argument('--steps', type=int, default=50000)
    ap.add_argument('--threads', type=int, default=4)
    ap.add_argument('--pattern', action='store_true')
    run(ap.parse_args())
