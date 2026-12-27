"""Analytical summary for the SAWAIZ one-ring prototype.

This is the scalar, idealised geometry/PSF model plus planning arithmetic; it
is not a magnetic, full-wave or bench result.  Run:

  .venv/bin/python sawaiz_analysis.py
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import numpy as np

from hex_analysis import psf

OUT = Path("results/sawaiz")
SOURCE_COST = Path("docs/manufacturing/sawaiz-estimated-costs-2026-12-27.csv")
N = 64
ROWS = 1
MODULE_AF = 60.0
PCB_AF = 56.0
PATCH_AF = 31.1
PITCH_MM = 51.9615
SLOT_RATES = (100, 500)
CHANNELS = {"single_wifi_channel": 1, "four_ht20": 4}


def read_cost():
    rows = list(csv.DictReader(SOURCE_COST.open()))
    per_node = sum(float(r["USD_per_node"]) for r in rows if r["Item"] != "Total")
    per_64 = sum(float(r["USD_per_64_nodes"]) for r in rows if r["Item"] != "Total")
    return rows, per_node, per_64


def timing(nodes=N):
    """Best-case TX-slot arithmetic using the A8 100-500 slots/s envelope.

    One polarization is one TX feed at each end.  The full 2x2 polarization
    set requires two TX-feed choices and two RX-feed choices, so it multiplies
    the slot count by four.  Switching, calibration, hub/backhaul and
    feed-settling time are not included.
    """
    one_pol = {}
    all_pol = {}
    for label, n_channels in CHANNELS.items():
        one_pol[label] = {
            str(rate): nodes * n_channels / rate for rate in SLOT_RATES
        }
        all_pol[label] = {
            str(rate): nodes * n_channels * 4 / rate for rate in SLOT_RATES
        }
    return {
        "assumption": "100-500 TX slots/s planning envelope from A8; no switching/calibration/backhaul",
        "nodes": nodes,
        "one_polarization": one_pol,
        "two_feeds_both_ends_4_polarizations": all_pol,
    }


def data_budget(nodes=N):
    """One-ring traffic at two formats used in the SAWAIZ/A8 discussions."""
    pairs = nodes * (nodes - 1)
    pol = pairs * 4
    result = {}
    for label, n_tones in (("single_verified_ht20", 56), ("single_ht40", 114),
                           ("four_ht20_unique", 224)):
        result[label] = {
            "tones": n_tones,
            "one_polarization_complex32_MB": pairs * n_tones * 8 / 1e6,
            "four_polarizations_complex32_MB": pol * n_tones * 8 / 1e6,
        }
    # The SAWAIZ note's 64-bin, 4-byte coefficient, 10 scans/s budget:
    one_scan = pol * 64 * 4
    result["sawaiz_64bin_4byte"] = {
        "bins": 64,
        "bytes_per_complex": 4,
        "one_scan_MB": one_scan / 1e6,
        "per_node_bytes_per_scan": (nodes - 1) * 4 * 64 * 4,
        "per_node_Mbit_s_at_10_scans": (nodes - 1) * 4 * 64 * 4 * 10 * 8 / 1e6,
        "aggregate_Mbit_s_at_10_scans": one_scan * 10 * 8 / 1e6,
    }
    return result


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    radius = MODULE_AF / (2 * math.tan(math.pi / N))
    tones = np.arange(2400, 2481) * 1e6
    h = psf(N, radius, np.array([0.0]), np.array([0.0]), tones, 0, umax=80)
    # The vertical PSF is undefined for a single ring: there is no elevation
    # baseline.  Do not report a number for it.
    rows, per_node, per_64 = read_cost()
    mag = next(r for r in rows if r["Item"] == "MMC5983MA")
    mag_pass = next(r for r in rows if r["Item"] == "Magnetometer passives")
    coil = next(r for r in rows if r["Item"] == "TC118S candidate")
    coil_pass = next(r for r in rows if r["Item"] == "Bridge passives")
    coil_current_a = 0.1
    summary = {
        "status": "SAWAIZ one-ring prototype: scalar geometry/planning model; no magnetic or bench validation",
        "source": "SAWAIZ engineering update 27 December 2026; current A1b two-feed patch stack retained",
        "geometry": {
            "modules": N,
            "rows": ROWS,
            "module_across_flats_mm": MODULE_AF,
            "pcb_across_flats_mm": PCB_AF,
            "driven_patch_across_flats_mm": PATCH_AF,
            "passive_patch_across_flats_mm": PATCH_AF,
            "ring_radius_mm": radius,
            "ring_diameter_mm": 2 * radius,
            "row_pitch_mm": PITCH_MM,
            "alternate_row_offset_deg": 360 / (2 * N),
        },
        "psf": {
            "source": "hex_analysis.psf; 81 tones 2.400-2.480 GHz; scalar phase-only; 1 ring",
            "horizontal_fwhm_mm": float(h["fwhm_mm"]),
            "horizontal_first_split_mm": h["first_split_mm"],
            "vertical_fwhm_mm": None,
            "note": "A single ring has no elevation baseline; vertical resolution requires stacked rings. A0's 64x23 model gives 49.4 mm vertical FWHM.",
        },
        "timing": timing(),
        "data_budget": data_budget(),
        "magnetic": {
            "magnetometer": "MMC5983MA, 3-axis, every node",
            "magnetometer_axes_one_ring": N * 3,
            "tx_coil_turns": 3,
            "pickup_loops": "one-turn and five-turn concentric loops (concept envelopes)",
            "bridge_candidates": ["TC118S", "DRV8837"],
            "coil_current_example_A": coil_current_a,
            "all_nodes_continuous_coil_current_A_at_100mA": N * coil_current_a,
            "all_nodes_continuous_coil_power_W_at_5V": N * coil_current_a * 5.0,
            "sensitivity_example": "0.56 nT at 600 mm vs 0.4 mG (40 nT) RMS at BW=00/50 Hz; single-sample SNR about 0.014",
            "noise_note": "MMC5983MA noise is 1.2 mG at the fastest normal bandwidth; 20 kHz drive is outside the magnetometer band.",
            "status": "mechanical/electrical envelopes only; no magnetic model, routing or calibration",
        },
        "cost": {
            "source_csv": str(SOURCE_COST),
            "roster": "one 64-node ring; full SAWAIZ magnetic BOM; excludes hubs, cables, shipping, taxes, labour and optional amplifiers",
            "usd_per_node": per_node,
            "usd_per_64_nodes": per_64,
            "sensor_and_passives_usd_per_node": float(mag["USD_per_node"]) + float(mag_pass["USD_per_node"]),
            "sensor_and_passives_usd_per_ring": float(mag["USD_per_64_nodes"]) + float(mag_pass["USD_per_64_nodes"]),
            "bridge_and_passives_usd_per_node": float(coil["USD_per_node"]) + float(coil_pass["USD_per_node"]),
        },
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
