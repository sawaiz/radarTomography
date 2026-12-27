"""Equation-first design of the next-generation SAWAIZ C5 unit cell.

This study resolves the supplied 60 mm PDF into a physically consistent
concentric tile:

* 60 mm board / 64 mm housing is the **selected** A16 geometry; 56 mm board /
  60 mm housing is the retained compact fallback.
* the 5.8 GHz patch is driven on the active board, inside the ring hole;
* the 2.4 GHz 42/22 ring is on a 0.8 mm FR4 carrier held 5 mm above the
  active-board ground.  The air gap is part of the antenna: it lowers the
  effective permittivity enough for the ring's fundamental n=1 broadside mode;
* a second, correctly coupled ring is optional and is what widens the band to
  80 MHz at -10 dB;
* the 3-turn TX and 5-turn RX use the measured layer offsets.  The 60 mm rim
  fits a 0.8 mm RX trace, selected for the coil-noise-limited case.  The PDF's
  0.18 mm RX trace maximises raw area but has the worst coil-noise FOM; the
  trace width remains conditional on the measured receive preamplifier noise.

Only the ring carrier geometry, scalar/quasi-static fits and openEMS ring
checks are first-principles/numerical results.  Gain, pattern, dual-band
coexistence, the final matching transitions and coil-to-coil coupling remain
open.  Run from the project root with the Python environment in README.

  .venv/bin/python sawaiz_ideal_design.py
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.optimize import differential_evolution
from scipy.sparse import coo_matrix, lil_matrix
from scipy.sparse.linalg import eigsh, spsolve

import hex_analysis as h
from sawaiz_60mm_study import hex_area, mask_hex

OUT = Path("results/sawaiz_ideal_design")
OPENEMS = OUT / "openems_validation.json"
SQRT3 = math.sqrt(3)
N = 16
CU_RHO = 1.72e-8          # ohm m
CU_THICKNESS = 35e-6      # 1 oz outer copper
MU0 = 4e-7 * math.pi


# ------------------------------------------------------------------ ring modes
def annular_modes(outer=42.0, inner=22.0, hg=0.15, half=45.0, k=7):
    """Scalar Neumann annular-ring eigenpairs and their azimuthal numbers."""
    n = int(2 * half / hg)
    xs = (np.arange(n) + 0.5) * hg - half
    X, Y = np.meshgrid(xs, xs, indexing="ij")
    outer_mask = (np.abs(X) <= outer / 2) & \
                 (np.abs(Y) <= outer / SQRT3 - np.abs(X) / SQRT3)
    inner_mask = (np.abs(X) <= inner / 2) & \
                 (np.abs(Y) <= inner / SQRT3 - np.abs(X) / SQRT3)
    mask = outer_mask & ~inner_mask
    idx = -np.ones(mask.shape, int)
    idx[mask] = np.arange(mask.sum())
    rows, cols, vals = [], [], []
    deg = np.zeros(mask.shape)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nb = np.roll(mask, shift=(-dy, -dx), axis=(0, 1))
        valid = mask & nb
        jj = np.roll(idx, shift=(-dy, -dx), axis=(0, 1))
        deg[mask] += (nb & mask)[mask]
        rows.append(idx[valid])
        cols.append(jj[valid])
        vals.append(-np.ones(valid.sum()))
    rows.append(idx[mask])
    cols.append(idx[mask])
    vals.append(deg[mask])
    A = coo_matrix((np.concatenate(vals), (np.concatenate(rows),
                                           np.concatenate(cols))),
                   shape=(mask.sum(), mask.sum())).tocsr()
    rng = np.random.default_rng(1)
    ev, vec = eigsh(A, k=k, sigma=-1e-3, which="LM", v0=rng.normal(size=mask.sum()),
                   tol=1e-10)
    order = np.argsort(ev.real)
    ev, vec = ev.real[order], vec[:, order]
    # constant mode is index 0.  Label the first three modes in each
    # degenerate pair by the dominant angular harmonic m of the copper field.
    copper_xy = np.column_stack([X[mask], Y[mask]])
    phi = np.arctan2(copper_xy[:, 1], copper_xy[:, 0])
    radial = np.hypot(copper_xy[:, 0], copper_xy[:, 1])
    keep = radial > np.quantile(radial, .5)
    labels = []
    for j in range(k):
        v = vec[:, j] / np.max(np.abs(vec[:, j]))
        cs = [np.mean(v[keep] * np.exp(-1j * m * phi[keep])) for m in range(5)]
        labels.append(int(np.argmax(np.abs(cs))))
    return xs, idx, mask, ev, vec, labels


def feed_rank(vec, idx, mask, xs, pair):
    """Singular values of H/V feed coupling into a degenerate mode pair."""
    feeds = [(16.0, 0.0), (0.0, 16.0)]
    F = np.zeros((2, 2))
    for r, (x, y) in enumerate(feeds):
        ix, iy = int(np.argmin(abs(xs - x))), int(np.argmin(abs(xs - y)))
        cell = idx[ix, iy]
        if cell < 0:
            raise ValueError("feed point is outside the copper ring")
        F[r, :] = [vec[cell, p] for p in pair]
    sv = np.linalg.svd(F, compute_uv=False)
    return sv, F


# ------------------------------------------------- quasi-static air-gap loading
@lru_cache(maxsize=None)
def microstrip_eps(width_mm=10.0, t_fr4_mm=0.8, air_gap_mm=5.0,
                   er=4.3, dx=0.05, margin=8.0, topmargin=8.0):
    """2-D finite-difference quasi-static epsilon_eff for a suspended strip.

    The strip is at z=0 on an FR4 slab t thick, with an air gap g to the
    ground.  The capacitance with all air is computed on the same grid, so
    the fringing field is included.  This is the electrostatic transmission-
    line model used to choose the stack, not a full-wave result.
    """
    xmin, xmax = -(width_mm / 2 + margin), width_mm / 2 + margin
    zmin, zmax = -(t_fr4_mm + air_gap_mm), topmargin
    nx = int(round((xmax - xmin) / dx)) + 1
    nz = int(round((zmax - zmin) / dx)) + 1
    xs = np.linspace(xmin, xmax, nx)
    zs = np.linspace(zmin, zmax, nz)

    def energy(er_value):
        n = nx * nz
        A = lil_matrix((n, n))
        b = np.zeros(n)

        def at(i, k):
            return i * nz + k

        for i in range(nx):
            for k in range(nz):
                p = at(i, k)
                if k == 0:
                    A[p, p] = 1.0
                    continue
                if abs(zs[k]) <= dx / 2 and abs(xs[i]) <= width_mm / 2:
                    A[p, p] = 1.0
                    b[p] = 1.0
                    continue
                diag = 0.0
                for di, dk in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ii, kk = i + di, k + dk
                    if not (0 <= ii < nx and 0 <= kk < nz):
                        continue
                    zmid = (zs[k] + zs[kk]) / 2
                    eps = er_value if (-t_fr4_mm < zmid < 0) else 1.0
                    A[p, at(ii, kk)] = eps
                    diag -= eps
                A[p, p] = diag
        V = spsolve(A.tocsr(), b).reshape(nx, nz)
        dVx = (V[1:, :] - V[:-1, :]) / dx
        dVz = (V[:, 1:] - V[:, :-1]) / dx
        eps_x = np.where((zs[None, :] > -t_fr4_mm) & (zs[None, :] < 0),
                         er_value, 1.0)
        zmid = (zs[:-1] + zs[1:]) / 2
        eps_z = np.where((zmid[None, :] > -t_fr4_mm) & (zmid[None, :] < 0),
                         er_value, 1.0)
        return float(np.sum(eps_x * dVx ** 2) * dx ** 2 +
                     np.sum(eps_z * dVz ** 2) * dx ** 2)

    return energy(er) / energy(1.0)


def make_figure(summary):
    """Technical layout, exploded stack and matched-bandwidth estimates."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon, Rectangle
    from matplotlib.path import Path as MplPath
    from matplotlib.patches import PathPatch

    def hexagon(af):
        rc = af / SQRT3
        return np.array([[af / 2, rc / 2], [0, rc], [-af / 2, rc / 2],
                         [-af / 2, -rc / 2], [0, -rc], [af / 2, -rc / 2],
                         [af / 2, rc / 2]])

    def hex_ring(ax, outer, inner, **kw):
        po, pi = hexagon(outer), hexagon(inner)
        verts = np.vstack([po, pi])
        codes = ([MplPath.MOVETO] + [MplPath.LINETO] * 5 + [MplPath.CLOSEPOLY] +
                 [MplPath.MOVETO] + [MplPath.LINETO] * 5 + [MplPath.CLOSEPOLY])
        ax.add_patch(PathPatch(MplPath(verts, codes), **kw))

    s = summary
    d = s["magnetic_front_end"]["designs"]["signal_60_64"]
    fig = plt.figure(figsize=(15, 11))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.12, 1.0], hspace=.30, wspace=.20)
    ink, teal, orange, red, blue, grey = (
        "#17354b", "#00786e", "#ff9736", "#c83e2b", "#2d72b8", "#87949a")

    # ---------------------------------------------------------------- plan view
    ax = fig.add_subplot(gs[0, 0])
    ax.add_patch(Polygon(hexagon(60), closed=True, facecolor="#eef1f1",
                         edgecolor=ink, lw=1.3, label="60 mm active / carrier outline"))
    ax.add_patch(Polygon(hexagon(60), closed=True, facecolor="none",
                         edgecolor=grey, lw=.8, ls=(0, (6, 3))))
    # central aperture boundary is the ring inner edge
    hex_ring(ax, 42, 22, facecolor=orange, edgecolor=orange, lw=.8, alpha=.88,
             label="2.4 GHz ring 42 / 22 (suspended 5 mm)")
    ax.add_patch(Polygon(hexagon(13), closed=True, facecolor=teal,
                         edgecolor=teal, lw=.8, label="5.8 GHz patch 13 (active board)"))
    # Coils: target-facing TX on top, RX just inboard on the rear face.
    for i, a in enumerate(d["tx_centrelines_AF_mm"], 1):
        ax.plot(hexagon(a)[:, 0], hexagon(a)[:, 1], color=red, lw=1.0,
                label="TX 3 turns, 0.38 mm" if i == 1 else None)
    for i, a in enumerate(d["rx_centrelines_AF_mm"], 1):
        ax.plot(hexagon(a)[:, 0], hexagon(a)[:, 1], color=blue, lw=1.6,
                label="RX 5 turns, 0.8 mm" if i == 1 else None)
    # Feed markers.
    ax.plot([16], [0], "o", ms=5, mfc="white", mec=orange, mew=1.3)
    ax.plot([0], [-16], "o", ms=5, mfc="white", mec=orange, mew=1.3)
    ax.plot([0], [0], "o", ms=4, mfc=teal, mec="white", mew=.8)
    ax.annotate("22 mm central aperture\nfor the 5.8 GHz patch", (-11, 8), (-49, 17),
                fontsize=8, color=ink, arrowprops=dict(arrowstyle="->", color=ink, lw=.7),
                bbox=dict(facecolor="white", edgecolor="none", alpha=.78, pad=1.0))
    ax.annotate("2.4 GHz n=1 ring\n42 outer / 22 inner", (18, 15), (34, 29),
                fontsize=8, color=orange, arrowprops=dict(arrowstyle="->", color=orange, lw=.7))
    ax.annotate("5.8 GHz patch\n13 mm AF", (4, 4), (39, 4),
                fontsize=8, color=teal, arrowprops=dict(arrowstyle="->", color=teal, lw=.7))
    ax.annotate(f"ring–RX gap\n{d['ring_to_rx_annulus_AF_mm']:.2f} mm AF",
                (26, 0), (39, -14),
                fontsize=7.5, color=ink, arrowprops=dict(arrowstyle="->", color=ink, lw=.7))
    ax.text(35, -30, "board 60 / housing 64 mm\nair gap 5 mm / carrier 0.8 mm",
            fontsize=7.5, color=ink, ha="left", va="top")
    ax.set_xlim(-52, 57); ax.set_ylim(-40, 42); ax.set_aspect("equal")
    ax.set_xlabel("x (mm)"); ax.set_ylabel("y (mm)")
    ax.grid(alpha=.12); ax.legend(loc="lower left", fontsize=7, framealpha=.92)
    ax.set_title("(a) Plan: concentric apertures and rim coils", loc="left", fontsize=11, color=ink)

    # ----------------------------------------------------------- exploded stack
    ax = fig.add_subplot(gs[0, 1])
    # active board and its ground plane
    ax.add_patch(Rectangle((-30, -1.6), 60, 1.6, facecolor="#d9dfe1", edgecolor=ink, lw=.8))
    ax.plot([-30, 30], [0, 0], color=ink, lw=1.4)
    ax.plot([-30, 30], [-1.2906, -1.2906], color=grey, lw=.8, ls="--")
    ax.text(-29, -2.5, "F.Cu outward: C5, 2 × BGS12WN6, passives", fontsize=7.5, color=ink)
    ax.text(-29, .65, "B.Cu target face; In1 ground 1.2906 mm behind", fontsize=7.5,
            color=ink, bbox=dict(facecolor="white", edgecolor="none", alpha=.82, pad=1.0))
    # 5.8 patch on target face inside ring aperture
    ax.add_patch(Rectangle((-6.5, 0), 13, .40, facecolor=teal, edgecolor=teal, lw=.5))
    # carrier at 5 mm, with its 22 mm central aperture
    ax.add_patch(Rectangle((-30, 5), 19, .8, facecolor="#dce3e1", edgecolor=ink, lw=.8))
    ax.add_patch(Rectangle((11, 5), 19, .8, facecolor="#dce3e1", edgecolor=ink, lw=.8))
    # ring copper on top of the annular carrier
    for x0, x1 in ((-21, -11), (11, 21)):
        ax.add_patch(Rectangle((x0, 5.8), x1 - x0, .38, facecolor=orange,
                               edgecolor=orange, lw=.3))
    # TX and RX copper on the target-facing / rear carrier faces.
    for x in d["tx_centrelines_AF_mm"]:
        for sign in (-1, 1):
            ax.add_patch(Rectangle((sign * x / 2 - .19, 5.8), .38, .38,
                                   facecolor=red, edgecolor=red, lw=.3))
    for x in d["rx_centrelines_AF_mm"]:
        for sign in (-1, 1):
            ax.add_patch(Rectangle((sign * x / 2 - .4, 5.0), .8, .30,
                                   facecolor=blue, edgecolor=blue, lw=.3))
    # optional parasitic ring at ~8.1 mm above driven ring
    for x0, x1 in ((-21, -11), (11, 21)):
        ax.add_patch(Rectangle((x0, 13.9), x1 - x0, .20, facecolor="none",
                               edgecolor=orange, lw=1.1, ls=(0, (4, 3))))
    ax.annotate("optional second ring\n~8.1 mm above driven ring", (18, 14.0), (-29.5, 15.3),
                fontsize=7.5, color=orange, arrowprops=dict(arrowstyle="->", color=orange, lw=.7))
    ax.annotate("suspended carrier: 0.8 mm FR4\nring and TX on target face; RX on rear",
                (18, 5.8), (-29.5, 9.4), fontsize=7.2, color=ink,
                arrowprops=dict(arrowstyle="->", color=ink, lw=.7))
    ax.text(23.0, 6.25, "TX", fontsize=7.5, color=red)
    ax.text(23.0, 4.35, "RX", fontsize=7.5, color=blue)
    ax.annotate("", xy=(-24, 5), xytext=(-24, 0),
                arrowprops=dict(arrowstyle="<->", color=grey, lw=.8))
    ax.text(-23.2, 2.2, "5 mm air", fontsize=7.5, color=grey)
    ax.set_xlim(-31, 31); ax.set_ylim(-4.0, 16.5); ax.set_aspect("auto")
    ax.set_xlabel("radial section x (mm)"); ax.set_ylabel("z above active target face (mm)")
    ax.set_title("(b) Exploded section: air gap is part of the 2.4 GHz antenna", loc="left", fontsize=11, color=ink)
    ax.grid(alpha=.12)

    # ------------------------------------------------------------ bandwidth plot
    q_ring = summary["bandwidth"]["2g4"]["single_matched_Q"]
    q_patch = summary["bandwidth"]["5g8"]["single_matched_Q"]

    def band_panel(ax, label, f0, q, two, xlim, ylim, title, vline=None):
        f = np.linspace(xlim[0], xlim[1], 1401)
        single = h.s11_db(f, f0, f0, 0.0, Q=q)
        stacked = h.s11_db(f, two["f1_GHz"], two["f2_GHz"],
                           two["coupling_pF"], Q=q)
        ax.axvspan(*summary["bandwidth"][label]["band_GHz"], color="#ffdf9e", alpha=.55)
        ax.plot(f, single, color=teal, lw=1.5, label=f"single element, Q={q:.1f} (matched)")
        ax.plot(f, stacked, color=orange, lw=1.7, label="ideal two-pole stack")
        if vline is not None:
            ax.axvline(vline, color=blue, ls="--", lw=1.0, label="openEMS ring fit")
        ax.axhline(-10, color=grey, ls=":", lw=.9)
        ax.set_xlim(*xlim); ax.set_ylim(*ylim)
        ax.set_xlabel("Frequency (GHz)"); ax.set_ylabel("S11 (dB)")
        ax.set_title(title, loc="left", fontsize=11, color=ink)
        ax.grid(alpha=.18); ax.legend(fontsize=7, loc="lower left")

    ax = fig.add_subplot(gs[1, 0])
    band_panel(ax, "2g4", 2.44, q_ring, s["bandwidth"]["2g4"]["two_pole"],
               (2.35, 2.55), (-30, 1), "(c) 2.4 GHz: 80 MHz needs the stacked pair",
               vline=s["suspended_stack"]["openems_t0p8_gap5_resonance_GHz"])
    ax = fig.add_subplot(gs[1, 1])
    band_panel(ax, "5g8", 5.80, q_patch, s["bandwidth"]["5g8"]["two_pole"],
               (5.55, 6.05), (-30, 1), "(d) 5.8 GHz: 13 mm patch and optional stack")
    fig.suptitle("SAWAIZ C5 ideal concentric unit — equation-first design",
                 fontsize=15, fontweight="bold", color=ink, y=.985)
    fig.text(.5, .008,
             "Bandwidth curves are ideal matched 50 Ω single/two-pole estimates, not measured efficiencies. "
             "openEMS validates only the air-spaced ring carrier and is a 50 Ω unmatched probe.",
             ha="center", fontsize=8, color=ink)
    out = Path("renders/sawaiz_A16_ideal_stack.png")
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=190, bbox_inches="tight")
    plt.close(fig)
    return out


