"""Generate an A1b one-layer test phantom, synthetic data and TV reconstruction.

Example:
    .venv/bin/python -m tomography.run_a1b_2d \
        --out results/tomography/a1b_2d

The forward data are generated on a 2.5 mm truth grid and reconstructed on a
5 mm grid, so the reconstruction is not solving the identical discretised
inverse problem. The model is linearised scalar 2-D Born scattering.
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
from matplotlib.patches import Circle

from .born2d import BornLayer, make_measurements
from .geometry import (
    A1B_RING_RADIUS_MM,
    CONTRAST_PER_DENSITY,
    FREQUENCIES_GHZ,
    N_NODES,
    RECON_STEP_MM,
    TARGET_RADIUS_MM,
    TRUTH_STEP_MM,
    make_grid,
    ring_nodes,
)
from .inverse import reconstruction_metrics, reconstruct
from .phantom import PHANTOM_SEED, coarse_truth, make_phantom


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


def data_summary(model: BornLayer, image: np.ndarray, measured: np.ndarray):
    residual = model.forward(image) - measured
    off = ~np.eye(model.n_nodes, dtype=bool)
    rms = float(np.sqrt(np.mean(np.abs(residual[:, off]) ** 2)))
    data_rms = float(np.sqrt(np.mean(np.abs(measured[:, off]) ** 2)))
    return {
        "residual_rms": rms,
        "data_rms": data_rms,
        "relative_residual": rms / data_rms,
        "objective_data_term": float(
            0.5 * np.sum(np.abs(residual) ** 2) / model.n_data
        ),
    }


def save_channel_tables(out: Path):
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
        [
            "pair_index", "tx_index", "rx_index",
            "tx_angle_deg", "rx_angle_deg",
            "tx_x_mm", "tx_y_mm", "rx_x_mm", "rx_y_mm",
        ],
        rows,
    )
    return nodes_mm, angles


def plot_phantom(out: Path, phantom, coarse_grid, truth_coarse, nodes_mm):
    fine = phantom.grid
    fig, axes = plt.subplots(1, 2, figsize=(14, 6.4), constrained_layout=True)

    ax = axes[0]
    extent = (-490, 490, -490, 490)
    im = ax.imshow(
        phantom.density.T, origin="lower", extent=extent, cmap="viridis",
        vmin=0.0, vmax=1.0, interpolation="nearest",
    )
    ax.plot(
        np.r_[nodes_mm[:, 0], nodes_mm[0, 0]],
        np.r_[nodes_mm[:, 1], nodes_mm[0, 1]],
        color="white", lw=0.8, alpha=0.55,
    )
    ax.scatter(
        nodes_mm[:, 0], nodes_mm[:, 1], s=28, facecolor="white",
        edgecolor="black", linewidth=0.7, zorder=5,
    )
    ax.add_patch(Circle((0, 0), TARGET_RADIUS_MM, fill=False, ls="--",
                        lw=1.0, ec="white", alpha=0.7))
    ax.set_xlim(-490, 490)
    ax.set_ylim(-490, 490)
    ax.set_aspect("equal")
    ax.set_xlabel("x (mm)")
    ax.set_ylabel("y (mm)")
    ax.set_title(
        f"A1b one-layer scan: {N_NODES} nodes, R = {A1B_RING_RADIUS_MM:.1f} mm\n"
        "fine truth grid 2.5 mm; dashed circle = 200 mm reconstruction region"
    )
    plt.colorbar(im, ax=ax, shrink=0.82, label="relative scattering density x")

    ax = axes[1]
    extent = (-TARGET_RADIUS_MM, TARGET_RADIUS_MM,
              -TARGET_RADIUS_MM, TARGET_RADIUS_MM)
    im = ax.imshow(
        truth_coarse.T, origin="lower", extent=extent, cmap="viridis",
        vmin=0.0, vmax=1.0, interpolation="nearest",
    )
    ax.add_patch(Circle((0, 0), TARGET_RADIUS_MM, fill=False, ls="--",
                        lw=1.0, ec="white", alpha=0.7))
    ax.set_aspect("equal")
    ax.set_xlabel("x (mm)")
    ax.set_ylabel("y (mm)")
    ax.set_title(
        "Coarse truth used for scoring (5 mm cells)\n"
        f"seed={phantom.metadata['seed']}, density range "
        f"{phantom.density[phantom.support].min():.2f}–"
        f"{phantom.density.max():.2f}"
    )
    plt.colorbar(im, ax=ax, shrink=0.82, label="relative scattering density x")
    fig.savefig(out / "phantom_geometry.png", dpi=170)
    plt.close(fig)


def plot_data(out: Path, measurements, nodes_mm):
    f0 = int(np.argmin(np.abs(FREQUENCIES_GHZ - 2.44)))
    empty = measurements["empty_ideal"][f0]
    scatter = measurements["scatter_ideal"][f0]
    phase = np.angle(scatter)
    cmap = "viridis"

    fig, axes = plt.subplots(2, 2, figsize=(12.5, 10.5), constrained_layout=True)
    ax = axes[0, 0]
    im = ax.imshow(np.abs(empty).T, origin="lower", cmap=cmap,
                   extent=(0, N_NODES, 0, N_NODES), interpolation="nearest")
    ax.set_title("Empty-ring |S| at 2.440 GHz")
    ax.set_xlabel("TX node index")
    ax.set_ylabel("RX node index")
    plt.colorbar(im, ax=ax, shrink=0.86, label="|unit-source field|")

    ax = axes[0, 1]
    im = ax.imshow(np.abs(scatter).T, origin="lower", cmap=cmap,
                   extent=(0, N_NODES, 0, N_NODES), interpolation="nearest")
    ax.set_title("Object scattered |S| at 2.440 GHz")
    ax.set_xlabel("TX node index")
    ax.set_ylabel("RX node index")
    plt.colorbar(im, ax=ax, shrink=0.86, label="|Born scattered field|")

    ax = axes[1, 0]
    im = ax.imshow(phase.T, origin="lower", cmap="twilight",
                   extent=(0, N_NODES, 0, N_NODES),
                   vmin=-np.pi, vmax=np.pi, interpolation="nearest")
    ax.set_title("Scattered-field phase at 2.440 GHz (diagonal excluded)")
    ax.set_xlabel("TX node index")
    ax.set_ylabel("RX node index")
    plt.colorbar(im, ax=ax, shrink=0.86, label="phase (rad)")

    ax = axes[1, 1]
    pair_indices = [(0, 1), (0, 12), (0, 24), (12, 24), (24, 36)]
    for tx, rx in pair_indices:
        ax.plot(FREQUENCIES_GHZ, np.abs(measurements["scatter_ideal"][:, tx, rx]),
                lw=1.4, label=f"TX{tx}→RX{rx} ideal")
        ax.plot(FREQUENCIES_GHZ, np.abs(measurements["scatter_noisy"][:, tx, rx]),
                lw=0.9, ls="--", alpha=0.75)
    ax.set_title("Example scattered-field frequency responses (solid=ideal, dashed=noisy)")
    ax.set_xlabel("Frequency (GHz)")
    ax.set_ylabel("|scattered field|")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=6.5, ncol=1, loc="best")

    fig.suptitle(
        "All 48×47 ordered TX/RX channels were saved; four representative views "
        "at 2.400–2.480 GHz, 81 tones",
        fontsize=12,
    )
    fig.savefig(out / "channel_data.png", dpi=170)
    plt.close(fig)


def plot_reconstructions(out: Path, coarse_grid, truth_coarse, ideal, noisy,
                         met_ideal, met_noisy):
    extent = (-TARGET_RADIUS_MM, TARGET_RADIUS_MM,
              -TARGET_RADIUS_MM, TARGET_RADIUS_MM)
    fig, axes = plt.subplots(2, 3, figsize=(17, 10), constrained_layout=True)
    top = [
        (truth_coarse, "Truth (5 mm cells)", 0.0, 1.0, "viridis"),
        (ideal, f"Ideal reconstruction\nNRMSE {met_ideal['nrmse_percent']:.1f}%, "
                f"IoU {met_ideal['support_iou_at_0.05']:.2f}", 0.0, 1.0, "viridis"),
        (noisy, f"Noisy reconstruction\nNRMSE {met_noisy['nrmse_percent']:.1f}%, "
                f"IoU {met_noisy['support_iou_at_0.05']:.2f}", 0.0, 1.0, "viridis"),
    ]
    for ax, (image, title, vmin, vmax, cmap) in zip(axes[0], top):
        im = ax.imshow(image.T, origin="lower", extent=extent, cmap=cmap,
                       vmin=vmin, vmax=vmax, interpolation="nearest")
        ax.add_patch(Circle((0, 0), TARGET_RADIUS_MM, fill=False, ls="--",
                            lw=0.9, ec="white", alpha=0.75))
        ax.set_aspect("equal")
        ax.set_xlabel("x (mm)")
        ax.set_ylabel("y (mm)")
        ax.set_title(title)
        plt.colorbar(im, ax=ax, shrink=0.85, label="density x")

    error_imgs = [
        (ideal - truth_coarse, "Ideal − truth", "RdBu_r"),
        (noisy - truth_coarse, "Noisy − truth", "RdBu_r"),
        (ideal - noisy, "Ideal − noisy", "RdBu_r"),
    ]
    for ax, (image, title, cmap) in zip(axes[1], error_imgs):
        lim = max(0.05, float(np.percentile(np.abs(image), 99.5)))
        im = ax.imshow(image.T, origin="lower", extent=extent, cmap=cmap,
                       vmin=-lim, vmax=lim, interpolation="nearest")
        ax.add_patch(Circle((0, 0), TARGET_RADIUS_MM, fill=False, ls="--",
                            lw=0.9, ec="black", alpha=0.6))
        ax.set_aspect("equal")
        ax.set_xlabel("x (mm)")
        ax.set_ylabel("y (mm)")
        ax.set_title(title)
        plt.colorbar(im, ax=ax, shrink=0.85, label="density difference")
    fig.suptitle(
        "Born + TV reconstructions from all ordered channels, 81 tones "
        "(2.5 mm forward truth vs 5 mm inverse)",
        fontsize=14,
    )
    fig.savefig(out / "reconstruction_comparison.png", dpi=170)
    plt.close(fig)


def plot_profiles(out: Path, coarse_grid, truth, ideal, noisy):
    centers = coarse_grid.centers_mm
    ix = int(np.argmin(np.abs(centers)))
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), constrained_layout=True)
    axes[0].plot(centers, truth[:, ix], "k-", lw=2.0, label="truth")
    axes[0].plot(centers, ideal[:, ix], lw=1.2, label="ideal reconstruction")
    axes[0].plot(centers, noisy[:, ix], lw=1.2, label="noisy reconstruction")
    axes[0].set_title(f"Horizontal cut through y = {centers[ix]:.1f} mm")
    axes[0].set_xlabel("x (mm)")
    axes[0].set_ylabel("density x")
    axes[0].grid(alpha=0.25)
    axes[0].legend()

    axes[1].plot(centers, truth[ix, :], "k-", lw=2.0, label="truth")
    axes[1].plot(centers, ideal[ix, :], lw=1.2, label="ideal reconstruction")
    axes[1].plot(centers, noisy[ix, :], lw=1.2, label="noisy reconstruction")
    axes[1].set_title(f"Vertical cut through x = {centers[ix]:.1f} mm")
    axes[1].set_xlabel("y (mm)")
    axes[1].set_ylabel("density x")
    axes[1].grid(alpha=0.25)
    axes[1].legend()
    fig.savefig(out / "profiles.png", dpi=170)
    plt.close(fig)


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path,
                        default=Path("results/tomography/a1b_2d"))
    parser.add_argument("--seed", type=int, default=PHANTOM_SEED)
    parser.add_argument("--snr-db", type=float, default=20.0)
    parser.add_argument("--amp-error", type=float, default=0.005)
    parser.add_argument("--phase-error-deg", type=float, default=0.5)
    parser.add_argument("--lambda-ideal", type=float, default=1e-6)
    parser.add_argument("--lambda-noisy", type=float, default=1e-6)
    parser.add_argument("--tv-delta", type=float, default=0.02)
    parser.add_argument("--maxiter", type=int, default=200)
    parser.add_argument("--noise-seed", type=int, default=20261228)
    parser.add_argument("--calibration-seed", type=int, default=20261229)
    return parser.parse_args()


def main():
    args = parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    timings = {}
    total_start = time.perf_counter()

    # Truth phantom: fine forward-discretisation grid.
    t0 = time.perf_counter()
    phantom = make_phantom(TRUTH_STEP_MM, seed=args.seed)
    coarse_grid = make_grid(RECON_STEP_MM, TARGET_RADIUS_MM)
    truth_coarse = coarse_truth(phantom.density, phantom.grid, coarse_grid)
    truth_support = truth_coarse > 0.0
    timings["phantom_s"] = time.perf_counter() - t0

    # Fine forward data. The exact object is the 2.5 mm phantom.
    t0 = time.perf_counter()
    fine_model = BornLayer(
        phantom.grid, contrast_per_density=CONTRAST_PER_DENSITY
    )
    measurements = make_measurements(
        fine_model,
        phantom.density[phantom.grid.mask],
        snr_db=args.snr_db,
        amplitude_error_std=args.amp_error,
        phase_error_std_deg=args.phase_error_deg,
        noise_seed=args.noise_seed,
        calibration_seed=args.calibration_seed,
    )
    timings["forward_data_s"] = time.perf_counter() - t0

    nodes_mm, _ = save_channel_tables(args.out)
    np.savez_compressed(
        args.out / "phantom.npz",
        fine_centers_mm=phantom.grid.centers_mm,
        fine_density=phantom.density.astype(np.float32),
        fine_support=phantom.support,
        fine_mask=phantom.grid.mask,
        coarse_centers_mm=coarse_grid.centers_mm,
        coarse_truth=truth_coarse.astype(np.float32),
        coarse_support=truth_support,
        coarse_mask=coarse_grid.mask,
    )
    np.savez_compressed(
        args.out / "measurements.npz",
        frequencies_ghz=fine_model.freqs_ghz,
        nodes_mm=nodes_mm,
        empty_ideal=measurements["empty_ideal"],
        loaded_ideal=measurements["loaded_ideal"],
        empty_noisy=measurements["empty_noisy"],
        loaded_noisy=measurements["loaded_noisy"],
        scatter_ideal=measurements["scatter_ideal"],
        scatter_noisy=measurements["scatter_noisy"],
        noise=measurements["noise"],
        calibration=measurements["calibration"],
    )

    # Coarse inverse grid; the fine data are not regenerated with this model.
    t0 = time.perf_counter()
    inverse_model = BornLayer(
        coarse_grid, contrast_per_density=CONTRAST_PER_DENSITY
    )
    timings["inverse_model_s"] = time.perf_counter() - t0

    t0 = time.perf_counter()
    rec_ideal, res_ideal = reconstruct(
        inverse_model, measurements["scatter_ideal"], args.lambda_ideal,
        tv_delta=args.tv_delta, maxiter=args.maxiter,
    )
    timings["ideal_reconstruction_s"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    rec_noisy, res_noisy = reconstruct(
        inverse_model, measurements["scatter_noisy"], args.lambda_noisy,
        tv_delta=args.tv_delta, maxiter=args.maxiter,
    )
    timings["noisy_reconstruction_s"] = time.perf_counter() - t0

    metrics_ideal = reconstruction_metrics(
        truth_coarse, rec_ideal, truth_support, coarse_grid.mask
    )
    metrics_noisy = reconstruction_metrics(
        truth_coarse, rec_noisy, truth_support, coarse_grid.mask
    )

    np.savez_compressed(
        args.out / "reconstruction.npz",
        coarse_centers_mm=coarse_grid.centers_mm,
        coarse_mask=coarse_grid.mask,
        truth_coarse=truth_coarse,
        truth_support=truth_support,
        ideal=rec_ideal,
        noisy=rec_noisy,
    )

    # Rebuild the fields used for scoring.
    data_info = {
        "ideal": data_summary(inverse_model, truth_coarse[coarse_grid.mask],
                              measurements["scatter_ideal"]),
        "noisy": data_summary(inverse_model, truth_coarse[coarse_grid.mask],
                              measurements["scatter_noisy"]),
        "ideal_reconstruction_residual": data_summary(
            inverse_model, rec_ideal[coarse_grid.mask],
            measurements["scatter_ideal"]
        ),
        "noisy_reconstruction_residual": data_summary(
            inverse_model, rec_noisy[coarse_grid.mask],
            measurements["scatter_noisy"]
        ),
    }
    timings["total_s"] = time.perf_counter() - total_start

    summary = {
        "geometry": {
            "model": "HEX-A1b one layer, module-centre ring radius",
            "ring_radius_mm": A1B_RING_RADIUS_MM,
            "nodes": N_NODES,
            "node_angle_step_deg": 360.0 / N_NODES,
            "frequencies_ghz": FREQUENCIES_GHZ.tolist(),
            "n_frequencies": len(FREQUENCIES_GHZ),
            "truth_step_mm": TRUTH_STEP_MM,
            "reconstruction_step_mm": RECON_STEP_MM,
            "target_radius_mm": TARGET_RADIUS_MM,
            "reconstruction_grid_shape": list(coarse_grid.shape),
            "reconstruction_unknowns": int(coarse_grid.n_inside),
            "truth_grid_shape": list(phantom.grid.shape),
            "truth_unknowns": int(phantom.grid.n_inside),
            "ordered_pairs_per_frequency": N_NODES * (N_NODES - 1),
            "total_complex_measurements": N_NODES * (N_NODES - 1) * len(FREQUENCIES_GHZ),
        },
        "phantom": {
            **phantom.metadata,
            "density_min_inside": float(phantom.density[phantom.support].min()),
            "density_max": float(phantom.density.max()),
            "density_mean_inside": float(phantom.density[phantom.support].mean()),
            "support_pixels_fine": int(phantom.support.sum()),
            "support_pixels_coarse": int(truth_support.sum()),
            "contrast_per_density": CONTRAST_PER_DENSITY,
            "max_relative_permittivity_contrast": float(
                CONTRAST_PER_DENSITY * phantom.density.max()
            ),
        },
        "forward": {
            "type": "2-D scalar Born, line sources, homogeneous background",
            "fine_grid_only": True,
            "inverse_grid_independent": True,
            "empty_field": "direct Green function, self-channels excluded",
            "noise": {
                "snr_db": args.snr_db,
                "noise_sigma": measurements["noise_sigma"],
                "scattered_rms": measurements["scatter_rms"],
                "noise_seed": args.noise_seed,
                "applied_to": "scattered loaded field; empty reference shares calibration errors but has no receiver noise",
            },
            "calibration_error": {
                "amplitude_std": args.amp_error,
                "phase_std_deg": args.phase_error_deg,
                "calibration_seed": args.calibration_seed,
                "applied_to": "same static per-port gain/phase on empty and loaded fields",
            },
        },
        "data_axes": "[frequency, TX, RX]; diagonal self-channels are zero and excluded",
        "reconstruction": {
            "method": "Born data term + isotropic TV, L-BFGS-B, density in [0, 1]",
            "lambda_ideal": args.lambda_ideal,
            "lambda_noisy": args.lambda_noisy,
            "tv_delta": args.tv_delta,
            "optimizer_ideal": {
                "success": bool(res_ideal.success),
                "status": int(res_ideal.status),
                "message": str(res_ideal.message),
                "nit": int(res_ideal.nit),
                "nfev": int(res_ideal.nfev),
                "fun": float(res_ideal.fun),
                "jac_norm": float(np.linalg.norm(res_ideal.jac)),
            },
            "optimizer_noisy": {
                "success": bool(res_noisy.success),
                "status": int(res_noisy.status),
                "message": str(res_noisy.message),
                "nit": int(res_noisy.nit),
                "nfev": int(res_noisy.nfev),
                "fun": float(res_noisy.fun),
                "jac_norm": float(np.linalg.norm(res_noisy.jac)),
            },
        },
        "metrics_ideal": metrics_ideal,
        "metrics_noisy": metrics_noisy,
        "data": data_info,
        "timings_s": timings,
        "files": {
            "phantom": "phantom.npz",
            "measurements": "measurements.npz",
            "reconstruction": "reconstruction.npz",
            "channels": "channels.csv",
            "frequencies": "frequencies.csv",
            "phantom_figure": "phantom_geometry.png",
            "data_figure": "channel_data.png",
            "reconstruction_figure": "reconstruction_comparison.png",
            "profiles_figure": "profiles.png",
        },
    }
    (args.out / "summary.json").write_text(
        json.dumps(json_ready(summary), indent=2) + "\n"
    )

    plot_phantom(args.out, phantom, coarse_grid, truth_coarse, nodes_mm)
    plot_data(args.out, measurements, nodes_mm)
    plot_reconstructions(
        args.out, coarse_grid, truth_coarse, rec_ideal, rec_noisy,
        metrics_ideal, metrics_noisy,
    )
    plot_profiles(
        args.out, coarse_grid, truth_coarse, rec_ideal, rec_noisy
    )

    print(f"wrote {args.out}")
    print("ideal:", json.dumps(metrics_ideal, indent=2))
    print("noisy:", json.dumps(metrics_noisy, indent=2))
    print("timings:", json.dumps(timings, indent=2))


if __name__ == "__main__":
    main()
