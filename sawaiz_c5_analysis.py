"""Analytical summary for the SAWAIZ C5 16-node desktop prototype.

Scalar geometry/PSF plus planning arithmetic only.  It is not a dual-band RF,
magnetic or bench result.  Run:

  .venv/bin/python sawaiz_c5_analysis.py
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import numpy as np

import hex_analysis as h
from hex_analysis import psf

OUT = Path("results/sawaiz_c5")
SOURCE_COST = Path("docs/manufacturing/sawaiz-estimated-costs-2026-12-27.csv")
N = 16
ROWS = 1
MODULE_AF = 60.0
PCB_AF = 56.0
PATCH_AF = 31.1
PITCH_MM = 51.9615
SLOT_RATES = (100, 500)
CHANNELS = {"single_wifi_channel": 1, "four_ht20": 4}
C3_COST = 1.75
# LCSC C54951939 (ESP32-C5HF4-V1.2), seen 2026-12-27: $3.3629 at 10+,
# $3.0236 at 30+.  The 16-node build uses the 10+ tier; the 30+ tier is shown
# as the lower planning bound.  Verify price/stock before ordering.
C5_COST = {"ten_plus": 3.3629, "thirty_plus": 3.0236}
SECOND_SP3T_COST = 0.30


def read_cost():
    rows = list(csv.DictReader(SOURCE_COST.open()))
    per_node = sum(float(r["USD_per_node"]) for r in rows if r["Item"] != "Total")
    per_64 = sum(float(r["USD_per_64_nodes"]) for r in rows if r["Item"] != "Total")
    return rows, per_node, per_64


def patch_width(freq_ghz):
    """First-order hex patch width on the existing 1.2906 mm FR4 stack."""
    cc = h.cavity_constants()
    h.KF = cc["hex_shape_factor"]
    h.CAL = 2.464 / h.f_disk(33.3)
    lo, hi = 5.0, 20.0
    target = freq_ghz * 1000.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if 1000 * h.f_hex(mid) > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def timing(nodes=N):
    one_pol = {}
    all_pol = {}
    for label, n_channels in CHANNELS.items():
        one_pol[label] = {str(rate): nodes * n_channels / rate for rate in SLOT_RATES}
        all_pol[label] = {str(rate): nodes * n_channels * 4 / rate for rate in SLOT_RATES}
    return {
        "assumption": "100-500 TX slots/s planning envelope from A8; no switching/calibration/backhaul",
        "nodes": nodes,
        "one_polarization": one_pol,
        "two_feeds_both_ends_4_polarizations": all_pol,
    }


def data_budget(nodes=N):
    pairs = nodes * (nodes - 1)
    pol = pairs * 4
    one_scan = pol * 64 * 4
    return {
        "sawaiz_64bin_4byte": {
            "bins": 64,
            "bytes_per_complex": 4,
            "one_scan_MB": one_scan / 1e6,
            "per_node_bytes_per_scan": (nodes - 1) * 4 * 64 * 4,
            "per_node_Mbit_s_at_10_scans": (nodes - 1) * 4 * 64 * 4 * 10 * 8 / 1e6,
            "aggregate_Mbit_s_at_10_scans": one_scan * 10 * 8 / 1e6,
        },
        "single_ht40_complex32": {
            "tones": 114,
            "one_polarization_MB": pairs * 114 * 8 / 1e6,
            "four_polarizations_MB": pol * 114 * 8 / 1e6,
        },
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    radius = MODULE_AF / (2 * math.sin(math.pi / N))
    tones24 = np.linspace(2.400, 2.480, 81) * 1e9
    tones58 = np.linspace(5.725, 5.875, 151) * 1e9
    hpsf = psf(N, radius, np.array([0.0]), np.array([0.0]), tones24, 0, umax=120)
    gpsf = psf(N, radius, np.array([0.0]), np.array([0.0]), tones58, 0, umax=120)
    rows, per_node, per_64 = read_cost()
    mag = next(r for r in rows if r["Item"] == "MMC5983MA")
    mag_pass = next(r for r in rows if r["Item"] == "Magnetometer passives")
    bridge = next(r for r in rows if r["Item"] == "TC118S candidate")
    bridge_pass = next(r for r in rows if r["Item"] == "Bridge passives")
    c5_node_cost = {k: per_node - C3_COST + v + SECOND_SP3T_COST
                    for k, v in C5_COST.items()}
    summary = {
        "status": "SAWAIZ C5 16-node desktop: scalar geometry/planning; no dual-band RF, magnetic or bench validation",
        "source": "SAWAIZ update 27 December 2026; ESP32-C5 datasheet v1.5 and hardware design guide",
        "geometry": {
            "modules": N,
            "rows": ROWS,
            "module_across_flats_mm": MODULE_AF,
            "pcb_across_flats_mm": PCB_AF,
            "driven_patch_2g4_across_flats_mm": PATCH_AF,
            "passive_patch_2g4_across_flats_mm": PATCH_AF,
            "ring_radius_mm": radius,
            "ring_diameter_mm": 2 * radius,
            "row_pitch_mm": PITCH_MM,
            "alternate_row_offset_deg": 360 / (2 * N),
        },
        "rf": {
            "mcu": "ESP32-C5HF4 (LGA48 6x6 mm per datasheet; LCSC labels its C54951939 listing QFN-48; 4 MB in-package flash)",
            "package_mm": [6.0, 6.0],
            "bands_GHz": {"2g4": [2.412, 2.484], "5g": [5.180, 5.885]},
            "rf_ports": {"ANT_2G_pin": 42, "ANT_5G_pin": 48},
            "band_mode": "separate antennas, time-division multiplexed; not simultaneous",
            "duplexer_alternative": "LFD182G45DCHD481 for one dual-band antenna",
            "switches": "two BGS13SN8 SP3T switches (0.1-6 GHz), one per antenna port; two orthogonal feed throws plus CAL; the two polarities of each band are sequential",
            "wifi_bandwidth": "802.11n 20/40 MHz; 802.11ax 20 MHz only",
            "raw_iq": "ESP-SDR C5 receive supports 5 GHz; 80..4 MS/s; open path receive-focused",
            "five_g_patch": {
                "width_across_flats_mm": patch_width(5.8),
                "centre_frequency_for_size_ghz": 5.8,
                "polarizations": "two orthogonal slant feeds at radius 3.3 mm, +/-45 deg; selected sequentially (C5 is 1T1R)",
                "placement": "target-facing centre of passive board, in front of the 2.4 GHz passive patch",
                "feed_status": "C5 ANT_5G (pin 48) through a 0201 CLC match; feed through the passive stack and 2.4 GHz coexistence are unresolved",
            },
        },
        "psf": {
            "source": "hex_analysis.psf; scalar phase-only; one 16-node ring; no elevation rows",
            "2g4": {
                "tones": "81 over 2.400-2.480 GHz",
                "horizontal_fwhm_mm": float(hpsf["fwhm_mm"]),
                "horizontal_first_split_mm": hpsf["first_split_mm"],
            },
            "5g8": {
                "tones": "151 over 5.725-5.875 GHz",
                "horizontal_fwhm_mm": float(gpsf["fwhm_mm"]),
                "horizontal_first_split_mm": gpsf["first_split_mm"],
            },
            "vertical_fwhm_mm": None,
            "note": "A single ring has no elevation baseline. Horizontal PSF is ~13.9 mm at 5.8 GHz and ~33.1 mm at 2.4 GHz in this scalar model.",
        },
        "timing": timing(),
        "data_budget": data_budget(),
        "magnetic": {
            "magnetometer": "MMC5983MA, 3-axis, every node",
            "magnetometer_axes": N * 3,
            "tx_coil_turns": 3,
            "pickup_loops": "one-turn and five-turn concentric loops (concept envelopes)",
            "bridge_candidates": ["TC118S", "DRV8837"],
            "all_nodes_continuous_coil_current_A_at_100mA": N * 0.1,
            "all_nodes_continuous_coil_power_W_at_5V": N * 0.1 * 5.0,
            "status": "same full magnetic concept as A11; envelopes only",
        },
        "cost": {
            "source_csv": str(SOURCE_COST),
            "source_base_per_node": per_node,
            "source_base_64_nodes": per_64,
            "c3_line_in_source": C3_COST,
            "c5_planning_prices": C5_COST,
            "second_sp3t_estimate": SECOND_SP3T_COST,
            "base_16_nodes_at_source": per_node * N,
            "per_node_with_c5": c5_node_cost,
            "ring16_with_c5": {k: v * N for k, v in c5_node_cost.items()},
            "caveats": "source excludes hubs/cables/shipping/taxes/labour/optional amplifiers; C5 5 GHz patch feed, matching and extra board layers are not itemised",
            "sensor_and_passives_per_node": float(mag["USD_per_node"]) + float(mag_pass["USD_per_node"]),
            "sensor_and_passives_16": float(mag["USD_per_64_nodes"]) / 4 + float(mag_pass["USD_per_64_nodes"]) / 4,
            "bridge_and_passives_per_node": float(bridge["USD_per_node"]) + float(bridge_pass["USD_per_node"]),
        },
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