# ---------------------------------------------------------- two-pole estimate
def hex_band_edges(freq_ghz, s11_db, threshold=-10.0):
    ok = s11_db <= threshold
    idx = np.flatnonzero(ok)
    if not len(idx):
        return []
    edges = []
    start = prev = int(idx[0])
    for i in idx[1:]:
        i = int(i)
        if i == prev + 1:
            prev = i
        else:
            edges.append((float(freq_ghz[start]), float(freq_ghz[prev])))
            start = prev = i
    edges.append((float(freq_ghz[start]), float(freq_ghz[prev])))
    return edges


def two_pole(lo, hi, q):
    freq = np.arange(lo - .08, hi + .08, .0005)
    band = (freq >= lo) & (freq <= hi)

    def objective(p):
        return h.s11_db(freq, p[0], p[1], p[2], Q=q)[band].max()

    res = differential_evolution(objective, [(lo - .03, hi + .03),
                                             (lo - .03, hi + .03), (.01, 3.0)],
                                 seed=4, tol=1e-6, polish=True, maxiter=70)
    s = h.s11_db(freq, *res.x, Q=q)
    return {
        "f1_GHz": float(res.x[0]), "f2_GHz": float(res.x[1]),
        "coupling_pF": float(res.x[2]),
        "worst_in_band_dB": float(s[band].max()),
        "coverage_fraction_below_m10dB": float(np.mean(s[band] <= -10)),
        "minimum_dB": float(s.min()),
    }


