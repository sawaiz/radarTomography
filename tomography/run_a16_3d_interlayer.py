"""Full 3-D volumetric Born-TV reconstruction test on the updated A16 16x8 array
(non-overlapping D_pcb = 362.84 mm, RowPitch = 55.77 mm, odd rows rotated
11.25 deg) with explicit INTER-LAYER READING analysis.

Compares four TX/RX pair masks at both 2.4 GHz (5 tones) and 5.8 GHz (7 tones):
  1. intra_only     (Delta_row == 0): 1,920 ordered pairs/tone (no cross-layer)
  2. adjacent_1     (|Delta_row| <= 1): 5,504 ordered pairs/tone (nearest hex rows)
  3. interlayer_only(|Delta_row| >= 1): 14,336 ordered pairs/tone (cross-layer only)
  4. full_all_pairs (|Delta_row| <= 7): 16,256 ordered pairs/tone (all pairs)

Also reports exact physical inter-layer channel readings per |Delta_row| = 0..7:
  pair count, direct empty-field RMS (dB), scattered-field RMS (dB),
  scatter-to-direct ratio (dB), and fraction of total scattered energy.

Model honesty: uses the free-space 3-D scalar Born operator exp(jkr)/(4*pi*r)
for both data and inversion (20 dB SNR + 0.5 deg / 0.5% static port cal error).
It is an ideal coherent scalar benchmark, not a full-wave EM or hardware test.
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "tomography" / "a16_3d_interlayer"
RENDER_DIR = ROOT / "renders"

# Exact geometry matching updated cad/sawaiz_c5_60_desktop.py
C_MM_GHZ = 299.792458
HOUSING_AF = 64.0
PRINT_CLEAR = 0.4
PITCH_H = HOUSING_AF + PRINT_CLEAR  # 64.4 mm
INWARD_REACH = 5.0 + 0.8 + 0.035 + 8.1 + 0.8 + 0.035 + 1.6  # 16.37 mm
R_FRONT = PITCH_H / (2.0 * math.sin(math.pi / 16))  # 165.052 mm
R_PCB = R_FRONT + INWARD_REACH                      # 181.422 mm (D_pcb = 362.844 mm)
ROW_PITCH = PITCH_H * math.sqrt(3.0) / 2.0          # 55.772 mm
N_PER_RING = 16
N_RINGS = 8


def build_nodes_16x8():
    pts = []
    rows = []
    z0 = -0.5 * (N_RINGS - 1) * ROW_PITCH
    dtheta = 2.0 * math.pi / N_PER_RING
    for r in range(N_RINGS):
        z = z0 + r * ROW_PITCH
        offset = 0.5 * dtheta if (r % 2 == 1) else 0.0
        th = np.arange(N_PER_RING) * dtheta + offset
        pts.append(np.column_stack([R_PCB * np.cos(th), R_PCB * np.sin(th), np.full(N_PER_RING, z)]))
        rows.append(np.full(N_PER_RING, r, dtype=int))
    return np.vstack(pts), np.concatenate(rows)


def make_3d_phantom(step_mm: float = 10.0, roi_r_mm: float = 85.0, roi_hz_mm: float = 105.0):
    """True 3-D asymmetric phantom inside a cylindrical ROI:
      * hollow low-density cylindrical container shell
      * 3 dense spheres in distinct (x, y, z) octants
      * 1 tilted diagonal dense rod spanning (-28,+30,-48) -> (+24,-8,+46)
    """
    nx = int(round(2.0 * roi_r_mm / step_mm))
    nz = int(round(2.0 * roi_hz_mm / step_mm))
    cx = -roi_r_mm + 0.5 * step_mm + np.arange(nx) * step_mm
    cz = -roi_hz_mm + 0.5 * step_mm + np.arange(nz) * step_mm
    X, Y, Z = np.meshgrid(cx, cx, cz, indexing="ij")
    rho = np.hypot(X, Y)
    mask = (rho <= roi_r_mm) & (np.abs(Z) <= roi_hz_mm)

    vol = np.zeros_like(X, dtype=float)
    # Hollow vessel wall + bottom cap
    shell = (rho >= 52.0) & (rho <= 66.0) & (np.abs(Z) <= 82.0)
    bottom_cap = (rho <= 66.0) & (Z >= -82.0) & (Z <= -70.0)
    vol[shell | bottom_cap] = 0.28

    # Three distinct 3-D internal spheres
    spheres = [
        (28.0, 20.0, 52.0, 17.0, 0.72),
        (-30.0, -14.0, 8.0, 19.0, 0.68),
        (16.0, -28.0, -44.0, 18.0, 0.74),
    ]
    for x0, y0, z0, rad, amp in spheres:
        dist2 = (X - x0) ** 2 + (Y - y0) ** 2 + (Z - z0) ** 2
        vol += amp * np.exp(-dist2 / (2.0 * (0.65 * rad) ** 2))

    # Tilted 3-D rod from p0 to p1
    p0 = np.array([-26.0, 30.0, -48.0])
    p1 = np.array([22.0, -10.0, 48.0])
    seg = p1 - p0
    seg_len2 = float(np.dot(seg, seg))
    P = np.stack([X, Y, Z], axis=-1)
    t = np.clip(np.sum((P - p0) * seg, axis=-1) / seg_len2, 0.0, 1.0)
    closest = p0 + t[..., None] * seg
    rod_dist2 = np.sum((P - closest) ** 2, axis=-1)
    vol += 0.58 * np.exp(-rod_dist2 / (2.0 * 9.0 ** 2))

    vol = np.where(mask, np.clip(vol, 0.0, 1.0), 0.0)
    pts = np.column_stack([X[mask], Y[mask], Z[mask]])
    return cx, cz, X, Y, Z, mask, vol, pts


class Born3DVolume:
    def __init__(self, nodes_mm, pts_mm, mask, shape, voxel_vol_mm3, freqs_ghz,
                 contrast_per_density: float = 0.15):
        self.nodes_mm = nodes_mm
        self.pts_mm = pts_mm
        self.mask = mask
        self.shape = shape
        self.freqs_ghz = np.asarray(freqs_ghz, float)
        self.n_nodes = len(nodes_mm)
        self.n_freq = len(self.freqs_ghz)
        self.n_inside = len(pts_mm)
        self.r = np.linalg.norm(nodes_mm[:, None, :] - pts_mm[None, :, :], axis=2)
        self.G = []
        self._GcT = []
        self.coeffs = []
        for f in self.freqs_ghz:
            k = 2.0 * math.pi * f / C_MM_GHZ
            G = np.exp(1j * k * self.r) / (4.0 * math.pi * self.r)
            self.G.append(G)
            self._GcT.append(G.conj().T)
            # Scale voxel volume gently relative to slice area for well-scaled forward values
            self.coeffs.append(contrast_per_density * (k * k) * voxel_vol_mm3)
        self.coeffs = np.asarray(self.coeffs)

    def direct_field(self) -> np.ndarray:
        dx = self.nodes_mm[:, 0, None] - self.nodes_mm[None, :, 0]
        dy = self.nodes_mm[:, 1, None] - self.nodes_mm[None, :, 1]
        dz = self.nodes_mm[:, 2, None] - self.nodes_mm[None, :, 2]
        rr = np.sqrt(dx * dx + dy * dy + dz * dz)
        np.fill_diagonal(rr, 1.0)
        out = np.empty((self.n_freq, self.n_nodes, self.n_nodes), complex)
        for fi, f in enumerate(self.freqs_ghz):
            k = 2.0 * math.pi * f / C_MM_GHZ
            D = np.exp(1j * k * rr) / (4.0 * math.pi * rr)
            np.fill_diagonal(D, 0.0)
            out[fi] = D
        return out

    def forward(self, v: np.ndarray) -> np.ndarray:
        out = np.empty((self.n_freq, self.n_nodes, self.n_nodes), complex)
        for fi, (G, c) in enumerate(zip(self.G, self.coeffs)):
            out[fi] = c * ((G * v[None, :]) @ G.T)
            np.fill_diagonal(out[fi], 0.0)
        return out

    def adjoint(self, field: np.ndarray) -> np.ndarray:
        out = np.zeros(self.n_inside, complex)
        for fi, (GcT, c) in enumerate(zip(self._GcT, self.coeffs)):
            z = GcT @ field[fi]
            out += np.conj(c) * (z * GcT).sum(axis=1)
        return out


def tv3d_val_grad(vol: np.ndarray, delta: float = 0.02):
    dx = np.zeros_like(vol)
    dy = np.zeros_like(vol)
    dz = np.zeros_like(vol)
    dx[:-1, :, :] = vol[1:, :, :] - vol[:-1, :, :]
    dy[:, :-1, :] = vol[:, 1:, :] - vol[:, :-1, :]
    dz[:, :, :-1] = vol[:, :, 1:] - vol[:, :, :-1]
    norm = np.sqrt(dx * dx + dy * dy + dz * dz + delta * delta)
    tv = float(norm.mean())
    gx, gy, gz = dx / norm, dy / norm, dz / norm
    g = np.zeros_like(vol)
    g[:-1, :, :] -= gx[:-1, :, :]
    g[1:, :, :] += gx[:-1, :, :]
    g[:, :-1, :] -= gy[:, :-1, :]
    g[:, 1:, :] += gy[:, :-1, :]
    g[:, :, :-1] -= gz[:, :, :-1]
    g[:, :, 1:] += gz[:, :, :-1]
    return tv, g / vol.size


def add_noise_cal(scattered: np.ndarray, snr_db: float = 20.0, seed: int = 20261228):
    nf, nn, _ = scattered.shape
    off = ~np.eye(nn, dtype=bool)
    rms = float(np.sqrt(np.mean(np.abs(scattered[:, off]) ** 2)))
    sigma = rms / (10.0 ** (snr_db / 20.0))
    rng = np.random.default_rng(seed)
    amp = 1.0 + 0.005 * rng.standard_normal((nf, nn))
    ph = np.deg2rad(0.5) * rng.standard_normal((nf, nn))
    cal = amp * np.exp(1j * ph)
    y = scattered * (cal[:, :, None] * cal[:, None, :])
    noise = (rng.standard_normal(y.shape) + 1j * rng.standard_normal(y.shape)) * sigma / math.sqrt(2.0)
    noise[:, ~off] = 0.0
    return y + noise


def solve_tv3d(op: Born3DVolume, measured: np.ndarray, pair_mask: np.ndarray,
               lam: float = 0.015, maxiter: int = 45):
    n_pairs = int(pair_mask.sum()) * op.n_freq
    scale = float(np.mean(np.abs(measured[:, pair_mask]) ** 2))
    denom = n_pairs * max(scale, 1e-30)

    def obj(v):
        vol = np.zeros(op.shape, float)
        vol[op.mask] = v
        res = (op.forward(v) - measured) * pair_mask[None, :, :]
        data_term = 0.5 * float(np.sum(np.abs(res) ** 2)) / denom
        grad = np.real(op.adjoint(res)) / denom
        tv, gtv = tv3d_val_grad(vol)
        return data_term + lam * tv, grad + lam * gtv[op.mask]

    res = minimize(
        obj, np.zeros(op.n_inside), method="L-BFGS-B", jac=True,
        bounds=[(0.0, 1.0)] * op.n_inside,
        options=dict(maxiter=maxiter, maxcor=10, ftol=0.0, gtol=1e-7),
    )
    vol = np.zeros(op.shape, float)
    vol[op.mask] = res.x
    return vol, res


def metrics_3d(truth: np.ndarray, recon: np.ndarray, mask: np.ndarray) -> dict:
    t, r = truth[mask], recon[mask]
    rmse = float(np.sqrt(np.mean((r - t) ** 2)))
    nrmse = float(rmse / (np.sqrt(np.mean(t ** 2)) + 1e-12))
    corr = float(np.corrcoef(t, r)[0, 1]) if np.std(r) > 1e-12 else 0.0
    cos = float(np.dot(t, r) / (np.linalg.norm(t) * np.linalg.norm(r) + 1e-12))
    return {"rmse": rmse, "nrmse": nrmse, "corr": corr, "cosine": cos}


def main():
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    RENDER_DIR.mkdir(parents=True, exist_ok=True)

    nodes, node_rows = build_nodes_16x8()
    drow = np.abs(node_rows[:, None] - node_rows[None, :])
    off = ~np.eye(len(nodes), dtype=bool)

    pair_masks = {
        "intra_only": (drow == 0) & off,
        "adjacent_1": (drow <= 1) & off,
        "interlayer_only": (drow >= 1) & off,
        "full_all_pairs": off,
    }
    mask_labels = {
        "intra_only": "Intra-layer (Δr=0)",
        "adjacent_1": "Adjacent (|Δr|≤1)",
        "interlayer_only": "Inter-layer (|Δr|≥1)",
        "full_all_pairs": "Full 3-D (|Δr|≤7)",
    }

    cx, cz, X, Y, Z, mask, truth, pts = make_3d_phantom(step_mm=10.0, roi_r_mm=85.0, roi_hz_mm=105.0)
    print(f"3-D grid: {truth.shape}, masked voxels: {int(mask.sum())}, nodes: {len(nodes)}")
    for k, pm in pair_masks.items():
        print(f"  {k:16s}: {int(pm.sum()):5d} ordered pairs/tone")

    bands = [
        ("2.4GHz", np.linspace(2.400, 2.480, 5), 0.002),
        ("5.8GHz", np.linspace(5.725, 5.875, 7), 0.010),
    ]

    interlayer_readings = {}
    recon_metrics = {}
    recons = {}

    for band, freqs, lam in bands:
        op = Born3DVolume(nodes, pts, mask, truth.shape, 1000.0, freqs)
        scat_clean = op.forward(truth[mask])
        direct = op.direct_field()
        y_noisy = add_noise_cal(scat_clean, snr_db=20.0, seed=42 if band == "2.4GHz" else 99)

        # Inter-layer readings profile for |Delta_row| = 0..7
        total_scat_e = float(np.sum(np.abs(scat_clean[:, off]) ** 2))
        rows_stat = []
        for dr_val in range(N_RINGS):
            pm = (drow == dr_val) & off
            n_p = int(pm.sum())
            d_rms = float(np.sqrt(np.mean(np.abs(direct[:, pm]) ** 2)))
            s_rms = float(np.sqrt(np.mean(np.abs(scat_clean[:, pm]) ** 2)))
            e_frac = float(np.sum(np.abs(scat_clean[:, pm]) ** 2) / total_scat_e)
            rows_stat.append({
                "delta_row": dr_val,
                "delta_z_mm": round(dr_val * ROW_PITCH, 2),
                "ordered_pairs_per_tone": n_p,
                "direct_rms_db": round(20.0 * math.log10(max(d_rms, 1e-30)), 2),
                "scatter_rms_db": round(20.0 * math.log10(max(s_rms, 1e-30)), 2),
                "scatter_to_direct_db": round(20.0 * math.log10(max(s_rms / max(d_rms, 1e-30), 1e-30)), 2),
                "scatter_energy_fraction": round(e_frac, 4),
            })
        interlayer_readings[band] = rows_stat
        print(f"\n[{band}] Inter-layer readings:")
        for rs in rows_stat:
            print(f"  |Δr|={rs['delta_row']} (Δz={rs['delta_z_mm']:5.1f} mm) "
                  f"pairs={rs['ordered_pairs_per_tone']:4d}  SDR={rs['scatter_to_direct_db']:+6.2f} dB  "
                  f"E_frac={rs['scatter_energy_fraction']*100:5.1f}%")

        # Reconstructions across all 4 reading masks
        recon_metrics[band] = {}
        for mkey in ("intra_only", "adjacent_1", "interlayer_only", "full_all_pairs"):
            vol_r, res = solve_tv3d(op, y_noisy, pair_masks[mkey], lam=lam, maxiter=80)
            mt = metrics_3d(truth, vol_r, mask)
            mt["pairs_per_tone"] = int(pair_masks[mkey].sum())
            mt["iters"] = int(res.nit)
            recon_metrics[band][mkey] = mt
            recons[(band, mkey)] = vol_r
            print(f"  RECON {band} {mkey:16s}: r={mt['corr']:.4f}  NRMSE={mt['nrmse']:.4f}  "
                  f"cos={mt['cosine']:.4f} (nit={res.nit})")

    summary = {
        "status": "ideal coherent 3-D volumetric scalar Born-TV; same forward model for data & inversion; not full-wave EM or hardware",
        "geometry": {
            "nodes_total": int(len(nodes)),
            "rings": N_RINGS,
            "nodes_per_ring": N_PER_RING,
            "odd_row_rotation_deg": 11.25,
            "front_bore_diameter_mm": round(2.0 * R_FRONT, 3),
            "active_pcb_diameter_mm": round(2.0 * R_PCB, 3),
            "row_pitch_mm": round(ROW_PITCH, 3),
            "outer_envelope_height_mm": round(7 * ROW_PITCH + 2 * HOUSING_AF / math.sqrt(3), 3),
            "voxel_step_mm": 10.0,
            "masked_voxels": int(mask.sum()),
        },
        "interlayer_readings": interlayer_readings,
        "reconstruction": recon_metrics,
        "runtime_s": round(time.time() - t0, 2),
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")

    # --- Render publication-clear 3-D dashboard ---
    fig = plt.figure(figsize=(16.5, 11.5), constrained_layout=True)
    gs = fig.add_gridspec(3, 5, height_ratios=[1.05, 1.0, 1.0])

    # Mid-slice indices
    iz_mid = len(cz) // 2       # z ≈ 0
    iy_mid = len(cx) // 2       # y ≈ 0

    def draw_xy_mip(ax, v, title):
        ax.imshow(v.max(axis=2).T, origin="lower", extent=[-85, 85, -85, 85],
                  vmin=0, vmax=1, cmap="viridis")
        ax.set_title(title, fontsize=9.2)
        ax.set_xlabel("x (mm)", fontsize=7.5)
        ax.set_ylabel("y (mm)", fontsize=7.5)
        ax.tick_params(labelsize=7)

    def draw_xz_mip(ax, v, title):
        ax.imshow(v.max(axis=1).T, origin="lower", extent=[-85, 85, -105, 105],
                  vmin=0, vmax=1, cmap="viridis", aspect="auto")
        ax.set_title(title, fontsize=9.2)
        ax.set_xlabel("x (mm)", fontsize=7.5)
        ax.set_ylabel("z (mm)", fontsize=7.5)
        ax.tick_params(labelsize=7)

    # Top-left: 3-D scatter of ground truth high-density features + array rings
    ax3d = fig.add_subplot(gs[0, 0], projection="3d")
    hi = truth >= 0.48
    ax3d.scatter(X[hi], Y[hi], Z[hi], c=truth[hi], cmap="viridis", vmin=0.2, vmax=1.0, s=16, alpha=0.85)
    # Subtle ring markers
    ax3d.scatter(nodes[:, 0], nodes[:, 1], nodes[:, 2], c="#d9534f", s=3, alpha=0.25)
    ax3d.set_title("3-D Item + 16×8 Array\n(3 spheres + tilted rod + shell)", fontsize=9)
    ax3d.set_xlim(-185, 185); ax3d.set_ylim(-185, 185); ax3d.set_zlim(-210, 210)
    ax3d.tick_params(labelsize=6.5)

    # Row 0 (cols 1..4): Ground truth + 5.8 GHz XY MIP
    draw_xy_mip(fig.add_subplot(gs[0, 1]), truth, "Truth · XY MIP")
    for idx, mk in enumerate(["intra_only", "adjacent_1", "full_all_pairs"], 2):
        m = recon_metrics["5.8GHz"][mk]
        draw_xy_mip(
            fig.add_subplot(gs[0, idx]),
            recons[("5.8GHz", mk)],
            f"5.8G XY MIP · {mask_labels[mk]}\nr={m['corr']:.3f}, NRMSE={m['nrmse']:.3f}",
        )

    # Row 1: Ground truth + all 4 modes 5.8 GHz XZ MIP (shows 3-D height & tilted rod!)
    draw_xz_mip(fig.add_subplot(gs[1, 0]), truth, "Truth · XZ MIP\n(tilted rod + 3 spheres)")
    for idx, mk in enumerate(["intra_only", "adjacent_1", "interlayer_only", "full_all_pairs"], 1):
        m = recon_metrics["5.8GHz"][mk]
        draw_xz_mip(
            fig.add_subplot(gs[1, idx]),
            recons[("5.8GHz", mk)],
            f"5.8G XZ MIP · {mask_labels[mk]}\nr={m['corr']:.3f}, NRMSE={m['nrmse']:.3f}",
        )

    # Row 2: Inter-layer readings charts + 2.4 GHz XZ comparison
    ax_e = fig.add_subplot(gs[2, 0])
    drs = [r["delta_row"] for r in interlayer_readings["5.8GHz"]]
    e24 = [100 * r["scatter_energy_fraction"] for r in interlayer_readings["2.4GHz"]]
    e58 = [100 * r["scatter_energy_fraction"] for r in interlayer_readings["5.8GHz"]]
    w = 0.36
    ax_e.bar(np.array(drs) - w / 2, e24, width=w, label="2.4 GHz")
    ax_e.bar(np.array(drs) + w / 2, e58, width=w, label="5.8 GHz")
    ax_e.set_title("Scattered Energy Share\nby Layer Separation |Δrow|", fontsize=9.2)
    ax_e.set_xlabel("|Δrow| (× 55.8 mm Δz)", fontsize=7.5)
    ax_e.set_ylabel("% of total scattered energy", fontsize=7.5)
    ax_e.set_xticks(drs)
    ax_e.legend(fontsize=7.5)
    ax_e.tick_params(labelsize=7)

    ax_s = fig.add_subplot(gs[2, 1])
    sdr24 = [r["scatter_to_direct_db"] for r in interlayer_readings["2.4GHz"]]
    sdr58 = [r["scatter_to_direct_db"] for r in interlayer_readings["5.8GHz"]]
    ax_s.plot(drs, sdr24, "o-", label="2.4 GHz", lw=1.6)
    ax_s.plot(drs, sdr58, "s-", label="5.8 GHz", lw=1.6)
    ax_s.set_title("Scatter-to-Direct Ratio\n(inter-layer readings)", fontsize=9.2)
    ax_s.set_xlabel("|Δrow| (× 55.8 mm Δz)", fontsize=7.5)
    ax_s.set_ylabel("SDR (dB)", fontsize=7.5)
    ax_s.set_xticks(drs)
    ax_s.grid(alpha=0.3)
    ax_s.legend(fontsize=7.5)
    ax_s.tick_params(labelsize=7)

    ax_c = fig.add_subplot(gs[2, 2])
    mkeys = ["intra_only", "adjacent_1", "interlayer_only", "full_all_pairs"]
    short_lbl = ["Δr=0", "|Δr|≤1", "|Δr|≥1", "All"]
    r24 = [recon_metrics["2.4GHz"][k]["corr"] for k in mkeys]
    r58 = [recon_metrics["5.8GHz"][k]["corr"] for k in mkeys]
    x_pos = np.arange(len(mkeys))
    ax_c.bar(x_pos - w / 2, r24, width=w, label="2.4 GHz")
    ax_c.bar(x_pos + w / 2, r58, width=w, label="5.8 GHz")
    ax_c.set_ylim(0.5, 1.02)
    ax_c.set_title("3-D Volumetric Correlation\nby Reading Set", fontsize=9.2)
    ax_c.set_xticks(x_pos)
    ax_c.set_xticklabels(short_lbl, fontsize=7.5)
    ax_c.set_ylabel("Pearson r (all 3-D voxels)", fontsize=7.5)
    ax_c.legend(fontsize=7.5)
    ax_c.tick_params(labelsize=7)

    # Bottom right 2 panels: 2.4 GHz intra-only vs full 3-D XZ MIP
    for idx, mk in enumerate(["intra_only", "full_all_pairs"], 3):
        m = recon_metrics["2.4GHz"][mk]
        draw_xz_mip(
            fig.add_subplot(gs[2, idx]),
            recons[("2.4GHz", mk)],
            f"2.4G XZ MIP · {mask_labels[mk]}\nr={m['corr']:.3f}, NRMSE={m['nrmse']:.3f}",
        )

    fig.suptitle(
        "SAWAIZ A16 Updated 16×8 Hex-Stacked Array (D_pcb = 362.84 mm, Odd Rows Rotated 11.25°, 128 Nodes)\n"
        "True 3-D Item Born-TV Reconstruction & Inter-Layer Reading Ablation (20 dB SNR, 0.5°/0.5% cal error — model result)",
        fontsize=11.5, fontweight="bold",
    )
    out_png = RENDER_DIR / "a16_16x8_3d_interlayer.png"
    fig.savefig(out_png, dpi=160)
    fig.savefig(OUT / "a16_16x8_3d_interlayer.png", dpi=160)
    plt.close(fig)
    print(f"\nwrote {OUT / 'summary.json'} and {out_png} in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
