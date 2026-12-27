"""Born-only comparison of ideal and WiFi-channelised frequency plans.

The A5 density phantom and 48-node A1b layer are used so that the effect of
the frequency plan is not hidden by the high-contrast torso resolution limit.
Truth data are generated on the 2.5 mm grid and inverted on the 5 mm grid.
"""
from __future__ import annotations

import argparse
import gc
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

from hex_analysis import psf as scalar_psf

from .born2d import (
    BornLayer,
    direct_transfer,
    forward_contrast_streaming,
    perturb_measurements,
)
from .frequency_plans import make_frequency_plans, timing_for_layer
from .geometry import (
    A1B_RING_RADIUS_MM,
    CONTRAST_PER_DENSITY,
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


def data_relative_error(reference, estimate):
    off = ~np.eye(reference.shape[-1], dtype=bool)
    return float(
        np.linalg.norm((estimate - reference)[..., off])
        / np.linalg.norm(reference[..., off])
    )


def plot_plans(out: Path, plans):
    fig, ax = plt.subplots(figsize=(12, 5.2), constrained_layout=True)
    names = list(plans)
    for row, name in enumerate(names):
        p = plans[name]
        freqs = p["frequencies_ghz"]
        ax.scatter(freqs, np.full(len(freqs), row), s=6, c=["#00786e"] * len(freqs))
        ax.hlines(row, p["channels_ghz"].min() if len(p["channels_ghz"]) else freqs.min(),
                  p["channels_ghz"].max() if len(p["channels_ghz"]) else freqs.max(),
                  color="0.7", zorder=0)
        ax.text(2.400, row + 0.17,
                f"{name}: {p['n_tones_unique']} unique tones, "
                f"{p['n_channel_captures']} channel capture(s)",
                fontsize=8.5)
    ax.set_yticks(range(len(names)))
    ax.set_yticklabels(names)
    ax.set_xlim(2.397, 2.484)
    ax.set_xlabel("Frequency (GHz)")
    ax.set_title("Frequency plans: measured OFDM tone grids and channel coverage")
    ax.grid(axis="x", alpha=0.25)
    fig.savefig(out / "frequency_plans.png", dpi=170)
    plt.close(fig)


def plot_reconstructions(out: Path, truth, results, plans):
    names = list(plans)
    fig, axes = plt.subplots(2, len(names), figsize=(4.0 * len(names), 8.2),
                             constrained_layout=True)
    extent = (-TARGET_RADIUS_MM, TARGET_RADIUS_MM,
              -TARGET_RADIUS_MM, TARGET_RADIUS_MM)
    for col, name in enumerate(names):
        for row, case in enumerate(("ideal", "noisy")):
            ax = axes[row, col]
            image = results[name][case]
            if row == 0:
                ax.set_title(name)
            im = ax.imshow(image.T, origin="lower", extent=extent, cmap="viridis",
                           vmin=0.0, vmax=1.0, interpolation="nearest")
            ax.set_aspect("equal")
            ax.set_xlabel("x (mm)")
            if col == 0:
                ax.set_ylabel("y (mm)")
            if row == 1:
                ax.set_title("")
            if col == 0:
                ax.text(-0.18, 0.5, case.capitalize(), transform=ax.transAxes,
                        rotation=90, va="center", ha="center", fontsize=11)
            plt.colorbar(im, ax=ax, shrink=0.82, label="density")
    fig.suptitle(
        "A5 density phantom reconstructions from ideal vs WiFi-channelised "
        "frequency plans",
        fontsize=14,
    )
    fig.savefig(out / "reconstruction_comparison.png", dpi=150)
    plt.close(fig)


def plot_metrics(out: Path, summary):
    plans = summary["plans"]
    names = list(plans)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), constrained_layout=True)
    for ax, case in zip(axes, ("ideal", "noisy")):
        vals = [plans[n][case]["metrics"]["nrmse_percent"] for n in names]
        x = np.arange(len(names))
        ax.bar(x, vals)
        ax.set_xticks(x)
        ax.set_xticklabels(names, rotation=25, ha="right")
        ax.set_ylabel("NRMSE vs truth (%)")
        ax.set_title(f"{case} 5 mm NRMSE")
        ax.grid(axis="y", alpha=0.25)
        for i, v in enumerate(vals):
            ax.text(i, v + 0.1, f"{v:.1f}", ha="center", fontsize=8)
    fig.savefig(out / "frequency_metrics.png", dpi=170)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path,
                        default=Path("results/tomography/a1b_frequency_plans"))
    parser.add_argument("--lambda", dest="lam", type=float, default=1e-6)
    parser.add_argument("--snr-db", type=float, default=20.0)
    parser.add_argument("--amp-error", type=float, default=0.005)
    parser.add_argument("--phase-error-deg", type=float, default=0.5)
    parser.add_argument("--noise-seed", type=int, default=20261228)
    parser.add_argument("--calibration-seed", type=int, default=20261229)
    parser.add_argument("--maxiter", type=int, default=200)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    timings = {}
    total_start = time.perf_counter()
    t0 = time.perf_counter()
    phantom = make_phantom(TRUTH_STEP_MM, seed=PHANTOM_SEED)
    coarse_grid = make_grid(RECON_STEP_MM, TARGET_RADIUS_MM)
    truth_coarse = coarse_truth(phantom.density, phantom.grid, coarse_grid)
    truth_support = truth_coarse > 0.0
    fine_density = phantom.density[phantom.grid.mask]
    nodes_mm, angles = ring_nodes()
    plans = make_frequency_plans()
    timings["truth_and_setup_s"] = time.perf_counter() - t0

    results = {}
    for name, plan in plans.items():
        t0 = time.perf_counter()
        freqs = plan["frequencies_ghz"]
        scatter = forward_contrast_streaming(
            phantom.grid, nodes_mm, freqs, fine_density,
            contrast_per_density=CONTRAST_PER_DENSITY,
        )
        empty = direct_transfer(freqs, nodes_mm)
        noisy = perturb_measurements(
            scatter, empty, snr_db=args.snr_db,
            amplitude_error_std=args.amp_error,
            phase_error_std_deg=args.phase_error_deg,
            noise_seed=args.noise_seed,
            calibration_seed=args.calibration_seed,
        )
        np.savez_compressed(
            args.out / f"measurements_{name}.npz",
            frequencies_ghz=freqs,
            nodes_mm=nodes_mm,
            scatter_ideal=scatter.astype(np.complex64),
            scatter_noisy=noisy["scatter_noisy"].astype(np.complex64),
            empty_ideal=empty.astype(np.complex64),
            empty_noisy=noisy["empty_noisy"].astype(np.complex64),
        )
        timing = time.perf_counter() - t0
        t0 = time.perf_counter()
        model = BornLayer(
            coarse_grid, nodes_mm=nodes_mm, freqs_ghz=freqs,
            contrast_per_density=CONTRAST_PER_DENSITY,
        )
        rec_ideal, res_ideal = reconstruct(
            model, scatter, args.lam, maxiter=args.maxiter
        )
        rec_noisy, res_noisy = reconstruct(
            model, noisy["scatter_noisy"], args.lam, maxiter=args.maxiter
        )
        m_ideal = reconstruction_metrics(
            truth_coarse, rec_ideal, truth_support, coarse_grid.mask
        )
        m_noisy = reconstruction_metrics(
            truth_coarse, rec_noisy, truth_support, coarse_grid.mask
        )
        psf_field = scalar_psf(
            N_NODES, A1B_RING_RADIUS_MM, np.array([0.0]), np.array([0.0]),
            freqs * 1e9, axis=0, umax=150, step=1.0,
        )
        off = ~np.eye(N_NODES, dtype=bool)
        data_residual_ideal = float(
            np.linalg.norm(
                (model.forward(rec_ideal[coarse_grid.mask]) - scatter)[:, off]
            ) / np.linalg.norm(scatter[:, off])
        )
        data_residual_noisy = float(
            np.linalg.norm(
                (model.forward(rec_noisy[coarse_grid.mask])
                 - noisy["scatter_noisy"])[:, off]
            ) / np.linalg.norm(noisy["scatter_noisy"][:, off])
        )
        results[name] = dict(
            ideal=rec_ideal,
            noisy=rec_noisy,
            freq_psf=psf_field["fwhm_mm"],
            m_ideal=m_ideal,
            m_noisy=m_noisy,
            timing=timing,
            recon_time=time.perf_counter() - t0,
            n_tones=len(freqs),
            n_channels=plan["n_channel_captures"],
            data_shape=list(scatter.shape),
            data_residual_ideal=data_residual_ideal,
            data_residual_noisy=data_residual_noisy,
        )
        del model
        gc.collect()

    # The plot shows reconstructed maps; pass only the arrays.
    plot_results = {}
    for name, entry in results.items():
        plot_results[name] = {
            "ideal": entry["ideal"],
            "noisy": entry["noisy"],
        }

    # Save maps and summary.
    maps = {"coarse_truth": truth_coarse.astype(np.float32)}
    for name, entry in results.items():
        maps[f"{name}_ideal"] = entry["ideal"].astype(np.float32)
        maps[f"{name}_noisy"] = entry["noisy"].astype(np.float32)
    np.savez_compressed(args.out / "reconstructions.npz", **maps)

    plan_summary = {}
    for name, plan in plans.items():
        entry = results[name]
        if plan["native_wifi"]:
            acquisition = timing_for_layer(plan, nodes=48)
        else:
            n_slots = plan["n_tones_unique"] * 48
            acquisition = {
                "native_wifi": False,
                "note": "synthetic; if implemented as an 81-step raw-IQ sweep with one tone per slot and 48 TX slots, not as native WiFi CSI",
                "total_tx_slots": n_slots,
                "frame_seconds_at_slot_rates": {
                    "100": n_slots / 100.0,
                    "500": n_slots / 500.0,
                },
            }
        plan_summary[name] = {
            "label": plan["name"],
            "n_channel_captures": plan["n_channel_captures"],
            "channels_ghz": plan["channels_ghz"].tolist(),
            "n_tones_unique": plan["n_tones_unique"],
            "raw_tone_measurements": plan["raw_tone_measurements"],
            "native_wifi": plan["native_wifi"],
            "frequency_range_ghz": [
                float(plan["frequencies_ghz"].min()),
                float(plan["frequencies_ghz"].max()),
            ],
            "bandwidth_mhz": 1000.0 * plan["bandwidth_ghz"],
            "psf_fwhm_mm_x": entry["freq_psf"],
            "acquisition_plan_48node": acquisition,
            "data_shape": entry["data_shape"],
            "ideal": {
                "metrics": entry["m_ideal"],
                "data_residual_relative": entry["data_residual_ideal"],
            },
            "noisy": {
                "metrics": entry["m_noisy"],
                "data_residual_relative": entry["data_residual_noisy"],
            },
            "reconstruction_seconds": entry["recon_time"],
            "data_generation_seconds": entry["timing"],
        }
    summary = {
        "target": "A5 seeded density phantom, 48-node A1b single layer",
        "truth_step_mm": TRUTH_STEP_MM,
        "reconstruction_step_mm": RECON_STEP_MM,
        "n_nodes": N_NODES,
        "contrast_per_density": CONTRAST_PER_DENSITY,
        "lambda": args.lam,
        "snr_db": args.snr_db,
        "amp_error": args.amp_error,
        "phase_error_deg": args.phase_error_deg,
        "plans": plan_summary,
        "frequency_plan_note": (
            "Native WiFi CSI gives 56 tones per HT20 channel and 114 tones per "
            "HT40 channel; each channel is a separate capture and requires "
            "its own calibration. Overlapping HT40 tones are merged to a unique "
            "frequency set for this comparison."
        ),
        "simulation_only": True,
        "timings_total_s": None,
    }
    timings["total_s"] = time.perf_counter() - total_start
    summary["timings_total_s"] = timings["total_s"]
    (args.out / "summary.json").write_text(json.dumps(json_ready(summary), indent=2) + "\n")
    plot_plans(args.out, plans)
    plot_reconstructions(args.out, truth_coarse, plot_results, plans)
    plot_metrics(args.out, summary)
    print(f"wrote {args.out}", flush=True)
    print(json.dumps({
        n: {
            "tones": plan_summary[n]["n_tones_unique"],
            "psf_mm": round(plan_summary[n]["psf_fwhm_mm_x"], 2),
            "ideal_nrmse": round(plan_summary[n]["ideal"]["metrics"]["nrmse_percent"], 2),
            "noisy_nrmse": round(plan_summary[n]["noisy"]["metrics"]["nrmse_percent"], 2),
        } for n in plan_summary
    }, indent=2), flush=True)
    print("timings", json.dumps(timings, indent=2), flush=True)


if __name__ == "__main__":
    main()