# --------------------------------------------------------------- hexagonal coil
def hex_area_m2(af_mm):
    return SQRT3 / 2 * (af_mm / 1000.0) ** 2


def hex_perimeter_m(af_mm):
    return 2 * SQRT3 * af_mm / 1000.0


def coil_resistance(centrelines, trace_mm):
    return sum(CU_RHO * hex_perimeter_m(a) / (trace_mm / 1000.0 * CU_THICKNESS)
               for a in centrelines)


def hex_loop_B_on_axis(af_mm, z_mm):
    """Exact B_z at axial distance z from a flat hexagonal loop, per amp-turn."""
    r = af_mm / 2
    half_side = r * math.tan(math.pi / 6)
    a2 = r * r + z_mm * z_mm
    return (6 * MU0 * r / (4 * math.pi) * (2 * half_side) /
            (a2 * math.sqrt(a2 + half_side * half_side)))


def coil_geometry(board_af, wtx, gtx, wrx, grx, edge_clear=0.81,
                  edge_gap_af=0.4):
    """Across-flats centrelines and edges for a radial copper trace.

    A radial trace width w spans +/-w in across-flats units; adjacent turn
    centrelines differ by 2*(w+gap) in those units.  edge_gap_af is the
    projected gap between TX and RX copper; 0.4 mm across flats is 0.2 mm
    radial.
    """
    tx0 = board_af - 2 * edge_clear - wtx
    tx = [tx0 - 2 * i * (wtx + gtx) for i in range(3)]
    tx_inner = tx[-1] - wtx
    rx0 = tx_inner - edge_gap_af - wrx
    rx = [rx0 - 2 * i * (wrx + grx) for i in range(5)]
    return tx, tx_inner, rx, rx[-1] - wrx


