"""Born-only test of coherent simultaneous multi-transmitter illumination.

All nodes are treated as phase-coherent transmit channels on one bonded 40 MHz
HT40 centre frequency. A separate receive aperture is assumed; the current
one-ring A1b node is half-duplex and cannot transmit and receive on the same
radio at once. The transmitted field is a phase-weighted sum of the 48
single-TX Born fields. Each configuration is a set of R complex transmit
patterns; the sequential 48-TX full matrix is the reference.
"""
from __future__ import annotations

import argparse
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

from scipy.spatial import cKDTree

from .born2d import BornLayer
from .geometry import CONTRAST_PER_DENSITY, N_NODES, RECON_STEP_MM, TARGET_RADIUS_MM, make_grid
from .inverse import reconstruction_metrics, reconstruct, reconstruct_general
from .multitx import (
    WeightedTransmitLayer,
    focused_patterns,
    harmonics,
    random_patterns,
)
from .phantom import coarse_truth, make_phantom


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


def field_image(grid, vector):
    image = np.zeros(grid.shape, dtype=complex)
    image[grid.mask] = vector
    return image


def focus_positions(grid):
    positions = np.asarray(
        [(x, y) for y in (-105.0, -35.0, 35.0, 105.0)
         for x in (-105.0, -35.0, 35.0, 105.0)]
    )
    tree = cKDTree(grid.points_mm)
    return tree.query(positions)[1], positions


def plot_illumination(out: Path, grid, base, freq_index, focus_weights):
    G = base.G[freq_index]
    theta = 2 * np.pi * np.arange(N_NODES) / N_NODES

    def w_harmonic(m):
        return np.exp(1j * m * theta) / np.sqrt(N_NODES)

    w_single = np.zeros(N_NODES, complex)
    w_single[0] = 1.0
    patterns = [
        ("Single TX (node 0)", w_single),
        ("All TX in phase (m=0)", w_harmonic(0)),
        ("Angular harmonic m=3", w_harmonic(3)),
        ("Random TX phases", random_patterns(N_NODES, 1, seed=20261231)[0]),
        ("Phase-conjugate focus", focus_weights[freq_index, 0]),
    ]
    extent = (-TARGET_RADIUS_MM, TARGET_RADIUS_MM,
              -TARGET_RADIUS_MM, TARGET_RADIUS_MM)
    fig, axes = plt.subplots(2, len(patterns), figsize=(4.0 * len(patterns), 7.8),
                             constrained_layout=True)
    for col, (title, weights) in enumerate(patterns):
        field = field_image(grid, weights @ G)
        amp = np.abs(field)
        amp_db = 20 * np.log10(amp / max(amp.max(), 1e-15) + 1e-15)
        im = axes[0, col].imshow(amp_db.T, origin="lower", extent=extent,
                                 cmap="viridis", vmin=-40, vmax=0,
                                 interpolation="nearest")
        axes[0, col].set_title(title, fontsize=10)
        axes[0, col].set_aspect("equal")
        axes[0, col].set_xlabel("x (mm)")
        if col == 0:
            axes[0, col].set_ylabel("Amplitude (dB)\ny (mm)")
        plt.colorbar(im, ax=axes[0, col], shrink=0.8, label="dB")

        im = axes[1, col].imshow(np.angle(field).T, origin="lower", extent=extent,
                                 cmap="twilight", vmin=-np.pi, vmax=np.pi,
                                 interpolation="nearest")
        axes[1, col].set_aspect("equal")
        axes[1, col].set_xlabel("x (mm)")
        if col == 0:
            axes[1, col].set_ylabel("Phase (rad)\ny (mm)")
        plt.colorbar(im, ax=axes[1, col], shrink=0.8, label="rad")
    fig.suptitle(
        "Incident fields for coherent multi-TX illumination on the A5 phantom "
        "(HT40 centre band)",
        fontsize=14,
    )
    fig.savefig(out / "illumination_patterns.png", dpi=150)
    plt.close(fig)


