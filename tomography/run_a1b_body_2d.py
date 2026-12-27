"""Synthetic A1b one-layer torso slice with multi-capture empty-reference data.

The torso is a stylised 2-D anatomical model with IT'IS/Gabriel dielectric
values at 2.44 GHz. Eight paired empty/loaded captures are generated with
receiver noise, static per-port calibration errors and per-capture common
gain/phase drift. Empty captures are used for direct-field nulling and noise
estimation; coherent averaging of the repeated captures supplies denoising.

The forward model remains a linearised 2-D scalar Born model. The real tissue
contrast is high, so this is a data-processing/geometry stress test, not a
full-wave or clinical reconstruction.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import tempfile
import time
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", tempfile.gettempdir())
import numpy as np

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.patches import Circle, Patch

from hex_analysis import psf as scalar_psf

from .body import (
    EPS0_F_PER_M,
    TISSUE_ID,
    TISSUE_NAMES,
    TISSUE_PROPERTIES,
    make_body_phantom,
)
from .born2d import (
    BornLayer,
    make_multicapture_measurements,
    null_correct_and_drift_correct,
)
from .geometry import (
    A1B_RING_RADIUS_MM,
    C_MM_GHZ,
    FREQUENCIES_GHZ,
    N_NODES,
    RECON_STEP_MM,
    TARGET_RADIUS_MM,
    TRUTH_STEP_MM,
    make_grid,
    ring_nodes,
)
from .inverse import dielectric_metrics, reconstruct_complex

OMEGA_2440 = 2.0 * np.pi * 2.44e9
TISSUE_COLORS = [
    "#ffffff",  # air
    "#e8b04a",  # skin
    "#f1d55a",  # fat
    "#c95b5b",  # muscle
    "#5d7db3",  # lung
    "#e36aa5",  # heart muscle
    "#8f1d2c",  # blood
    "#e9e1c8",  # cortical bone
    "#b8a37b",  # cancellous bone
]


def json_ready(value):
    if isinstance(value, dict):
        return {str(k): json_ready(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_ready(v) for v in value]
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, (np.floating, np.integer)):
        return value.item()
    return value


def write_csv(path: Path, header, rows):
    with path.open("w", newline="") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def save_tables(out: Path):
    rows = []
    for name in TISSUE_NAMES:
        eps_r, sigma = TISSUE_PROPERTIES[name]
        eps_imag = sigma / (OMEGA_2440 * EPS0_F_PER_M)
        loss_tangent = eps_imag / eps_r if eps_r else 0.0
        rows.append([name, f"{eps_r:.6f}", f"{sigma:.6f}",
                     f"{eps_imag:.6f}", f"{loss_tangent:.6f}"])
    write_csv(
        out / "tissue_properties_2440MHz.csv",
        ["tissue", "epsilon_r", "sigma_eff_s_per_m", "epsilon_imaginary",
         "loss_tangent"],
        rows,
    )
    nodes_mm, angles = ring_nodes()
    write_csv(
        out / "frequencies.csv",
        ["index", "frequency_ghz"],
        [[i, f"{freq:.6f}"] for i, freq in enumerate(FREQUENCIES_GHZ)],
    )
    rows = []
    pair_index = 0
    for tx in range(N_NODES):
        for rx in range(N_NODES):
            if tx == rx:
                continue
            rows.append([
                pair_index, tx, rx,
                f"{np.rad2deg(angles[tx]):.6f}", f"{np.rad2deg(angles[rx]):.6f}",
                f"{nodes_mm[tx, 0]:.6f}", f"{nodes_mm[tx, 1]:.6f}",
                f"{nodes_mm[rx, 0]:.6f}", f"{nodes_mm[rx, 1]:.6f}",
            ])
            pair_index += 1
    write_csv(
        out / "channels.csv",
        ["pair_index", "tx_index", "rx_index", "tx_angle_deg", "rx_angle_deg",
         "tx_x_mm", "tx_y_mm", "rx_x_mm", "rx_y_mm"],
        rows,
    )
    return nodes_mm


def data_error(reference, estimate):
    reference = np.asarray(reference)
    estimate = np.asarray(estimate)
    off = ~np.eye(reference.shape[-1], dtype=bool)
    return float(
        np.linalg.norm((estimate - reference)[..., off])
        / np.linalg.norm(reference[..., off])
    )


def block_metrics(truth_eps, truth_sigma, rec_eps, rec_sigma, mask,
                  factor=6):
    """Resolution-matched errors after averaging into factor x factor blocks.

    A 6x6 block is 30 mm on the 5 mm grid, close to the 32.2 mm single-layer
    PSF FWHM. The images are cropped to a centred multiple of the block size.
    """
    center = mask.shape[0] // 2
    n_blocks = mask.shape[0] // factor
    start = center - n_blocks * factor // 2
    sl = slice(start, start + n_blocks * factor)
    def blocks(image):
        return image[sl, sl].reshape(
            n_blocks, factor, n_blocks, factor
        ).mean(axis=(1, 3))
    mask_b = blocks(mask.astype(float)) > 0.99
    eps_b = float(
        np.linalg.norm(blocks(rec_eps)[mask_b] - blocks(truth_eps)[mask_b])
        / np.linalg.norm(blocks(truth_eps)[mask_b])
    )
    sig_b = float(
        np.linalg.norm(blocks(rec_sigma)[mask_b] - blocks(truth_sigma)[mask_b])
        / np.linalg.norm(blocks(truth_sigma)[mask_b])
    )
    return {
        "block_size_mm": factor * RECON_STEP_MM,
        "n_blocks": int(mask_b.sum()),
        "epsilon_r_nrmse": eps_b,
        "epsilon_r_nrmse_percent": 100.0 * eps_b,
        "sigma_nrmse": sig_b,
        "sigma_nrmse_percent": 100.0 * sig_b,
    }


def plot_body(out: Path, phantom, nodes_mm):
    fig, axes = plt.subplots(2, 2, figsize=(15, 11), constrained_layout=True)

    ax = axes[0, 0]
    extent = (-490, 490, -490, 490)
    cmap = ListedColormap(TISSUE_COLORS)
    norm = BoundaryNorm(np.arange(len(TISSUE_NAMES) + 1) - 0.5, cmap.N)
    im = ax.imshow(phantom.tissue.T, origin="lower", extent=extent, cmap=cmap,
                   norm=norm, interpolation="nearest")
    ax.plot(np.r_[nodes_mm[:, 0], nodes_mm[0, 0]],
            np.r_[nodes_mm[:, 1], nodes_mm[0, 1]], color="black", lw=0.9)
    ax.scatter(nodes_mm[:, 0], nodes_mm[:, 1], s=26, facecolor="white",
               edgecolor="black", lw=0.7, zorder=5)
    ax.add_patch(Circle((0, 0), TARGET_RADIUS_MM, fill=False, ls="--",
                        lw=1.0, ec="black"))
    ax.set_xlim(-490, 490)
    ax.set_ylim(-490, 490)
    ax.set_aspect("equal")
    ax.set_xlabel("x (mm)")
    ax.set_ylabel("y (mm)")
    ax.set_title(f"A1b one-layer ring and stylised torso slice\n"
                 f"{N_NODES} nodes, R={A1B_RING_RADIUS_MM:.1f} mm, "
                 f"dashed = {TARGET_RADIUS_MM:.0f} mm target")

    ax = axes[0, 1]
    zoom = (-TARGET_RADIUS_MM, TARGET_RADIUS_MM,
            -TARGET_RADIUS_MM, TARGET_RADIUS_MM)
    # Use a light gray for air so the anatomy reads clearly on this panel.
    zoom_colors = ["#eef1f4"] + TISSUE_COLORS[1:]
    points = [Patch(facecolor=c, edgecolor="black", label=n)
              for c, n in zip(zoom_colors, TISSUE_NAMES)]
    im2 = ax.imshow(phantom.tissue.T, origin="lower", extent=zoom,
                    cmap=ListedColormap(zoom_colors), norm=norm,
                    interpolation="nearest")
    ax.set_aspect("equal")
    ax.set_xlabel("x (mm)")
    ax.set_ylabel("y (mm)")
    ax.set_title("Tissue compartments (screen orientation: +y anterior)")
    ax.legend(handles=points, loc="center left", bbox_to_anchor=(1.02, 0.5),
              frameon=False, fontsize=8)

    ax = axes[1, 0]
    im3 = ax.imshow(phantom.epsilon_r.T, origin="lower", extent=zoom,
                    cmap="viridis", interpolation="nearest")
    ax.set_aspect("equal")
    ax.set_xlabel("x (mm)")
    ax.set_ylabel("y (mm)")
    ax.set_title("Relative permittivity at 2.44 GHz")
    plt.colorbar(im3, ax=ax, shrink=0.82, label="epsilon_r")

    ax = axes[1, 1]
    im4 = ax.imshow(phantom.sigma.T, origin="lower", extent=zoom,
                    cmap="magma", interpolation="nearest")
    ax.set_aspect("equal")
    ax.set_xlabel("x (mm)")
    ax.set_ylabel("y (mm)")
    ax.set_title("Effective conductivity at 2.44 GHz")
    plt.colorbar(im4, ax=ax, shrink=0.82, label="sigma (S/m)")
    fig.savefig(out / "body_phantom.png", dpi=170)
    plt.close(fig)


def plot_reconstructions(out: Path, truth_eps, truth_sigma, results, grid):
    extent = (-TARGET_RADIUS_MM, TARGET_RADIUS_MM,
              -TARGET_RADIUS_MM, TARGET_RADIUS_MM)
    fig, axes = plt.subplots(2, 4, figsize=(18, 9), constrained_layout=True)
    cases = [
        ("Truth", truth_eps, truth_sigma),
        ("Single capture", results["single"]["eps_r"], results["single"]["sigma"]),
        ("8 captures", results["multicapture"]["eps_r"],
         results["multicapture"]["sigma"]),
        ("Ideal reference", results["ideal"]["eps_r"], results["ideal"]["sigma"]),
    ]
    for col, (name, eps_img, sig_img) in enumerate(cases):
        for row, (img, label, vmin, vmax, cmap) in enumerate([
            (eps_img, "epsilon_r", 1.0, 60.0, "viridis"),
            (sig_img, "sigma (S/m)", 0.0, 2.6, "magma"),
        ]):
            ax = axes[row, col]
            im = ax.imshow(img.T, origin="lower", extent=extent, cmap=cmap,
                           vmin=vmin, vmax=vmax, interpolation="nearest")
            ax.add_patch(Circle((0, 0), TARGET_RADIUS_MM, fill=False, ls="--",
                                lw=0.8, ec="white", alpha=0.6))
            ax.set_aspect("equal")
            ax.set_xlabel("x (mm)")
            ax.set_ylabel("y (mm)")
            if row == 0:
                ax.set_title(name)
            else:
                ax.set_title("")
            plt.colorbar(im, ax=ax, shrink=0.78, label=label)
    fig.suptitle(
        "Torso dielectric reconstruction: raw 5 mm maps (single vs 8-capture "
        "empty-nulled), with noiseless reference",
        fontsize=14,
    )
    fig.savefig(out / "reconstruction_comparison.png", dpi=155)
    plt.close(fig)


def plot_profiles(out: Path, grid, truth_eps, truth_sigma, results):
    centers = grid.centers_mm
    iy = int(np.argmin(np.abs(centers)))
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8), constrained_layout=True)
    panels = [
        ("epsilon_r", truth_eps[:, iy],
         [results[k]["eps_r"][:, iy] for k in ("single", "multicapture", "ideal")],
         "Relative permittivity"),
        ("sigma (S/m)", truth_sigma[:, iy],
         [results[k]["sigma"][:, iy] for k in ("single", "multicapture", "ideal")],
         "Effective conductivity (S/m)"),
    ]
    for ax, (ylabel, truth_profile, profiles, title) in zip(axes, panels):
        ax.plot(centers, truth_profile, "k-", lw=2.2, label="truth")
        for rec, label in zip(profiles, ("single capture", "8 captures", "ideal")):
            ax.plot(centers, rec, lw=1.2, label=label)
        ax.set_xlabel("x (mm)")
        ax.set_ylabel(ylabel)
        ax.set_title(f"{title}, y={centers[iy]:.1f} mm")
        ax.grid(alpha=0.25)
        ax.legend(fontsize=8)
    fig.savefig(out / "profiles.png", dpi=170)
    plt.close(fig)


def plot_multicapture(out: Path, summary):
    counts = summary["processing"]["data_error_by_capture_count"]
    keys = sorted(int(k) for k in counts)
    errors = [100.0 * counts[str(k)]["relative_rms_to_true_scatter"] for k in keys]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), constrained_layout=True)
    ax = axes[0]
    ax.plot(keys, errors, "o-", lw=1.6)
    for k, e in zip(keys, errors):
        ax.hlines(e, 1, k, color="0.85", zorder=0)
        ax.annotate(f"{e:.1f}%", (k, e), textcoords="offset points",
                    xytext=(0, 8), ha="center", fontsize=8)
    ax.set_xscale("log", base=2)
    ax.set_xticks(keys)
    ax.set_xticklabels([str(k) for k in keys])
    ax.set_xlabel("coherent captures averaged")
    ax.set_ylabel("relative RMS error vs noiseless scatter")
    ax.set_title("Empty-nulled multi-capture averaging")
    ax.grid(alpha=0.25)

    ax = axes[1]
    case_names = ["Single capture", "8 captures", "Ideal"]
    metrics = summary["reconstruction"]
    values_eps = [
        metrics["single"]["metrics"]["epsilon_r"]["nrmse_percent"],
        metrics["multicapture"]["metrics"]["epsilon_r"]["nrmse_percent"],
        metrics["ideal"]["metrics"]["epsilon_r"]["nrmse_percent"],
    ]
    values_sig = [
        metrics["single"]["metrics"]["sigma"]["nrmse_percent"],
        metrics["multicapture"]["metrics"]["sigma"]["nrmse_percent"],
        metrics["ideal"]["metrics"]["sigma"]["nrmse_percent"],
    ]
    x = np.arange(len(case_names))
    width = 0.35
    ax.bar(x - width / 2, values_eps, width, label="epsilon_r")
    ax.bar(x + width / 2, values_sig, width, label="sigma")
    ax.set_xticks(x)
    ax.set_xticklabels(case_names)
    ax.set_ylabel("raw 5 mm NRMSE (%)")
    ax.set_title("Reconstruction error (resolution-limited)")
    ax.legend()
    ax.grid(alpha=0.2, axis="y")
    fig.savefig(out / "multicapture_denoising.png", dpi=170)
    plt.close(fig)


def plot_resolution_matched(out: Path, truth_eps, truth_sigma, results,
                            mask, factor=6):
    n_blocks = mask.shape[0] // factor
    start = mask.shape[0] // 2 - n_blocks * factor // 2
    sl = slice(start, start + n_blocks * factor)
    def blocks(image):
        return image[sl, sl].reshape(
            n_blocks, factor, n_blocks, factor
        ).mean(axis=(1, 3))
    half_extent = n_blocks * factor / 2.0 * RECON_STEP_MM
    extent = (-half_extent, half_extent, -half_extent, half_extent)
    fig, axes = plt.subplots(2, 3, figsize=(15, 9), constrained_layout=True)
    cases = [
        ("Truth, 30 mm blocks", truth_eps, truth_sigma),
        ("8 captures", results["multicapture"]["eps_r"],
         results["multicapture"]["sigma"]),
        ("Noiseless", results["ideal"]["eps_r"], results["ideal"]["sigma"]),
    ]
    for col, (name, eps_img, sig_img) in enumerate(cases):
        for row, (img, label, vmin, vmax, cmap) in enumerate([
            (eps_img, "epsilon_r", 1.0, 60.0, "viridis"),
            (sig_img, "sigma (S/m)", 0.0, 2.6, "magma"),
        ]):
            ax = axes[row, col]
            im = ax.imshow(blocks(img).T, origin="lower", extent=extent,
                           cmap=cmap, vmin=vmin, vmax=vmax,
                           interpolation="nearest")
            ax.set_aspect("equal")
            ax.set_xlabel("x (mm)")
            ax.set_ylabel("y (mm)")
            if row == 0:
                ax.set_title(name)
            plt.colorbar(im, ax=ax, shrink=0.8, label=label)
    fig.suptitle(
        "Resolution-matched view: both maps averaged into 30 mm blocks "
        "(single-layer PSF FWHM 32.2 mm)",
        fontsize=14,
    )
    fig.savefig(out / "resolution_matched.png", dpi=160)
    plt.close(fig)


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path,
                        default=Path("results/tomography/a1b_body_2d"))
    parser.add_argument("--captures", type=int, default=8)
    parser.add_argument("--snr-db", type=float, default=20.0)
    parser.add_argument("--amp-error", type=float, default=0.005)
    parser.add_argument("--phase-error-deg", type=float, default=0.5)
    parser.add_argument("--drift-amp", type=float, default=0.02)
    parser.add_argument("--drift-phase-deg", type=float, default=2.0)
    parser.add_argument("--lambda", dest="lam", type=float, default=1e-5)
    parser.add_argument("--tv-delta", type=float, default=0.02)
    parser.add_argument("--maxiter", type=int, default=200)
    parser.add_argument("--calibration-seed", type=int, default=20261229)
    parser.add_argument("--drift-seed", type=int, default=20261230)
    parser.add_argument("--noise-seed", type=int, default=20261228)
    return parser.parse_args()


def main():
    args = parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    timings = {}
    total_start = time.perf_counter()

    t0 = time.perf_counter()
    phantom = make_body_phantom(TRUTH_STEP_MM, TARGET_RADIUS_MM)
    coarse_grid = make_grid(RECON_STEP_MM, TARGET_RADIUS_MM)
    fine_chi = phantom.chi_real + 1j * phantom.chi_imag
    coarse_chi = fine_chi.reshape(80, 2, 80, 2).mean(axis=(1, 3))
    coarse_eps = 1.0 + coarse_chi.real
    coarse_sigma = coarse_chi.imag * OMEGA_2440 * EPS0_F_PER_M
    coarse_support = (coarse_chi.real > 0.5) & coarse_grid.mask
    timings["phantom_s"] = time.perf_counter() - t0

    t0 = time.perf_counter()
    fine_model = BornLayer(
        phantom.grid, contrast_per_density=1.0
    )
    contrast = (phantom.chi_real + 1j * phantom.chi_imag)[phantom.grid.mask]
    measurements = make_multicapture_measurements(
        fine_model, contrast, n_captures=args.captures, snr_db=args.snr_db,
        amplitude_error_std=args.amp_error,
        phase_error_std_deg=args.phase_error_deg,
        drift_amplitude_std=args.drift_amp,
        drift_phase_std_deg=args.drift_phase_deg,
        calibration_seed=args.calibration_seed,
        drift_seed=args.drift_seed,
        noise_seed=args.noise_seed,
    )
    timings["capture_generation_s"] = time.perf_counter() - t0

    nodes_mm = save_tables(args.out)

    # Empty-reference nulling. The single-capture case uses its own paired
    # empty. The multi-capture case uses the mean empty and coherent averaging.
    t0 = time.perf_counter()
    process = null_correct_and_drift_correct(
        measurements["empty_captures"], measurements["loaded_captures"]
    )
    single_nulled = (
        measurements["loaded_captures"][0] - measurements["empty_captures"][0]
    )
    multicapture_nulled = (
        measurements["loaded_captures"].mean(axis=0)
        - measurements["empty_captures"].mean(axis=0)
    )
    drift_corrected_nulled = process["nulled"]
    timings["null_and_drift_processing_s"] = time.perf_counter() - t0

    # Data-quality summary versus the noiseless reference.
    ref = measurements["scatter_ideal"]
    data_quality = {
        "raw_loaded_single_vs_scatter": data_error(ref, measurements["loaded_captures"][0]),
        "single_empty_nulled_vs_scatter": data_error(ref, single_nulled),
        "multicapture_mean_vs_scatter": data_error(ref, multicapture_nulled),
        "multicapture_drift_corrected_vs_scatter": data_error(ref, drift_corrected_nulled),
        "noiseless_reference_vs_scatter": data_error(ref, ref),
    }
    data_count = {}
    for n_cap in (1, 2, 4, 8, args.captures):
        if n_cap > args.captures:
            continue
        avg = (measurements["loaded_captures"][:n_cap].mean(axis=0)
               - measurements["empty_captures"][:n_cap].mean(axis=0))
        data_count[str(n_cap)] = {
            "relative_rms_to_true_scatter": data_error(ref, avg),
            "relative_rms_percent": 100.0 * data_error(ref, avg),
        }
    # Very small captures are already covered; keep the sorted unique keys.
    data_count = {str(k): data_count[str(k)] for k in sorted({int(k) for k in data_count})}

    np.savez_compressed(
        args.out / "body_phantom.npz",
        fine_centers_mm=phantom.grid.centers_mm,
        fine_tissue=phantom.tissue,
        fine_epsilon_r=phantom.epsilon_r.astype(np.float32),
        fine_sigma=phantom.sigma.astype(np.float32),
        fine_chi_real=phantom.chi_real.astype(np.float32),
        fine_chi_imag=phantom.chi_imag.astype(np.float32),
        fine_support=phantom.support,
        fine_mask=phantom.grid.mask,
        coarse_centers_mm=coarse_grid.centers_mm,
        coarse_epsilon_r=coarse_eps.astype(np.float32),
        coarse_sigma=coarse_sigma.astype(np.float32),
        coarse_chi_real=coarse_chi.real.astype(np.float32),
        coarse_chi_imag=coarse_chi.imag.astype(np.float32),
        coarse_support=coarse_support,
        coarse_mask=coarse_grid.mask,
    )
    np.savez_compressed(
        args.out / "measurements.npz",
        frequencies_ghz=fine_model.freqs_ghz,
        nodes_mm=nodes_mm,
        empty_captures=measurements["empty_captures"].astype(np.complex64),
        loaded_captures=measurements["loaded_captures"].astype(np.complex64),
        scatter_ideal=measurements["scatter_ideal"].astype(np.complex64),
        calibration=measurements["calibration"],
        drift=measurements["drift"],
        single_nulled=single_nulled.astype(np.complex64),
        multicapture_nulled=multicapture_nulled.astype(np.complex64),
        drift_corrected_nulled=drift_corrected_nulled.astype(np.complex64),
        empty_noise_estimate=np.array(process["empty_noise_estimate"]),
        noise_sigma=np.array(measurements["noise_sigma"]),
    )

    t0 = time.perf_counter()
    inverse_model = BornLayer(coarse_grid, contrast_per_density=1.0)
    cases = {
        "single": single_nulled,
        "multicapture": multicapture_nulled,
        "ideal": measurements["scatter_ideal"],
    }
    reconstructions = {}
    for name, data in cases.items():
        rr, ri, result = reconstruct_complex(
            inverse_model, data, args.lam, tv_delta=args.tv_delta,
            maxiter=args.maxiter,
        )
        eps_r = 1.0 + rr
        sigma = ri * OMEGA_2440 * EPS0_F_PER_M
        rec_metrics = dielectric_metrics(
            coarse_eps, coarse_sigma, eps_r, sigma, coarse_support, coarse_grid.mask
        )
        rec_metrics["resolution_matched_30mm"] = block_metrics(
            coarse_eps, coarse_sigma, eps_r, sigma, coarse_grid.mask, factor=6
        )
        reconstructions[name] = {
            "eps_r": eps_r,
            "sigma": sigma,
            "chi_real": rr,
            "chi_imag": ri,
            "optimizer": result,
            "metrics": rec_metrics,
            "data_residual": data_error(data, inverse_model.forward(
                (rr + 1j * ri)[coarse_grid.mask]
            )),
        }
    timings["reconstructions_s"] = time.perf_counter() - t0

    np.savez_compressed(
        args.out / "reconstruction.npz",
        coarse_centers_mm=coarse_grid.centers_mm,
        coarse_mask=coarse_grid.mask,
        truth_epsilon_r=coarse_eps.astype(np.float32),
        truth_sigma=coarse_sigma.astype(np.float32),
        truth_support=coarse_support,
        single_epsilon_r=reconstructions["single"]["eps_r"].astype(np.float32),
        single_sigma=reconstructions["single"]["sigma"].astype(np.float32),
        multicapture_epsilon_r=reconstructions["multicapture"]["eps_r"].astype(np.float32),
        multicapture_sigma=reconstructions["multicapture"]["sigma"].astype(np.float32),
        ideal_epsilon_r=reconstructions["ideal"]["eps_r"].astype(np.float32),
        ideal_sigma=reconstructions["ideal"]["sigma"].astype(np.float32),
    )

    # Sampling/anti-alias assessment. The scalar PSF is the same analysis used
    # in the earlier A0/A1/A1b study, now for one 48-node layer.
    psf = scalar_psf(
        N_NODES, A1B_RING_RADIUS_MM, np.array([0.0]), np.array([0.0]),
        FREQUENCIES_GHZ * 1e9, axis=0, umax=150, step=1.0
    )
    ring_pitch = 2.0 * A1B_RING_RADIUS_MM * np.sin(np.pi / N_NODES)
    c_m_per_s = C_MM_GHZ * 1e6
    anti_alias = {
        "repeated_captures_add_spatial_samples": False,
        "repeated_captures_add_new_frequencies": False,
        "ring_spacing_mm": float(ring_pitch),
        "half_wavelength_air_mm_at_2p400GHz": float(C_MM_GHZ / (2.0 * 2.4)),
        "half_wavelength_air_mm_at_2p480GHz": float(C_MM_GHZ / (2.0 * 2.48)),
        "frequency_step_mhz": 1.0,
        "range_unambiguous_m_at_1MHz_step": float(c_m_per_s / (2.0 * 1e6)),
        "single_layer_psf_fwhm_mm_x": float(psf["fwhm_mm"]),
        "interpretation": (
            "Repeating the same 81-tone scan does not add spatial or frequency "
            "samples. Repeats reduce receiver noise by coherent averaging; they "
            "do not remove spatial aliasing or improve diffraction resolution. "
            "The 48-node ring and 1 MHz tone grid already sample the outside "
            "field above Nyquist; the single-layer in-plane PSF is the limiting "
            "resolution."
        ),
    }
    timings["total_s"] = time.perf_counter() - total_start

    summary = {
        "geometry": {
            "model": "HEX-A1b one layer, module-centre ring",
            "ring_radius_mm": A1B_RING_RADIUS_MM,
            "nodes": N_NODES,
            "node_angle_step_deg": 360.0 / N_NODES,
            "frequencies_ghz": FREQUENCIES_GHZ.tolist(),
            "n_frequencies": len(FREQUENCIES_GHZ),
            "truth_step_mm": TRUTH_STEP_MM,
            "reconstruction_step_mm": RECON_STEP_MM,
            "target_radius_mm": TARGET_RADIUS_MM,
            "reconstruction_unknowns": int(coarse_grid.n_inside),
            "truth_unknowns": int(phantom.grid.n_inside),
            "ordered_pairs_per_frequency": N_NODES * (N_NODES - 1),
            "n_captures": args.captures,
            "complex_measurements_per_capture_field": N_NODES * (N_NODES - 1) * len(FREQUENCIES_GHZ),
        },
        "phantom": {
            **phantom.metadata,
            "density_or_contrast": "complex tissue contrast at 2.44 GHz; not a patient scan",
            "coarse_support_pixels": int(coarse_support.sum()),
            "truth_epsilon_r_range": [float(coarse_eps.min()), float(coarse_eps.max())],
            "truth_sigma_range": [float(coarse_sigma.min()), float(coarse_sigma.max())],
        },
        "acquisition": {
            "snr_db_scattered_field": args.snr_db,
            "noise_sigma": measurements["noise_sigma"],
            "scattered_rms": measurements["scatter_rms"],
            "static_amplitude_error_std": args.amp_error,
            "static_phase_error_std_deg": args.phase_error_deg,
            "per_capture_drift_amplitude_std": args.drift_amp,
            "per_capture_drift_phase_std_deg": args.drift_phase_deg,
            "seeds": {
                "calibration": args.calibration_seed,
                "drift": args.drift_seed,
                "noise": args.noise_seed,
            },
            "empty_capture_noise_estimate": process["empty_noise_estimate"],
        },
        "processing": {
            "null_correction": "empty reference subtracted from the paired loaded field; for averaging, mean empty is subtracted from mean loaded",
            "denoising": "coherent averaging of repeated empty and loaded captures",
            "drift_correction_tested": True,
            "drift_correction_method": "per-capture scalar complex drift estimated from the empty field against the mean empty, then divided out",
            "drift_correction_used_for_reported_reconstruction": False,
            "drift_correction_note": "At 8 captures the relative drift correction did not improve over plain coherent averaging; it is retained in code/data for comparison.",
            "data_error_vs_noiseless_scatter": data_quality,
            "data_error_by_capture_count": data_count,
        },
        "anti_aliasing": anti_alias,
        "reconstruction": {
            "method": "linearised Born + joint isotropic TV on complex contrast; L-BFGS-B; normalised variables",
            "lambda": args.lam,
            "tv_delta": args.tv_delta,
            "maxiter": args.maxiter,
            "single": {
                "metrics": reconstructions["single"]["metrics"],
                "data_residual_relative": reconstructions["single"]["data_residual"],
                "optimizer": {
                    "success": bool(reconstructions["single"]["optimizer"].success),
                    "status": int(reconstructions["single"]["optimizer"].status),
                    "message": str(reconstructions["single"]["optimizer"].message),
                    "nit": int(reconstructions["single"]["optimizer"].nit),
                    "nfev": int(reconstructions["single"]["optimizer"].nfev),
                    "fun": float(reconstructions["single"]["optimizer"].fun),
                    "jac_norm": float(np.linalg.norm(reconstructions["single"]["optimizer"].jac)),
                },
            },
            "multicapture": {
                "metrics": reconstructions["multicapture"]["metrics"],
                "data_residual_relative": reconstructions["multicapture"]["data_residual"],
                "optimizer": {
                    "success": bool(reconstructions["multicapture"]["optimizer"].success),
                    "status": int(reconstructions["multicapture"]["optimizer"].status),
                    "message": str(reconstructions["multicapture"]["optimizer"].message),
                    "nit": int(reconstructions["multicapture"]["optimizer"].nit),
                    "nfev": int(reconstructions["multicapture"]["optimizer"].nfev),
                    "fun": float(reconstructions["multicapture"]["optimizer"].fun),
                    "jac_norm": float(np.linalg.norm(reconstructions["multicapture"]["optimizer"].jac)),
                },
            },
            "ideal": {
                "metrics": reconstructions["ideal"]["metrics"],
                "data_residual_relative": reconstructions["ideal"]["data_residual"],
            },
            "validation_note": "The Noisy/Multi cases are still linearised Born; high tissue contrast makes multiple scattering significant in reality.",
        },
        "timings_s": timings,
        "files": {
            "phantom": "body_phantom.npz",
            "measurements": "measurements.npz",
            "reconstruction": "reconstruction.npz",
            "tissues": "tissue_properties_2440MHz.csv",
            "channels": "channels.csv",
            "frequencies": "frequencies.csv",
            "phantom_figure": "body_phantom.png",
            "reconstruction_figure": "reconstruction_comparison.png",
            "profiles_figure": "profiles.png",
            "denoising_figure": "multicapture_denoising.png",
            "resolution_matched_figure": "resolution_matched.png",
        },
    }
    (args.out / "summary.json").write_text(
        json.dumps(json_ready(summary), indent=2) + "\n"
    )

    plot_body(args.out, phantom, nodes_mm)
    plot_reconstructions(
        args.out, coarse_eps, coarse_sigma, reconstructions, coarse_grid
    )
    plot_profiles(
        args.out, coarse_grid, coarse_eps, coarse_sigma, reconstructions
    )
    plot_multicapture(args.out, summary)
    plot_resolution_matched(
        args.out, coarse_eps, coarse_sigma, reconstructions, coarse_grid.mask
    )

    print(f"wrote {args.out}")
    print("data quality:", json.dumps(data_quality, indent=2))
    print("metrics eps/sigma:", {
        name: {
            "epsilon_r_nrmse_percent": reconstructions[name]["metrics"]["epsilon_r"]["nrmse_percent"],
            "sigma_nrmse_percent": reconstructions[name]["metrics"]["sigma"]["nrmse_percent"],
            "epsilon_r_30mm_nrmse_percent": reconstructions[name]["metrics"]["resolution_matched_30mm"]["epsilon_r_nrmse_percent"],
            "sigma_30mm_nrmse_percent": reconstructions[name]["metrics"]["resolution_matched_30mm"]["sigma_nrmse_percent"],
        }
        for name in cases
    })
    print("empty noise estimate:", process["empty_noise_estimate"],
          "true per-capture noise sigma:", measurements["noise_sigma"])
    print("timings:", json.dumps(timings, indent=2))


if __name__ == "__main__":
    main()