def coil_metrics(board_af, housing_af, trace_tx, trace_rx,
                 z_tx_offset=5.8, z_rx_offset=5.0):
    tx, tx_inner, rx, rx_inner = coil_geometry(board_af, trace_tx, .16,
                                               trace_rx, .2)
    radius = housing_af / (2 * math.sin(math.pi / N))
    btx = sum(hex_loop_B_on_axis(a, radius - z_tx_offset) for a in tx)
    brx = sum(hex_loop_B_on_axis(a, radius - z_rx_offset) for a in rx)
    moment = sum(hex_area_m2(a) for a in rx)
    rtx = coil_resistance(tx, trace_tx)
    rrx = coil_resistance(rx, trace_rx)
    return {
        "board_AF_mm": board_af, "housing_AF_mm": housing_af,
        "ring_radius_mm": radius,
        "tx_centrelines_AF_mm": tx,
        "tx_inner_edge_AF_mm": tx_inner,
        "rx_centrelines_AF_mm": rx,
        "rx_inner_edge_AF_mm": rx_inner,
        "ring_to_rx_annulus_AF_mm": rx_inner - 42.0,
        "tx_trace_mm": trace_tx, "rx_trace_mm": trace_rx,
        "tx_trace_gap_mm": .16, "rx_trace_gap_mm": .2,
        "tx_copper_to_board_mm": 0.81,
        "tx_R_ohm": rtx, "rx_R_ohm": rrx,
        "tx_B_per_A_at_target_T": btx,
        "rx_turn_area_m2": moment,
        "snr_fom_current_A_to_Vm2_per_sqrtOhm": btx * moment / math.sqrt(rrx),
        "snr_fom_power_A_to_Vm2_per_sqrtOhm": btx / math.sqrt(rtx) * moment / math.sqrt(rrx),
        "assumptions": "1 oz copper; exact hex axial field; target on each module axis; coils at 5.8 mm (TX) and 5.0 mm (RX) in front of the active-board target face",
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    openems = json.loads(OPENEMS.read_text())
    ring_val = openems["ring_validation"]
    q_ring = ring_val["Q_fit"]
    q_patch = openems["patch_validation"]["meshes"]["0.5mm"]["Q_fit"]

    # Mode identification and feed rank.
    xs, idx, mask, ev, vec, labels = annular_modes()
    # Solid 31.1 mm reference on the same grid.
    X, Y = np.meshgrid(xs, xs, indexing="ij")
    solid_mask = (np.abs(X) <= 15.55) & \
                 (np.abs(Y) <= 31.1 / SQRT3 - np.abs(X) / SQRT3)
    solid_k = float(np.sqrt(max(h.eig_domain(solid_mask, .15, k=3)[1], 0)))
    ring_k = np.sqrt(np.maximum(ev[1:7], 0)) / .15
    ring_f = [2.479465952762322 * k / solid_k for k in ring_k]
    pair_labels = [sorted(labels[1:3]), sorted(labels[3:5]), sorted(labels[5:7])]
    pair_rank = []
    for pair in ((1, 2), (3, 4), (5, 6)):
        sv, F = feed_rank(vec, idx, mask, xs, pair)
        pair_rank.append({"mode_pair": [int(pair[0]), int(pair[1])],
                          "azimuthal_n": pair_labels[len(pair_rank)],
                          "H_V_feed_singular_values": sv.tolist(),
                          "rank": int(np.linalg.matrix_rank(F, tol=5e-2 * sv[0])),
                          "condition": float(sv[0] / sv[1]) if sv[1] else None})
    fn1 = ring_f[0]
    required_eps = h.ER * (fn1 / 2.44) ** 2

    # Suspended stack choice.
    eps_t08_g5 = microstrip_eps(10.0, .8, 5.0)
    eps_t16_g5 = microstrip_eps(10.0, 1.6, 5.0)
    quasi_t08 = fn1 * math.sqrt(h.ER / eps_t08_g5)
    quasi_t16 = fn1 * math.sqrt(h.ER / eps_t16_g5)
    gap_table = []
    for gap in (4.0, 5.0, 6.0, 7.0, 8.0):
        e = microstrip_eps(10.0, .8, gap)
        gap_table.append({"air_gap_mm": gap, "eps_eff_quasistatic": e,
                          "predicted_f_GHz": fn1 * math.sqrt(h.ER / e)})

    # Two-pole bandwidth estimates.
    bands = {}
    f24 = np.arange(2.20, 2.70, 0.0002)
    single24 = h.s11_db(f24, 2.44, 2.44, 0.0, Q=q_ring)
    bands["2g4"] = {
        "band_GHz": [2.400, 2.480],
        "single_matched_Q": q_ring,
        "single_-10dB_edges_GHz": hex_band_edges(f24, single24),
        "two_pole": two_pole(2.400, 2.480, q_ring),
    }
    f58 = np.arange(5.50, 6.10, 0.0005)
    single58 = h.s11_db(f58, 5.80, 5.80, 0.0, Q=q_patch)
    bands["5g8"] = {
        "band_GHz": [5.725, 5.875],
        "single_matched_Q": q_patch,
        "single_-10dB_edges_GHz": hex_band_edges(f58, single58),
        "two_pole": two_pole(5.725, 5.875, q_patch),
    }
    eps0_pf_per_mm = 8.8541878128e-3
    ring_area = hex_area(42.0) - hex_area(22.0)
    patch_area = hex_area(13.0)
    for label, area in (("2g4", ring_area), ("5g8", patch_area)):
        cc = bands[label]["two_pole"]["coupling_pF"]
        bands[label]["two_pole"]["equivalent_parallel_plate_gap_mm"] = (
            eps0_pf_per_mm * area / cc)

    # Coils: baseline and the 56/60 and 60/64 candidates.
    baseline = {
        "board_AF_mm": 56.0, "housing_AF_mm": 60.0,
        "tx_centrelines_AF_mm": [53.6, 52.4, 51.2],
        "rx_five_turn_centrelines_AF_mm": [47.6, 46.4, 45.2, 44.0, 42.8],
        "rx_one_turn_centreline_AF_mm": 49.4,
        "tx_trace_mm": 0.4, "rx_trace_mm": 0.4,
        "tx_R_ohm": coil_resistance([53.6, 52.4, 51.2], .4),
        "rx_R_ohm": coil_resistance([47.6, 46.4, 45.2, 44.0, 42.8, 49.4], .4),
        "target_z_TX_mm": 60 / (2 * math.sin(math.pi / N)) - 7.67,
        "target_z_RX_mm": 60 / (2 * math.sin(math.pi / N)) - 7.67,
        "tx_B_per_A_at_target_T": sum(
            hex_loop_B_on_axis(a, 60 / (2 * math.sin(math.pi / N)) - 7.67)
            for a in [53.6, 52.4, 51.2]),
        "rx_turn_area_m2": sum(hex_area_m2(a) for a in
                               [47.6, 46.4, 45.2, 44.0, 42.8, 49.4]),
    }
    baseline["snr_fom_current"] = (
        baseline["tx_B_per_A_at_target_T"] * baseline["rx_turn_area_m2"] /
        math.sqrt(baseline["rx_R_ohm"]))
    baseline["snr_fom_power"] = (
        baseline["tx_B_per_A_at_target_T"] /
        math.sqrt(baseline["tx_R_ohm"]) * baseline["rx_turn_area_m2"] /
        math.sqrt(baseline["rx_R_ohm"]))
    designs = {}
    for name, board, housing, rx_width in (
            ("compact_56_60", 56.0, 60.0, .4),
            ("signal_60_64", 60.0, 64.0, .8)):
        m = coil_metrics(board, housing, .38, rx_width)
        m["fom_ratio_vs_current"] = m["snr_fom_current_A_to_Vm2_per_sqrtOhm"] / \
            baseline["snr_fom_current"]
        m["power_fom_ratio_vs_current"] = m["snr_fom_power_A_to_Vm2_per_sqrtOhm"] / \
            baseline["snr_fom_power"]
        m["preamp_limited_tx_rx_product_ratio_vs_current"] = (
            m["tx_B_per_A_at_target_T"] * m["rx_turn_area_m2"] /
            (baseline["tx_B_per_A_at_target_T"] * baseline["rx_turn_area_m2"]))
        designs[name] = m

    # Trace-width SNR trade (all at 60/64, same turn count and stack).
    trace_trade = []
    for w in (.18, .3, .4, .8):
        m = coil_metrics(60.0, 64.0, .38, w)
        trace_trade.append({
            "rx_trace_mm": w, "rx_R_ohm": m["rx_R_ohm"],
            "rx_moment_m2": m["rx_turn_area_m2"],
            "coil_noise_fom_ratio_vs_current": m["snr_fom_current_A_to_Vm2_per_sqrtOhm"] / baseline["snr_fom_current"],
            "preamp_limited_signal_ratio_vs_current": m["tx_B_per_A_at_target_T"] * m["rx_turn_area_m2"] / (baseline["tx_B_per_A_at_target_T"] * baseline["rx_turn_area_m2"]),
        })

    # Costs.  Keep the separate passive antenna/coil carrier; replace SP3Ts.
    cur = json.loads(Path("results/sawaiz_c5/summary.json").read_text())["cost"]["ring16_with_c5"]
    board_scale = (60.0 / 56.0) ** 2
    house_scale = (64.0 / 60.0) ** 2
    board_extra = 1.30 * (board_scale - 1) * 16
    house_extra = 0.20 * (house_scale - 1) * 16
    switch_delta = (16 * (2 * .19 - .60), 16 * (2 * .46 - .60))
    base_selected = (cur["thirty_plus"] + board_extra + house_extra + switch_delta[0],
                     cur["ten_plus"] + board_extra + house_extra + switch_delta[1])
    # C5HR8 replaces C5HF4; it has 8 MB PSRAM but needs an external QIO flash.
    # Price tiers: 30+ uses the lower tier, 10+ the higher, as in A12.
    hf4 = {"ten_plus": 3.3629, "thirty_plus": 3.0236}
    hr8 = {"ten_plus": 2.958, "thirty_plus": 2.6508}
    flash = {
        "GD25Q64ESIG_8MB": {"ten_plus": 1.0695, "thirty_plus": .9706},
        "GD25Q128ESIG_16MB": {"ten_plus": 1.5178, "thirty_plus": 1.3659},
        "W25Q256JVFIQ_32MB": {"ten_plus": 3.7491, "thirty_plus": 3.4536},
    }
    flash_support = .10
    memory_cost = {}
    for part, prices in flash.items():
        low = base_selected[0] + 16 * ((hr8["thirty_plus"] - hf4["thirty_plus"]) +
                                       prices["thirty_plus"] + flash_support)
        high = base_selected[1] + 16 * ((hr8["ten_plus"] - hf4["ten_plus"]) +
                                        prices["ten_plus"] + flash_support)
        memory_cost[part] = [round(low, 2), round(high, 2)]
    cost = {
        "current_selected_usd": cur,
        "assumption": "retain a separate antenna/coil carrier; grow main board and housing; substitute two BGS12WN6 SPDTs for two $0.30 SP3Ts; change C5HF4 to C5HR8 plus external QIO flash and $0.10/node support",
        "bgs12wn6_price_each_usd": [.19, .46],
        "compact_56_60_usd": [round(cur["thirty_plus"] + switch_delta[0], 2),
                              round(cur["ten_plus"] + switch_delta[1], 2)],
        "signal_60_64_usd": [round(cur["thirty_plus"] + board_extra + house_extra + switch_delta[0], 2),
                             round(cur["ten_plus"] + board_extra + house_extra + switch_delta[1], 2)],
        "signal_60_64_hf4_reference_usd": [round(base_selected[0], 2), round(base_selected[1], 2)],
        "signal_60_64_hr8_memory_options_usd": memory_cost,
        "selected_hr8_16mb_usd": memory_cost["GD25Q128ESIG_16MB"],
        "uc_price_snapshot_usd": {
            "C5HF4": hf4, "C5HR8": hr8,
            "GD25Q64ESIG_8MB": flash["GD25Q64ESIG_8MB"],
            "GD25Q128ESIG_16MB": flash["GD25Q128ESIG_16MB"],
            "W25Q256JVFIQ_32MB": flash["W25Q256JVFIQ_32MB"],
            "flash_support_per_node": flash_support,
            "note": "LCSC listing snapshot, variable tiers and stock; planning only",
        },
        "board_extra_16_usd": board_extra, "housing_extra_16_usd": house_extra,
        "switch_delta_16_usd": list(switch_delta),
        "excluded": "optional second parasitic ring board, separate calibration provision, feed/matching parts, hubs, cables, shipping, taxes, labour, assembly",
    }

    summary = {
        "status": "selected 60/64 C5HR8+16MB concept with CAD/renders; 56/60 is the retained compact fallback; openEMS validates the suspended ring mode only and this is not a dual-band full-wave result",
        "source_pdf": "docs/hex64/SAWAIZ_60mm.pdf",
        "selected_cad": {
            "module": "cad/SAWAIZ-C5-60-module.solidcraft",
            "ring": "cad/SAWAIZ-C5-60-desktop.solidcraft",
            "generator": "cad/sawaiz_c5_60_desktop.py",
            "renders": [
                "renders/sawaiz_c5_60_desktop_ring.png",
                "renders/sawaiz_c5_60_module_rear.png",
                "renders/sawaiz_c5_60_module_front.png",
                "renders/sawaiz_c5_60_carrier_rear.png",
            ],
        },
        "recommendation": {
            "selection_status": "60 mm board / 64 mm housing accepted as the selected A16 geometry",
            "mcu": "ESP32-C5HR8-V1.2 (QFN48, 8 MB in-package PSRAM)",
            "external_flash": "16 MB GigaDevice GD25Q128ESIG, 3.3 V, QIO, SOP-8",
            "memory_note": "C5HR8 has no in-package flash. C5 external flash maximum is 32 MB; 8/16/32 MB options are costed.",
            "selected_for_signal": "60 mm board / 64 mm housing",
            "compact_fallback": "56 mm board / 60 mm housing",
            "c5_only": True, "nodes": N, "required_layers_active": 4,
            "required_suspended_carrier": "0.8 mm FR4, annular, 60 mm outer / 22 mm inner, 5 mm air gap",
            "optional_bandwidth_stack": "second identical 2.4 GHz ring about 8.1 mm in front for the full 2.4 GHz band; a 13 mm 5.8 GHz parasitic patch about 3 mm above the driven patch for margin",
            "switches": "two BGS12WN6 SPDT (0.05-9 GHz, 26 dBm); no CAL throw",
        },
        "geometry": {
            "housing_AF_mm": 64.0, "active_board_AF_mm": 60.0,
            "suspended_carrier_AF_mm": 60.0,
            "carrier_central_aperture_AF_mm": 22.0,
            "carrier_FR4_thickness_mm": 0.8,
            "air_gap_to_active_target_face_mm": 5.0,
            "ring_outer_inner_AF_mm": [42.0, 22.0],
            "ring_copper_area_mm2": ring_area,
            "five_g_patch_AF_mm": 13.0,
            "patch_to_ring_flat_gap_mm": 4.5,
            "ring_to_rx_coil_gap_AF_mm": designs["signal_60_64"]["ring_to_rx_annulus_AF_mm"],
            "ring_16_diameter_mm": 64.0 / math.sin(math.pi / N),
            "active_patch_height_to_ground_mm": 1.2906,
            "B_Cu_ground": "solid ground on the active target face outside a clearance around the 5.8 GHz patch; this is the 2.4 GHz air-ring image plane",
            "ring_feeds_xy_mm": {"H": [16.0, 0.0], "V": [0.0, 16.0]},
            "patch_feeds_xy_mm": {"H": [3.0, 0.0], "V": [0.0, 3.0]},
        },
        "ring_modes": {
            "method": "scalar Neumann annular-ring eigenproblem, calibrated on the 31.1 mm solid patch (2.479 GHz)",
            "solid_reference_k_per_mm": solid_k,
            "ring_k_per_mm": ring_k.tolist(),
            "ring_frequencies_GHz": ring_f,
            "feed_coupling": pair_rank,
            "interpretation": "lowest pair is n=1 and is the only low-order dual-polarised broadside pair; the 2.59 GHz pair is n=2 and has a broadside null. n=2 would require feeds 45 degrees apart, not 90 degrees, and is not selected.",
            "n1_frequency_on_1.2906mm_FR4_GHz": fn1,
            "required_eps_eff_for_2.44GHz": required_eps,
        },
        "suspended_stack": {
            "quasistatic_eps_t0p8_gap5": eps_t08_g5,
            "quasistatic_eps_t1p6_gap5": eps_t16_g5,
            "quasistatic_prediction_t0p8_gap5_GHz": quasi_t08,
            "quasistatic_prediction_t1p6_gap5_GHz": quasi_t16,
            "openems_t0p8_gap5_resonance_GHz": ring_val["parallel_resonance_GHz"],
            "openems_t0p8_gap5_Q": q_ring,
            "openems_t1p6_gap5_resonance_GHz": openems["calibration_run"]["parallel_resonance_GHz"],
            "gap_table_t0p8": gap_table,
            "design_note": "the 2.46 GHz openEMS ring is already near the 2.474 GHz stacked-band target; trim the gap/outer or retune both rings once the final carrier is laid out",
        },
        "bandwidth": bands,
        "five_g_patch": {
            "width_AF_mm": 13.0,
            "scalar_frequency_GHz": 5.7877,
            "openems_mesh_limited_Q": q_patch,
            "openems_meshes_GHz": {
                "1.0mm": openems["patch_validation"]["meshes"]["1.0mm"]["parallel_resonance_GHz"],
                "0.5mm": openems["patch_validation"]["meshes"]["0.5mm"]["parallel_resonance_GHz"],
            },
            "note": "13 mm is sized for 5.8 GHz. Mesh refinement is converging toward the scalar frequency; 50 ohm probe loading and coarse mesh make the openEMS number provisional. A 14 mm patch would be a 5.39 GHz design, not 5.8 GHz.",
        },
        "magnetic_front_end": {
            "baseline": baseline,
            "designs": designs,
            "rx_trace_trade_at_60_64": trace_trade,
            "note": "Across-flats is twice the radial coordinate: turn pitch is 2*(trace+gap) AF and copper boundaries are centreline +/- trace AF. The PDF's 0.18 mm RX gives the largest turn area but the highest resistance. 0.8 mm RX is the coil-noise choice; 0.4 mm is the raw-signal/coil-noise compromise. 0.38 mm TX is kept narrow for target field at the planned current-limited drive. The current A12 copper is 0.4 mm wide.",
            "measurement_gate": "measure the low-frequency receive preamplifier input noise before freezing RX trace width; 0.4 mm is the compromise, while 0.18-0.3 mm is preferable only if amplifier voltage noise clearly dominates coil thermal noise",
        },
        "cost_planning": cost,
        "checks_and_limits": {
            "validated": ["annular ring n=1/n=2 mode identity", "air-gap n=1 resonance", "H-to-V probe coupling", "parallel-RLC Q and input resistance"],
            "unresolved": [
                "no 5 GHz patch in the ring run; no ring or coils in the patch run",
                "no feed transition, matching network, SPDT, C5, housing or magnetometer in any openEMS run",
                "no full-wave gain/pattern or dual-band coexistence result",
                "no TX-RX mutual coupling or eddy-current calculation",
                "no calibration throw with two SPDT switches",
                "the optional broadband stack was not simulated",
            ],
        },
        "openems_validation_file": "results/sawaiz_ideal_design/openems_validation.json",
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    figure = make_figure(summary)
    summary["figure"] = str(figure)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps({k: summary[k] for k in
                      ("recommendation", "ring_modes", "suspended_stack",
                       "bandwidth", "cost_planning")}, indent=2))


if __name__ == "__main__":
    main()