def plot_reconstructions(out: Path, truth, recon_dict):
    names = list(recon_dict)
    fig, axes = plt.subplots(1, len(names), figsize=(3.7 * len(names), 4.5),
                             constrained_layout=True)
    extent = (-TARGET_RADIUS_MM, TARGET_RADIUS_MM,
              -TARGET_RADIUS_MM, TARGET_RADIUS_MM)
    for ax, name in zip(axes, names):
        im = ax.imshow(recon_dict[name].T, origin="lower", extent=extent,
                       cmap="viridis", vmin=0, vmax=1, interpolation="nearest")
        ax.set_title(name, fontsize=10)
        ax.set_aspect("equal")
        ax.set_xlabel("x (mm)")
        ax.set_ylabel("y (mm)")
        plt.colorbar(im, ax=ax, shrink=0.8, label="density")
    fig.suptitle(
        "A5 phantom from sequential 48-TX and simultaneous multi-TX patterns",
        fontsize=14,
    )
    fig.savefig(out / "reconstruction_comparison.png", dpi=155)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path,
                        default=Path("results/tomography/a1b_multitx"))
    parser.add_argument("--frequency-data", type=Path,
                        default=Path("results/tomography/a1b_frequency_plans/measurements_ht40_1ch.npz"))
    parser.add_argument("--lambda", dest="lam", type=float, default=1e-6)
    parser.add_argument("--maxiter", type=int, default=200)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    timings = {}
    total_start = time.perf_counter()

    data = np.load(args.frequency_data)
    H = data["scatter_ideal"].astype(complex)
    freqs = data["frequencies_ghz"]
    nodes = data["nodes_mm"]
    phantom = make_phantom(2.5, seed=42)
    grid = make_grid(RECON_STEP_MM, TARGET_RADIUS_MM)
    truth = coarse_truth(phantom.density, phantom.grid, grid)
    support = truth > 0.0

    t0 = time.perf_counter()
    base = BornLayer(
        grid, nodes_mm=nodes, freqs_ghz=freqs,
        contrast_per_density=CONTRAST_PER_DENSITY,
    )
    focus_idx, focus_xyz = focus_positions(grid)
    focus_weights = focused_patterns(base, focus_idx)
    timings["model_and_patterns_s"] = time.perf_counter() - t0

    scenarios = {
        "sequential48": None,
        "harmonic8": harmonics(N_NODES, 8),
        "harmonic16": harmonics(N_NODES, 16),
        "harmonic48": harmonics(N_NODES, 48),
        "random8": random_patterns(N_NODES, 8, seed=20261231),
        "random16": random_patterns(N_NODES, 16, seed=20261231),
        "random24": random_patterns(N_NODES, 24, seed=20261231),
        "focus16": focus_weights,
    }
    recon = {}
    metrics = {}
    pattern_data = {}
    recon_run = {}
    for name, weights in scenarios.items():
        t0 = time.perf_counter()
        if weights is None:
            Y = H
            method = reconstruct
        else:
            if weights.ndim == 2:
                Y = np.einsum("rt,fty->fry", weights, H)
            else:
                Y = np.einsum("frt,fty->fry", weights, H)
            layer = WeightedTransmitLayer(base, weights)
            method = reconstruct_general
        rec, res = method(
            base if weights is None else layer, Y, args.lam, maxiter=args.maxiter
        )
        run_time = time.perf_counter() - t0
        met = reconstruction_metrics(truth, rec, support, grid.mask)
        recon[name] = rec
        metrics[name] = met
        recon_run[name] = {
            "n_patterns": None if weights is None else (
                weights.shape[0] if weights.ndim == 3 else weights.shape[0]
            ),
            "data_shape": list(Y.shape),
            "data_count": int(Y.size),
            "n_data_relative_to_sequential": float(Y.size / H.size),
            "method": "born+tv",
            "optimizer": {
                "success": bool(res.success),
                "status": int(res.status),
                "message": str(res.message),
                "nit": int(res.nit),
                "nfev": int(res.nfev),
                "fun": float(res.fun),
                "jac_norm": float(np.linalg.norm(res.jac)),
            },
            "runtime_s": run_time,
        }
        if weights is not None:
            pattern_data[name] = Y.astype(np.complex64)

    np.savez_compressed(
        args.out / "pattern_data.npz",
        frequencies_ghz=freqs,
        nodes_mm=nodes,
        sequential_data=H.astype(np.complex64),
        **pattern_data,
    )
    np.savez_compressed(
        args.out / "reconstruction.npz",
        truth=truth.astype(np.float32),
        support=support,
        **{f"{k}_density": v.astype(np.float32) for k, v in recon.items()},
    )
    np.savez_compressed(
        args.out / "pattern_weights.npz",
        focus_weights=focus_weights.astype(np.complex64),
        **{f"{k}_weights": (v if v is not None else np.zeros((1, N_NODES), complex)).astype(np.complex64)
           for k, v in scenarios.items() if v is not None},
    )

    # Fields at the tone nearest the HT40 bond centre.
    fi = int(np.argmin(np.abs(freqs - 2.442)))
    plot_illumination(args.out, grid, base, fi, focus_weights)
    plot_reconstructions(
        args.out, truth,
        {name: recon[name] for name in
         ("sequential48", "harmonic8", "harmonic16", "random16", "focus16")},
    )

    summary = {
        "target": "A5 density phantom, 48-node A1b single layer",
        "frequency_plan": "HT40 one channel at 2.442 GHz bond centre, 114 tones",
        "frequencies_ghz": freqs.tolist(),
        "n_frequencies": int(len(freqs)),
        "n_tx": N_NODES,
        "n_rx": N_NODES,
        "lambda": args.lam,
        "maxiter": args.maxiter,
        "hardware_assumption": (
            "All 48 TX nodes are phase-coherent on the same HT40 channel and a "
            "separate receive aperture is available. The current one-ring "
            "half-duplex A1b nodes cannot transmit and receive simultaneously; "
            "a TDD split would capture only cross-link pairs per snapshot."
        ),
        "frequency_channel_note": (
            "This test is simultaneous multi-TX on one 40 MHz WiFi channel, "
            "which itself contains two bonded 20 MHz channels. Simultaneous "
            "different channel centres (e.g. 1,5,9,13) is not possible with one "
            "C3 RF chain per node."
        ),
        "scenario_order": list(scenarios),
        "baseline_metrics": metrics["sequential48"],
        "scenarios": {
            name: {
                "metrics": metrics[name],
                **recon_run[name],
            }
            for name in scenarios
        },
        "focus_positions_mm": focus_xyz.tolist(),
        "timings_s": timings,
        "files": {
            "pattern_data": "pattern_data.npz",
            "reconstruction": "reconstruction.npz",
            "pattern_weights": "pattern_weights.npz",
            "illumination_figure": "illumination_patterns.png",
            "reconstruction_figure": "reconstruction_comparison.png",
        },
        "timings_total_s": None,
    }
    timings["total_s"] = time.perf_counter() - total_start
    summary["timings_total_s"] = timings["total_s"]
    (args.out / "summary.json").write_text(json.dumps(json_ready(summary), indent=2) + "\n")
    print(f"wrote {args.out}", flush=True)
    print(json.dumps({
        n: {
            "data_count": recon_run[n]["data_count"],
            "nrmse": round(100 * metrics[n]["nrmse"], 2),
            "iou": round(metrics[n]["support_iou_at_0.05"], 3),
            "time": round(recon_run[n]["runtime_s"], 1),
        } for n in scenarios
    }, indent=2), flush=True)
    print("timings", json.dumps(timings, indent=2), flush=True)


if __name__ == "__main__":
    main()

