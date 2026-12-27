"""OpenEMS check of the SAWAIZ 60 mm concentric antenna tile.

The model is an antenna-only check: hex FR4 board, ground plane, 2.4 GHz
annular ring and central 5 GHz hex patch, with four 50-ohm probe ports at the
PDF's trial H/V feed points.  It omits the C5, RF switches, matching,
magnetic coils, housing and feed routing.  It is intended to test the ring's
mode/resonance and the patch resonance, not to certify a module.

Run on Chimera from the project root (openEMS Python bindings):
  python em/hex60/antenna_sim.py <outdir> --band 2g4 --ring_outer 42 \
      --ring_inner 22 --patch 14 --excite 1 --end 1e-5 --steps 60000

For the adopted suspended-ring stack, pass --air_gap 5 --sub 1.6 --no_patch.
The FR4 annulus then sits 5 mm above the active board ground and the ring is
on its target-facing side.  This isolates the 2.4 GHz ring check; the 5 GHz
patch is driven on the active board below it and is checked separately.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np
from openEMS import openEMS
from CSXCAD import ContinuousStructure


def hex_points(af, off=0.0):
    rc = af / math.sqrt(3.0)
    pts = [(af / 2, rc / 2), (0, rc), (-af / 2, rc / 2),
           (-af / 2, -rc / 2), (0, -rc), (af / 2, -rc / 2)]
    return [
        [x * math.cos(off) - y * math.sin(off),
         x * math.sin(off) + y * math.cos(off)]
        for x, y in pts
    ]


def ring_trapezoids(outer_af, inner_af):
    outer = hex_points(outer_af)
    inner = hex_points(inner_af)
    return [[outer[i], outer[(i + 1) % 6], inner[(i + 1) % 6], inner[i]]
            for i in range(6)]


def run(a):
    out = Path(a.outdir).resolve()
    out.mkdir(parents=True, exist_ok=False)
    gap = a.air_gap
    sub = a.height
    z_ant = gap + sub
    sim = openEMS(NrTS=a.steps, EndCriteria=a.end)
    fcenter = 2.45e9 if a.band == "2g4" else 5.6e9
    fsweep = 0.60e9 if a.band == "2g4" else 1.2e9
    sim.SetGaussExcite(fcenter, fsweep)
    sim.SetBoundaryCond(["PML_8"] * 6)
    cs = ContinuousStructure()
    sim.SetCSX(cs)
    mesh = cs.GetGrid()
    mesh.SetDeltaUnit(1e-3)

    pec = cs.AddMetal("PEC")
    fr4 = cs.AddMaterial("FR4", epsilon=a.er, kappa=2 * np.pi * 2.44e9 * 8.8541878128e-12 * a.er * a.loss)

    # Board: hex FR4 slab and full hex ground; antenna copper at z=z_ant.
    # With air_gap > 0 this is the passive antenna board held above the
    # active-board ground (the adopted suspended-ring configuration).
    board = hex_points(a.board)
    # AddLinPoly takes the two coordinate arrays as a pair (x-list, y-list),
    # unlike AddPolygon which takes an (N, 2) point list.
    fr4.AddLinPoly(list(zip(*board)), "z", gap, sub, priority=1)
    pec.AddPolygon(list(zip(*board)), "z", 0.0, priority=3)

    if not a.no_ring:
        ring = ring_trapezoids(a.ring_outer, a.ring_inner)
        for i, p in enumerate(ring, 1):
            pec.AddPolygon(list(zip(*p)), "z", z_ant, priority=4)
    if not a.no_patch:
        pec.AddPolygon(list(zip(*hex_points(a.patch))), "z", z_ant, priority=4)

    feeds = {
        "2g4H": (16.0, 0.0),
        "2g4V": (0.0, 18.5),
        "5gH": (3.0, 0.0),
        "5gV": (0.0, 3.0),
    }
    names = [
        n for n in feeds
        if not (a.no_patch and n.startswith("5g"))
        and not (a.no_ring and n.startswith("2g4"))
    ]
    ports = []
    excited = a.excite_name or names[a.excite - 1]
    excite_col = names.index(excited)
    for i, name in enumerate(names, 1):
        x, y = feeds[name]
        excite = (name == excited)
        ports.append(sim.AddLumpedPort(i, 50, [x, y, 0], [x, y, z_ant], "z",
                                       excite, priority=5))

    # Mesh: 1 mm in the board plane, with explicit feed coordinates; z is
    # refined through the 1.2906 mm substrate.  Keep a generous air box.
    for axis in ("x", "y"):
        lines = list(np.arange(-45.0, 45.01, a.mesh_step))
        lines += [x for x, _ in feeds.values()] + [0.0]
        mesh.AddLine(axis, sorted(set(lines)))
    zlines = [-25.0, -5.0, 0.0, z_ant, 25.0]
    if gap:
        zlines += [gap]
    zlines += [gap + sub * t for t in (0.2, 0.4, 0.6, 0.8)]
    mesh.AddLine("z", sorted(set(zlines)))
    mesh.SmoothMeshLines("all", 1.4, 2.0)

    (out / "setup.json").write_text(json.dumps({
        **vars(a),
        "feeds": feeds,
        "port_names": names,
        "fr4_thickness_mm": sub,
        "air_gap_to_active_ground_mm": gap,
        "patch_present": not a.no_patch,
        "ring_present": not a.no_ring,
        "note": "antenna-only; coils, components, switches, matching and housing omitted",
    }, indent=2))
    cs.Write2XML(str(out / "geometry.xml"))
    sim.Run(str(out), cleanup=False, numThreads=a.threads, dump_statistics=True)

    f = np.linspace(fcenter - fsweep / 2, fcenter + fsweep / 2, 801)
    for p in ports:
        p.CalcPort(str(out), f, ref_impedance=50)
    inc = np.column_stack([p.uf_inc for p in ports])
    ref = np.column_stack([p.uf_ref for p in ports])
    drive = inc[:, excite_col]
    s = ref / drive[:, None]
    np.savez_compressed(out / "ports.npz", f_Hz=f, port_names=names,
                        S=s, incident=inc, reflected=ref)
    sdb = 20 * np.log10(np.maximum(abs(s[:, excite_col]), 1e-15))
    imin = int(np.argmin(sdb))
    summary = {
        "band": a.band, "excite_port": excited,
        "port_names": names,
        "f_min": [float(f.min()), float(f.max())],
        "min_S11_dB": float(sdb[imin]), "min_S11_Hz": float(f[imin]),
        "S11_at_2440_dB": None,
        "geometry": {
            k: getattr(a, k)
            for k in ("board", "height", "air_gap", "ring_outer", "ring_inner")
        },
        "patch_present": not a.no_patch,
        "ring_present": not a.no_ring,
    }
    # Save the nearest 2.44 GHz value when it is in-band.
    i244 = int(np.argmin(abs(f - 2.44e9))) if f.min() <= 2.44e9 <= f.max() else None
    if i244 is not None:
        summary["S11_at_2440_dB"] = float(20 * np.log10(max(abs(s[i244, excite_col]), 1e-15)))
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("outdir")
    ap.add_argument("--band", choices=["2g4", "5g"], default="2g4")
    ap.add_argument("--excite", type=int, choices=[1, 2, 3, 4], default=1)
    ap.add_argument("--excite_name", default=None)
    ap.add_argument("--board", type=float, default=60.0)
    ap.add_argument("--height", type=float, default=1.2906)
    ap.add_argument("--air_gap", type=float, default=0.0)
    ap.add_argument("--ring_outer", type=float, default=42.0)
    ap.add_argument("--ring_inner", type=float, default=22.0)
    ap.add_argument("--patch", type=float, default=14.0)
    ap.add_argument("--no_patch", action="store_true")
    ap.add_argument("--no_ring", action="store_true")
    ap.add_argument("--er", type=float, default=4.3)
    ap.add_argument("--loss", type=float, default=0.018)
    ap.add_argument("--end", type=float, default=1e-5)
    ap.add_argument("--steps", type=int, default=60000)
    ap.add_argument("--threads", type=int, default=6)
    ap.add_argument("--mesh_step", type=float, default=1.0)
    run(ap.parse_args())
