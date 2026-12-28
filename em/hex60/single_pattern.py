"""Isolated A16 tile. Run with Chimera openEMS Python, single_pattern.py low or high."""
import sys
from pathlib import Path
import numpy as np
from openEMS import openEMS
from CSXCAD import ContinuousStructure
from antenna_sim import hex_points, ring_trapezoids


def solve(band):
    f = {'low': 2.44e9, 'high': 5.80e9}[band]
    path = Path(band).resolve()
    path.mkdir(exist_ok=False)
    sim = openEMS(NrTS=25000, EndCriteria=1e-4)
    sim.SetGaussExcite(f, 1.3e9)
    sim.SetBoundaryCond(['PML_8'] * 6)
    cs = ContinuousStructure()
    sim.SetCSX(cs)
    mesh = cs.GetGrid()
    mesh.SetDeltaUnit(1e-3)
    metal = cs.AddMetal('PEC')
    fr4 = cs.AddMaterial('FR4', epsilon=4.3, kappa=2*np.pi*f*8.854e-12*4.3*.018)
    fr4.AddLinPoly(list(zip(*hex_points(60))), 'z', -1.6, 1.6, priority=1)
    for af, z in [(58.8, -1.2906), (13, 0)]:
        metal.AddPolygon(list(zip(*hex_points(af))), 'z', z, priority=3)
    for p in ring_trapezoids(44, 17):
        metal.AddPolygon(list(zip(*p)), 'z', 0, priority=3)
    for z in [5., 13.935]:
        for p in ring_trapezoids(60, 22):
            fr4.AddLinPoly(list(zip(*p)), 'z', z, .8, priority=1)
        for p in ring_trapezoids(42, 22):
            metal.AddPolygon(list(zip(*p)), 'z', z+.8, priority=3)
    tx = 1 if band == 'low' else 3
    ports = []
    for i, (x, y) in enumerate([(16,0),(0,16),(3,0),(0,3)], 1):
        a,b = (0.,5.8) if i < 3 else (-1.2906,0.)
        ports.append(sim.AddLumpedPort(i, 50, [x,y,a], [x,y,b], 'z', i == tx, priority=5))
    for axis in ['x', 'y']:
        mesh.AddLine(axis, [-80., *np.arange(-35.,36.), 80.])
    mesh.AddLine('z', [-54., -1.6,-1.2906,-.65,0.,5.,5.4,5.8,13.935,14.335,14.735,69.])
    mesh.SmoothMeshLines('all', 3., 1.45)
    nf = sim.CreateNF2FFBox(frequency=[f])
    cs.Write2XML(str(path/'geometry.xml'))
    sim.Run(str(path), cleanup=False, numThreads=2, dump_statistics=True)
    theta = np.arange(0.,181.,3.)
    phi = np.arange(0.,361.,3.)
    ff = nf.CalcNF2FF(str(path), f, theta, phi, center=[0,0,0])
    port = ports[tx-1]
    port.CalcPort(str(path), np.array([f]))
    np.savez_compressed(path/'pattern.npz', theta_deg=theta, phi_deg=phi, freq=f,
                        E_theta=ff.E_theta[0], E_phi=ff.E_phi[0],
                        Dmax=ff.Dmax[0], Prad=ff.Prad[0], Pinc=port.P_inc[0],
                        reflection=port.uf_ref[0]/port.uf_inc[0])


if __name__ == '__main__':
    solve(sys.argv[1])
