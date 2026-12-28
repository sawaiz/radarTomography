"""3-D PSF and Born-TV image reconstruction comparison:
  * A16 C5 16 x 1 single ring (16 nodes, 328.05 mm diameter)
  * A16 C5 16 x 8 hex-stacked array (128 nodes, odd rows rotated 11.25 deg,
    vertical row pitch 64 * sqrt(3) / 2 = 55.4256 mm, span 387.98 mm,
    outer housing envelope height 461.88 mm)

Physics & honesty:
  * Uses the FREE-SPACE 3-D scalar Green function G(r) = exp(jkr)/(4*pi*r)
    for BOTH arrays (essential when stacking vertically in 3-D!).
  * Compares 2.4 GHz (81 tones, 2.400-2.480 GHz; also 50 MHz single-ring band)
    and 5.8 GHz (21 representative tones across 5.725-5.875 GHz for Born-TV
    memory/speed; 151 tones for PSF!).
  * Evaluates:
      1. 3-D PSF (Horizontal XY FWHM, Vertical Z FWHM, Peak Sidelobe Level
         in dB inside the target cylinder, grating-lobe behavior at 64 mm
         ~ 1.24 lambda pitch for 5.8 GHz, mirror ambiguity at z = +/-40 mm).
      2. Equal two-target split (horizontal & vertical).
      3. Born-TV reconstruction on:
         (a) Horizontal slice (z = 0, radius 110 mm) with an irregular
             multi-inclusion phantom (star-shaped + 3 dense + 1 low-density).
         (b) Vertical slice (y = 0, x in [-100, 100], z in [-140, 140]) with
             four vertically/laterally offset inclusions — showing why 16x1
             collapses vertically (mirror-symmetric blur) while 16x8 resolves
             height!
  * Model uses the same Born forward operator for synthetic data and inversion
    (with 20 dB complex Gaussian noise + 0.5 deg / 0.5% per-port static cal
    error). It is an ideal coherent scalar comparison, NOT a full-wave EM or
    hardware measurement.

Outputs:
  results/tomography/a16_stack8/summary.json
  results/tomography/a16_stack8/psf_comparison.png
  results/tomography/a16_stack8/recon_horizontal.png
  results/tomography/a16_stack8/recon_vertical.png
  renders/a16_16x1_vs_16x8_reconstruction.png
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
OUT = ROOT / "results" / "tomography" / "a16_stack8"
RENDER_DIR = ROOT / "renders"

C_MM_GHZ = 299.792458
HOUSING_AF_MM = 64.0
HEX_CIRCUMRADIUS_MM = HOUSING_AF_MM / math.sqrt(3.0)
ROW_PITCH_MM = HOUSING_AF_MM * math.sqrt(3.0) / 2.0  # 55.4256 mm
N_PER_RING = 16
RING_RADIUS_MM = HOUSING_AF_MM / (2.0 * math.sin(math.pi / N_PER_RING))  # 164.0266 mm


def array_nodes_3d(n_rings: int, n_per_ring: int = N_PER_RING,
                   radius_mm: float = RING_RADIUS_MM,
                   row_pitch_mm: float = ROW_PITCH_MM) -> np.ndarray:
    """Return [N_total, 3] node centres (x, y, z) in mm.

    Odd rings are rotated by half a horizontal step (360 / (2*N) = 11.25 deg)
    so pointy-top hexagonal housings nest vertically.
    """
    pts = []
    z0 = -0.5 * (n_rings - 1) * row_pitch_mm
    dtheta = 2.0 * math.pi / n_per_ring
    for row in range(n_rings):
        z = z0 + row * row_pitch_mm
        offset = 0.5 * dtheta if (row % 2 == 1) else 0.0
        thetas = np.arange(n_per_ring) * dtheta + offset
        x = radius_mm * np.cos(thetas)
        y = radius_mm * np.sin(thetas)
        zs = np.full(n_per_ring, z)
        pts.append(np.column_stack([x, y, zs]))
    return np.vstack(pts)


def psf_1d_line(nodes_mm: np.ndarray, freqs_ghz: np.ndarray,
                focus_mm: np.ndarray, line_pts_mm: np.ndarray) -> np.ndarray:
    """Coherent multistatic delay-and-sum PSF amplitude along line_pts_mm.

    Uses all ordered off-diagonal TX != RX pairs, matching the repo's scalar
    phase-only PSF convention with 3-D spherical distance.
    """
    # Distances: [N_nodes, M_pts]
    r_focus = np.linalg.norm(nodes_mm - focus_mm[None, :], axis=1)  # [N]
    r_pts = np.linalg.norm(line_pts_mm[:, None, :] - nodes_mm[None, :, :], axis=2)  # [M, N]
    # Phase relative to focus: sum_{tx != rx} sum_f exp(j k (r_tx + r_rx - rf_tx - rf_rx))
    # Factored! Sum_{tx,rx} a_tx a_rx - sum_tx a_tx^2 where a_n(p) = exp(j k (r_n(p) - rf_n)).
    dr = r_pts - r_focus[None, :]  # [M, N]
    acc = np.zeros(len(line_pts_mm), dtype=np.complex128)
    for f in freqs_ghz:
        k = 2.0 * math.pi * f / C_MM_GHZ
        a = np.exp(1j * k * dr)  # [M, N]
        s = a.sum(axis=1)
        acc += s * s - (a * a).sum(axis=1)
    mag = np.abs(acc)
    return mag / mag.max() if mag.max() > 0 else mag


def fwhm_mm(coords: np.ndarray, profile: np.ndarray, center: float = 0.0) -> float | None:
    """Full width at half maximum around center; returns None if never < 0.5."""
    p = profile / profile.max()
    idx_c = int(np.argmin(np.abs(coords - center)))
    # Search left and right from center
    left_idx = np.where(p[:idx_c + 1] <= 0.5)[0]
    right_idx = np.where(p[idx_c:] <= 0.5)[0]
    if len(left_idx) == 0 or len(right_idx) == 0:
        return None
    i_l = left_idx[-1]
    if i_l + 1 <= idx_c and p[i_l + 1] != p[i_l]:
        x_l = coords[i_l] + (0.5 - p[i_l]) / (p[i_l + 1] - p[i_l]) * (coords[i_l + 1] - coords[i_l])
    else:
        x_l = coords[i_l]
    i_r = idx_c + right_idx[0]
    if i_r - 1 >= idx_c and p[i_r] != p[i_r - 1]:
        x_r = coords[i_r - 1] + (0.5 - p[i_r - 1]) / (p[i_r] - p[i_r - 1]) * (coords[i_r] - coords[i_r - 1])
    else:
        x_r = coords[i_r]
    return float(x_r - x_l)


def peak_sidelobe_db(coords: np.ndarray, profile: np.ndarray,
                     center: float, mainlobe_half_mm: float) -> float:
    p = profile / profile.max()
    side = p[np.abs(coords - center) > mainlobe_half_mm]
    if len(side) == 0 or side.max() <= 0:
        return -100.0
    return float(20.0 * math.log10(side.max()))


def psf_2d_map(nodes_mm: np.ndarray, freqs_ghz: np.ndarray,
               focus_mm: np.ndarray, grid_pts_mm: np.ndarray,
               chunk: int = 250) -> np.ndarray:
    r_focus = np.linalg.norm(nodes_mm - focus_mm[None, :], axis=1)
    out = np.empty(len(grid_pts_mm), dtype=float)
    for start in range(0, len(grid_pts_mm), chunk):
        pts = grid_pts_mm[start:start + chunk]
        r_pts = np.linalg.norm(pts[:, None, :] - nodes_mm[None, :, :], axis=2)
        dr = r_pts - r_focus[None, :]
        acc = np.zeros(len(pts), dtype=np.complex128)
        for f in freqs_ghz:
            k = 2.0 * math.pi * f / C_MM_GHZ
            a = np.exp(1j * k * dr)
            s = a.sum(axis=1)
            acc += s * s - (a * a).sum(axis=1)
        out[start:start + chunk] = np.abs(acc)
    return out / out.max()


def two_target_split_mm(nodes_mm: np.ndarray, freqs_ghz: np.ndarray,
                        axis: str, max_sep_mm: float = 160.0) -> float | None:
    """Smallest separation where midpoint dips to <= 0.707 (-3 dB) of the two peaks."""
    u = np.linspace(-120, 120, 481)
    for sep in np.arange(8.0, max_sep_mm + 0.5, 2.0):
        half = 0.5 * sep
        if axis == "H":
            p1 = np.array([-half, 0.0, 0.0])
            p2 = np.array([half, 0.0, 0.0])
            line = np.column_stack([u, np.zeros_like(u), np.zeros_like(u)])
        else:
            p1 = np.array([0.0, 0.0, -half])
            p2 = np.array([0.0, 0.0, half])
            line = np.column_stack([np.zeros_like(u), np.zeros_like(u), u])
        # Incoherent intensity sum of two equal targets
        a1 = psf_1d_line(nodes_mm, freqs_ghz, p1, line)
        a2 = psf_1d_line(nodes_mm, freqs_ghz, p2, line)
        comb = np.sqrt(a1 ** 2 + a2 ** 2)
        comb /= comb.max()
        mid = comb[len(u) // 2]
        left_pk = comb[:len(u) // 2].max()
        right_pk = comb[len(u) // 2 + 1:].max()
        if mid <= 0.707 * min(left_pk, right_pk):
            return float(sep)
    return None


class Born3DSlice:
    """3-D scalar Born operator from a 2-D planar slice in 3-D space.

    Maps a real density vector x on `points_mm` ([M, 3]) to complex scattered
    fields S[f, tx, rx] using G_3D(r) = exp(jkr) / (4*pi*r).
    """

    def __init__(self, nodes_mm: np.ndarray, points_mm: np.ndarray,
                 mask: np.ndarray, shape: tuple[int, int],
                 pixel_area_mm2: float, freqs_ghz: np.ndarray,
                 contrast_per_density: float = 0.15):
        self.nodes_mm = np.asarray(nodes_mm, float)
        self.points_mm = np.asarray(points_mm, float)
        self.mask = mask
        self.shape = shape
        self.freqs_ghz = np.asarray(freqs_ghz, float)
        self.n_nodes = len(self.nodes_mm)
        self.n_freq = len(self.freqs_ghz)
        self.n_inside = len(self.points_mm)
        self.n_data = self.n_freq * self.n_nodes * (self.n_nodes - 1)
        # Precompute distances [N_nodes, M_pts]
        self.r = np.linalg.norm(
            self.nodes_mm[:, None, :] - self.points_mm[None, :, :], axis=2
        )
        self.G = []
        self._GcT = []
        self.coeffs = []
        for f in self.freqs_ghz:
            k = 2.0 * math.pi * f / C_MM_GHZ
            G = np.exp(1j * k * self.r) / (4.0 * math.pi * self.r)
            self.G.append(G)
            self._GcT.append(G.conj().T)
            self.coeffs.append(contrast_per_density * (k * k) * pixel_area_mm2)
        self.coeffs = np.asarray(self.coeffs)

    def forward(self, v: np.ndarray) -> np.ndarray:
        out = np.empty((self.n_freq, self.n_nodes, self.n_nodes), complex)
        for fi, (G, c) in enumerate(zip(self.G, self.coeffs)):
            out[fi] = c * ((G * v[None, :]) @ G.T)
            np.fill_diagonal(out[fi], 0.0)
        return out

    def adjoint(self, field: np.ndarray) -> np.ndarray:
        y = field.copy()
        idx = np.arange(self.n_nodes)
        y[:, idx, idx] = 0.0
        out = np.zeros(self.n_inside, complex)
        for fi, (GcT, c) in enumerate(zip(self._GcT, self.coeffs)):
            z = GcT @ y[fi]
            out += np.conj(c) * (z * GcT).sum(axis=1)
        return out


def tv_val_grad(image: np.ndarray, delta: float = 0.02):
    dx = np.zeros_like(image)
    dy = np.zeros_like(image)
    dx[:, :-1] = image[:, 1:] - image[:, :-1]
    dy[:-1, :] = image[1:, :] - image[:-1, :]
    norm = np.sqrt(dx * dx + dy * dy + delta * delta)
    tv = float(norm.mean())
    gx = dx / norm
    gy = dy / norm
    grad = np.zeros_like(image)
    grad[:, :-1] -= gx[:, :-1]
    grad[:, 1:] += gx[:, :-1]
    grad[:-1, :] -= gy[:-1, :]
    grad[1:, :] += gy[:-1, :]
    return tv, grad / image.size


def add_noise_and_cal(scattered: np.ndarray, snr_db: float = 20.0,
                      amp_std: float = 0.005, phase_deg: float = 0.5,
                      seed: int = 20261228) -> np.ndarray:
    n_freq, n_nodes, _ = scattered.shape
    off = ~np.eye(n_nodes, dtype=bool)
    rms = np.sqrt(np.mean(np.abs(scattered[:, off]) ** 2))
    sigma = rms / (10.0 ** (snr_db / 20.0))
    rng = np.random.default_rng(seed)
    amp = 1.0 + amp_std * rng.standard_normal((n_freq, n_nodes))
    ph = np.deg2rad(phase_deg) * rng.standard_normal((n_freq, n_nodes))
    cal = amp * np.exp(1j * ph)
    y = scattered * (cal[:, :, None] * cal[:, None, :])
    noise = (rng.standard_normal(y.shape) + 1j * rng.standard_normal(y.shape)) * sigma / math.sqrt(2.0)
    noise[:, ~off] = 0.0
    return y + noise


def solve_tv(op: Born3DSlice, measured: np.ndarray, lam_frac: float = 0.02,
             maxiter: int = 80, tv_delta: float = 0.02):
    # Scale data term by signal energy so lam_frac is comparable across 16 vs 128 nodes & bands!
    off = ~np.eye(op.n_nodes, dtype=bool)
    scale = float(np.mean(np.abs(measured[:, off]) ** 2))
    lam = lam_frac

    def obj(v):
        img = np.zeros(op.shape, float)
        img[op.mask] = v
        res = op.forward(v) - measured
        data_term = 0.5 * float(np.sum(np.abs(res) ** 2)) / (op.n_data * scale)
        grad = np.real(op.adjoint(res)) / (op.n_data * scale)
        tv, gtv = tv_val_grad(img, tv_delta)
        return data_term + lam * tv, grad + lam * gtv[op.mask]

    res = minimize(
        obj, np.zeros(op.n_inside), method="L-BFGS-B", jac=True,
        bounds=[(0.0, 1.0)] * op.n_inside,
        options=dict(maxiter=maxiter, maxcor=15, ftol=0.0, gtol=1e-8),
    )
    img = np.zeros(op.shape, float)
    img[op.mask] = res.x
    return img, res


def metrics(truth: np.ndarray, recon: np.ndarray, mask: np.ndarray) -> dict:
    t = truth[mask]
    r = recon[mask]
    rmse = float(np.sqrt(np.mean((r - t) ** 2)))
    nrmse = float(rmse / (np.sqrt(np.mean(t ** 2)) + 1e-12))
    corr = float(np.corrcoef(t, r)[0, 1]) if np.std(r) > 1e-12 else 0.0
    cos = float(np.dot(t, r) / (np.linalg.norm(t) * np.linalg.norm(r) + 1e-12))
    return {"rmse": rmse, "nrmse": nrmse, "corr": corr, "cosine": cos}


def make_horizontal_phantom(step_mm: float = 5.0, radius_mm: float = 110.0):
    """Desktop-sized irregular multi-inclusion horizontal phantom inside z=0."""
    n = int(round(2.0 * radius_mm / step_mm))
    c = -radius_mm + 0.5 * step_mm + np.arange(n) * step_mm
    X, Y = np.meshgrid(c, c, indexing="ij")
    mask = X ** 2 + Y ** 2 <= radius_mm ** 2
    r = np.hypot(X, Y)
    th = np.arctan2(Y, X)
    boundary = 82.0 * (1.0 + 0.14 * np.sin(3 * th + 0.4) + 0.08 * np.sin(5 * th - 0.7))
    support = (r <= boundary) & mask
    base = 0.40 + 0.08 * np.sin(0.035 * X + 0.2) * np.cos(0.030 * Y - 0.3)
    inclusions = [
        (30.0, 22.0, 13.0, +0.42),
        (-34.0, 16.0, 15.0, +0.36),
        (10.0, -40.0, 12.0, +0.38),
        (-16.0, -10.0, 14.0, -0.32),
    ]
    for x0, y0, sig, amp in inclusions:
        base += amp * np.exp(-((X - x0) ** 2 + (Y - y0) ** 2) / (2.0 * sig ** 2))
    truth = np.where(support, np.clip(base, 0.04, 1.0), 0.0)
    pts = np.column_stack([X[mask], Y[mask], np.zeros(mask.sum())])
    return c, X, Y, mask, truth, pts


def make_vertical_phantom(step_mm: float = 6.0, half_x: float = 96.0, half_z: float = 132.0):
    """Vertical x-z cross-section phantom (y=0) with 4 height-separated targets."""
    nx = int(round(2.0 * half_x / step_mm))
    nz = int(round(2.0 * half_z / step_mm))
    cx = -half_x + 0.5 * step_mm + np.arange(nx) * step_mm
    cz = -half_z + 0.5 * step_mm + np.arange(nz) * step_mm
    X, Z = np.meshgrid(cx, cz, indexing="ij")
    mask = np.ones_like(X, dtype=bool)
    # Soft cylinder + 4 distinct inclusions at different heights (incl. asymmetric z!)
    body = (np.abs(X) <= 72.0) & (np.abs(Z) <= 108.0)
    base = np.where(body, 0.32, 0.0)
    # Intentionally asymmetric in z so 16x1 mirror ambiguity is unmistakably visible!
    targets = [
        (-32.0, +72.0, 13.0, +0.58),
        (+30.0, +36.0, 11.0, +0.52),
        (-22.0, -24.0, 14.0, +0.62),
        (+34.0, -78.0, 12.0, +0.55),
    ]
    for x0, z0, sig, amp in targets:
        base += amp * np.exp(-((X - x0) ** 2 + (Z - z0) ** 2) / (2.0 * sig ** 2))
    truth = np.clip(base, 0.0, 1.0)
    pts = np.column_stack([X[mask], np.zeros(mask.sum()), Z[mask]])
    return cx, cz, X, Z, mask, truth, pts


def main() -> None:
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    RENDER_DIR.mkdir(parents=True, exist_ok=True)

    nodes_1 = array_nodes_3d(1)
    nodes_8 = array_nodes_3d(8)
    print(f"16x1: {len(nodes_1)} nodes, z={nodes_1[:,2].min():.1f}..{nodes_1[:,2].max():.1f} mm")
    print(f"16x8: {len(nodes_8)} nodes, z={nodes_8[:,2].min():.1f}..{nodes_8[:,2].max():.1f} mm "
          f"(outer housing height {7*ROW_PITCH_MM + 2*HEX_CIRCUMRADIUS_MM:.2f} mm)")

    # --- Geometry / cylinder clearance check ---
    geom = {
        "housing_af_mm": HOUSING_AF_MM,
        "hex_circumradius_mm": HEX_CIRCUMRADIUS_MM,
        "row_pitch_mm": ROW_PITCH_MM,
        "ring_radius_pcb_mm": RING_RADIUS_MM,
        "ring_diameter_pcb_mm": 2.0 * RING_RADIUS_MM,
        "nodes_16x1": int(len(nodes_1)),
        "nodes_16x8": int(len(nodes_8)),
        "ordered_pairs_16x1": int(16 * 15),
        "ordered_pairs_16x8": int(128 * 127),
        "odd_row_rotation_deg": 360.0 / (2 * N_PER_RING),
        "stack8_row_center_span_mm": float(7 * ROW_PITCH_MM),
        "stack8_outer_envelope_height_mm": float(7 * ROW_PITCH_MM + 2 * HEX_CIRCUMRADIUS_MM),
        "front_housing_radius_mm": float(RING_RADIUS_MM - 8.835),
        "front_housing_horiz_chord_mm": float(2 * (RING_RADIUS_MM - 8.835) * math.sin(math.pi / N_PER_RING)),
        "front_housing_horiz_interference_mm": float(HOUSING_AF_MM - 2 * (RING_RADIUS_MM - 8.835) * math.sin(math.pi / N_PER_RING)),
        "front_housing_diag_center_dist_mm": float(math.hypot(2 * (RING_RADIUS_MM - 8.835) * math.sin(math.pi / (2 * N_PER_RING)), ROW_PITCH_MM)),
        "non_overlapping_front_pcb_diameter_mm": float(2 * (HOUSING_AF_MM / (2 * math.tan(math.pi / N_PER_RING)) + 8.835)),
    }

    # --- 1. PSF & Two-Target Split Comparison ---
    f24_full = np.linspace(2.400, 2.480, 81)
    f24_single = np.linspace(2.415, 2.465, 51)
    f58_psf = np.linspace(5.725, 5.875, 151)

    ux = np.linspace(-130, 130, 521)
    uz = np.linspace(-200, 200, 801)
    line_x = np.column_stack([ux, np.zeros_like(ux), np.zeros_like(ux)])
    line_z = np.column_stack([np.zeros_like(uz), np.zeros_like(uz), uz])
    origin = np.array([0.0, 0.0, 0.0])

    psf_summary = {}
    psf_curves = {}
    for band_name, freqs in [("2.4GHz_80MHz", f24_full), ("2.4GHz_50MHz", f24_single), ("5.8GHz_150MHz", f58_psf)]:
        psf_summary[band_name] = {}
        for arr_name, nodes in [("16x1", nodes_1), ("16x8", nodes_8)]:
            px = psf_1d_line(nodes, freqs, origin, line_x)
            pz = psf_1d_line(nodes, freqs, origin, line_z)
            hx = fwhm_mm(ux, px)
            hz = fwhm_mm(uz, pz)
            psl_x = peak_sidelobe_db(ux, px, 0.0, (hx or 40.0) * 1.1)
            psl_z = peak_sidelobe_db(uz, pz, 0.0, (hz or 120.0) * 1.1)
            # Off-axis mirror check: focus at (0, 0, +40), measure peak at z=-40 vs z=+40
            f_off = np.array([0.0, 0.0, 40.0])
            pz_off = psf_1d_line(nodes, freqs, f_off, line_z)
            val_plus = float(pz_off[np.argmin(np.abs(uz - 40.0))])
            val_minus = float(pz_off[np.argmin(np.abs(uz + 40.0))])
            # Two-target splits
            split_h = two_target_split_mm(nodes, freqs, "H")
            split_v = two_target_split_mm(nodes, freqs, "V") if arr_name == "16x8" else None
            psf_summary[band_name][arr_name] = {
                "horiz_fwhm_mm": hx,
                "vert_fwhm_mm": hz,
                "horiz_psl_db_within_130mm": psl_x,
                "vert_psl_db_within_200mm": psl_z,
                "mirror_ratio_z_minus40_to_plus40": val_minus / max(val_plus, 1e-12),
                "split_h_mm": split_h,
                "split_v_mm": split_v,
            }
            psf_curves[(band_name, arr_name)] = (px, pz, pz_off)
            print(f"PSF {band_name:14s} {arr_name}: H={hx:.1f} mm (PSL {psl_x:.1f} dB, split {split_h}), "
                  f"V={f'{hz:.1f}' if hz else 'None'} mm (mirror {val_minus/val_plus:.3f})")

    # 2-D XZ PSF map at (0,0,0) for 2.4 GHz & 5.8 GHz
    mx = np.linspace(-110, 110, 111)
    mz = np.linspace(-130, 130, 131)
    MX, MZ = np.meshgrid(mx, mz, indexing="ij")
    xz_pts = np.column_stack([MX.ravel(), np.zeros(MX.size), MZ.ravel()])
    # Use 17 tones for fast 2-D PSF visualization (indistinguishable visually from 81/151)
    f24_vis = np.linspace(2.400, 2.480, 17)
    f58_vis = np.linspace(5.725, 5.875, 21)
    psf_xz = {
        ("2.4GHz", "16x1"): psf_2d_map(nodes_1, f24_vis, origin, xz_pts).reshape(MX.shape),
        ("2.4GHz", "16x8"): psf_2d_map(nodes_8, f24_vis, origin, xz_pts).reshape(MX.shape),
        ("5.8GHz", "16x1"): psf_2d_map(nodes_1, f58_vis, origin, xz_pts).reshape(MX.shape),
        ("5.8GHz", "16x8"): psf_2d_map(nodes_8, f58_vis, origin, xz_pts).reshape(MX.shape),
    }

    # --- 2. Born-TV Reconstructions ---
    # Use clean subset of tones (17 for 2.4 GHz, 21 for 5.8 GHz) so 128-node 3-D Born
    # runs fast and accurately in memory.
    f24_rec = np.linspace(2.400, 2.480, 17)
    f58_rec = np.linspace(5.725, 5.875, 21)

    ch, Xh, Yh, mask_h, truth_h, pts_h = make_horizontal_phantom(step_mm=5.0, radius_mm=110.0)
    cxv, czv, Xv, Zv, mask_v, truth_v, pts_v = make_vertical_phantom(step_mm=6.0, half_x=96.0, half_z=132.0)

    recon_summary = {"horizontal_z0": {}, "vertical_y0": {}}
    recon_h = {}
    recon_v = {}

    for band_label, freqs, lam_h, lam_v in [
        ("2.4GHz_80MHz", f24_rec, 0.015, 0.015),
        ("5.8GHz_150MHz", f58_rec, 0.012, 0.012),
    ]:
        recon_summary["horizontal_z0"][band_label] = {}
        recon_summary["vertical_y0"][band_label] = {}
        for arr_name, nodes in [("16x1", nodes_1), ("16x8", nodes_8)]:
            # Horizontal slice (z=0)
            op_h = Born3DSlice(nodes, pts_h, mask_h, truth_h.shape, 25.0, freqs)
            y_h = add_noise_and_cal(op_h.forward(truth_h[mask_h]), snr_db=20.0, seed=101)
            img_h, res_h = solve_tv(op_h, y_h, lam_frac=lam_h, maxiter=80)
            mh = metrics(truth_h, img_h, mask_h)
            mh["iters"] = int(res_h.nit)
            recon_summary["horizontal_z0"][band_label][arr_name] = mh
            recon_h[(band_label, arr_name)] = img_h
            print(f"HORIZ {band_label:14s} {arr_name}: corr={mh['corr']:.4f} nrmse={mh['nrmse']:.4f} (nit={res_h.nit})")

            # Vertical slice (y=0)
            op_v = Born3DSlice(nodes, pts_v, mask_v, truth_v.shape, 36.0, freqs)
            y_v = add_noise_and_cal(op_v.forward(truth_v[mask_v]), snr_db=20.0, seed=202)
            img_v, res_v = solve_tv(op_v, y_v, lam_frac=lam_v, maxiter=80)
            mv = metrics(truth_v, img_v, mask_v)
            mv["iters"] = int(res_v.nit)
            recon_summary["vertical_y0"][band_label][arr_name] = mv
            recon_v[(band_label, arr_name)] = img_v
            print(f"VERT  {band_label:14s} {arr_name}: corr={mv['corr']:.4f} nrmse={mv['nrmse']:.4f} (nit={res_v.nit})")

    # Sequential TX timing budget (A15 contract: 4 pol slots/TX, 100-500 slots/s)
    timing = {}
    for arr_name, n in [("16x1", 16), ("16x8", 128)]:
        slots_ch = n * 4
        timing[arr_name] = {
            "slots_per_channel_4pol": slots_ch,
            "time_per_channel_s_500_to_100sps": [slots_ch / 500.0, slots_ch / 100.0],
            "time_4ch_ht20_s_500_to_100sps": [4 * slots_ch / 500.0, 4 * slots_ch / 100.0],
            "ordered_pairs_per_bin_pol": n * (n - 1),
            "cost_multiplier_vs_16x1_linear": n / 16.0,
        }

    # --- 3. Save summary JSON ---
    summary = {
        "status": "ideal coherent 3-D scalar Born model; same forward operator for data and inversion; not full-wave EM or hardware",
        "geometry": geom,
        "psf": psf_summary,
        "reconstruction": recon_summary,
        "sequential_tx_timing": timing,
        "runtime_s": round(time.time() - t0, 2),
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")

    # --- 4. Render publication-clear composite figure ---
    fig = plt.figure(figsize=(15.5, 11.5), constrained_layout=True)
    gs = fig.add_gridspec(3, 5, height_ratios=[1.0, 1.0, 1.0])

    # Row 0: Horizontal z=0 truth + 16x1/16x8 at 2.4 & 5.8 GHz
    def draw_h(ax, data, title):
        shown = np.where(mask_h, data, np.nan)
        im = ax.imshow(shown.T, origin="lower", extent=[-110, 110, -110, 110],
                       vmin=0.0, vmax=1.0, cmap="viridis")
        ax.set_title(title, fontsize=9.5)
        ax.set_xlabel("x (mm)", fontsize=8)
        ax.set_ylabel("y (mm)", fontsize=8)
        ax.tick_params(labelsize=7.5)
        return im

    im_h = draw_h(fig.add_subplot(gs[0, 0]), truth_h, "Ground Truth (z = 0)\nHorizontal slice")
    for col, (bl, short) in enumerate([("2.4GHz_80MHz", "2.4 GHz"), ("5.8GHz_150MHz", "5.8 GHz")]):
        for j, an in enumerate(["16x1", "16x8"]):
            m = recon_summary["horizontal_z0"][bl][an]
            draw_h(
                fig.add_subplot(gs[0, 1 + col * 2 + j]),
                recon_h[(bl, an)],
                f"{short} · {an}\nr={m['corr']:.3f}, NRMSE={m['nrmse']:.3f}",
            )

    # Row 1: Vertical y=0 truth + 16x1/16x8 at 2.4 & 5.8 GHz
    def draw_v(ax, data, title):
        im = ax.imshow(data.T, origin="lower", extent=[-96, 96, -132, 132],
                       vmin=0.0, vmax=1.0, cmap="viridis", aspect="auto")
        ax.axhline(0, color="w", ls="--", lw=0.6, alpha=0.5)
        ax.set_title(title, fontsize=9.5)
        ax.set_xlabel("x (mm)", fontsize=8)
        ax.set_ylabel("z (mm)", fontsize=8)
        ax.tick_params(labelsize=7.5)
        return im

    draw_v(fig.add_subplot(gs[1, 0]), truth_v, "Ground Truth (y = 0)\nVertical x-z slice")
    for col, (bl, short) in enumerate([("2.4GHz_80MHz", "2.4 GHz"), ("5.8GHz_150MHz", "5.8 GHz")]):
        for j, an in enumerate(["16x1", "16x8"]):
            m = recon_summary["vertical_y0"][bl][an]
            draw_v(
                fig.add_subplot(gs[1, 1 + col * 2 + j]),
                recon_v[(bl, an)],
                f"{short} · {an}\nr={m['corr']:.3f}, NRMSE={m['nrmse']:.3f}",
            )

    # Row 2: 2-D XZ PSF (dB) + 1-D PSF cuts
    for idx, (bl, an) in enumerate([("2.4GHz", "16x1"), ("2.4GHz", "16x8"), ("5.8GHz", "16x1"), ("5.8GHz", "16x8")]):
        ax = fig.add_subplot(gs[2, idx])
        p_db = 20.0 * np.log10(np.clip(psf_xz[(bl, an)], 1e-3, 1.0))
        ax.imshow(p_db.T, origin="lower", extent=[-110, 110, -130, 130],
                  vmin=-30, vmax=0, cmap="inferno", aspect="auto")
        ax.set_title(f"PSF (dB) · {bl} {an}", fontsize=9.5)
        ax.set_xlabel("x (mm)", fontsize=8)
        ax.set_ylabel("z (mm)", fontsize=8)
        ax.tick_params(labelsize=7.5)

    # Last cell: 1-D vertical PSF mirror test at focus z = +40 mm
    ax_m = fig.add_subplot(gs[2, 4])
    ax_m.plot(uz, psf_curves[("2.4GHz_80MHz", "16x1")][2], label="2.4G 16×1", ls="--", lw=1.2)
    ax_m.plot(uz, psf_curves[("2.4GHz_80MHz", "16x8")][2], label="2.4G 16×8", lw=1.4)
    ax_m.plot(uz, psf_curves[("5.8GHz_150MHz", "16x8")][2], label="5.8G 16×8", lw=1.2)
    ax_m.axvline(40, color="k", ls=":", lw=0.8, label="target z=+40")
    ax_m.set_xlim(-140, 140)
    ax_m.set_ylim(0, 1.05)
    ax_m.set_title("Height Focus (z=+40 mm)\nMirror ambiguity test", fontsize=9.5)
    ax_m.set_xlabel("z (mm)", fontsize=8)
    ax_m.set_ylabel("norm. |PSF|", fontsize=8)
    ax_m.legend(fontsize=7, loc="upper left")
    ax_m.tick_params(labelsize=7.5)

    fig.suptitle(
        "SAWAIZ A16 (D = 328.05 mm) · 16×1 Single Ring vs. 16×8 Hex-Stacked (128 Nodes, Odd Rows Rotated 11.25°)\n"
        "Ideal coherent 3-D scalar Born-TV (20 dB SNR, 0.5°/0.5% static port cal error) — model result, not measured hardware",
        fontsize=11.5, fontweight="bold",
    )
    out_png = RENDER_DIR / "a16_16x1_vs_16x8_reconstruction.png"
    fig.savefig(out_png, dpi=160)
    fig.savefig(OUT / "a16_16x1_vs_16x8_reconstruction.png", dpi=160)
    plt.close(fig)
    print(f"wrote {OUT / 'summary.json'} and {out_png} in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
