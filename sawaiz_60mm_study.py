"""Engineering study of the supplied SAWAIZ 60 mm concentric dual-band tile.

The PDF is an antenna/coil concept, not a complete module.  This script checks
the geometry, compares the annular-ring modes with the 31.1 mm solid patch
reference, estimates the 5 GHz patch resonance, computes coil areas and
clearances, and estimates the cost/housing impact.  It is not a full-wave
result.  Run:

  .venv/bin/python sawaiz_60mm_study.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import eigsh

import hex_analysis as h

OUT = Path("results/sawaiz_60mm_study")
CURRENT = Path("results/sawaiz_c5/summary.json")
SQRT3 = math.sqrt(3)


def hex_area(af):
    return SQRT3 / 2 * af ** 2


def mask_hex(W, X, Y):
    rc = W / SQRT3
    return (np.abs(X) <= W / 2) & (np.abs(Y) <= rc - np.abs(X) / SQRT3)


def ring_mode_spectrum(hg=0.15):
    half = 45.0
    n = int(2 * half / hg)
    xs = (np.arange(n) + 0.5) * hg - half
    X, Y = np.meshgrid(xs, xs, indexing="ij")
    solid = mask_hex(31.1, X, Y)
    ks = float(np.sqrt(max(h.eig_domain(solid, hg, k=3)[1], 0)))
    ring = mask_hex(42.0, X, Y) & ~mask_hex(22.0, X, Y)
    vals = np.sqrt(np.maximum(h.eig_domain(ring, hg, k=9), 0))
    modes = [float(v) for v in vals[1:7]]
    return ks, modes, xs


def target_outer_for_inner(inner, target_k, hg=0.15):
    half = 45.0
    n = int(2 * half / hg)
    xs = (np.arange(n) + 0.5) * hg - half
    X, Y = np.meshgrid(xs, xs, indexing="ij")
    solid = mask_hex(31.1, X, Y)
    ks = float(np.sqrt(max(h.eig_domain(solid, hg, k=3)[1], 0)))
    rows = []
    for outer in np.arange(38.0, 48.01, 0.5):
        vals = np.sqrt(np.maximum(
            h.eig_domain(mask_hex(outer, X, Y) & ~mask_hex(inner, X, Y), hg, k=8), 0))
        rows.append((outer, float(vals[3])))
    for (o1, k1), (o2, k2) in zip(rows, rows[1:]):
        if (k1 - target_k) * (k2 - target_k) <= 0:
            return o1 + (target_k - k1) * (o2 - o1) / (k2 - k1)
    return None


def coil_geometry(outer_centreline_af, turns, trace, gap, board_af=60.0):
    # The trace and gap are full radial dimensions, not half-widths.  Adjacent
    # turn centrelines therefore differ by trace+gap, and a turn's copper
    # extends trace/2 to either side of its centreline.  This matches the
    # vector geometry in the supplied PDF (0.54 mm TX and 0.32 mm RX pitch).
    spacing_radial = trace + gap
    rows = []
    for i in range(turns):
        cl = outer_centreline_af - i * spacing_radial
        rows.append((cl, cl + trace / 2, cl - trace / 2))
    return {
        "outer_centreline_af_mm": outer_centreline_af,
        "turns": turns,
        "trace_mm": trace,
        "gap_mm": gap,
        "turn_centrelines_af_mm": [round(r[0], 3) for r in rows],
        "outer_edges_af_mm": [round(r[1], 3) for r in rows],
        "inner_edges_af_mm": [round(r[2], 3) for r in rows],
        "outer_clearance_to_board_mm": round((board_af - (outer_centreline_af + trace / 2)) / 2, 3),
        "inner_radius_mm": round(rows[-1][2] / 2, 3),
        "mean_area_mm2": float(np.mean([hex_area(r[0]) for r in rows])),
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ks, ring_ks, xs = ring_mode_spectrum()
    f_solid = 2.479465952762322
    ring_f = [f_solid * k / ks for k in ring_ks]
    # solid 31.1 mm reference is at f_solid in the existing scalar calibration.
    target_k = ks * 2.44 / f_solid
    tuned_outer = target_outer_for_inner(22.0, target_k)

    # Existing 56 mm C5 geometry and coils.
    tx_current = [53.6, 52.4, 51.2]
    rx_current = [47.6, 46.4, 45.2, 44.0, 42.8]
    tx_ref = coil_geometry(58.0, 3, 0.38, 0.16)
    rx_ref = coil_geometry(56.0, 5, 0.18, 0.14)
    tx_moment_ratio = tx_ref["mean_area_mm2"] / float(np.mean([hex_area(a) for a in tx_current]))
    rx_moment_ratio = rx_ref["mean_area_mm2"] / float(np.mean([hex_area(a) for a in rx_current]))

    # First-order 5 GHz patch resonances on the existing 1.2906 mm FR4 stack.
    cc = h.cavity_constants()
    h.KF = cc["hex_shape_factor"]
    h.CAL = 2.464 / h.f_disk(33.3)
    patch5 = {str(w): 1000 * h.f_hex(w) for w in (13.0, 13.7, 14.0, 14.58)}

    # Current selected C5 cost (16-node ring, including the second switch).
    current = json.loads(CURRENT.read_text())
    current_cost = current["cost"]["ring16_with_c5"]
    # Cost scaling: current 56 mm board / 60 mm housing -> 60 mm board / 64 mm
    # housing, and removing the separate 56 mm passive patch PCB from baseline.
    board_scale = (60.0 / 56.0) ** 2
    housing_scale = (64.0 / 60.0) ** 2
    passive_saving = 0.25 * 16
    board_extra = 1.30 * (board_scale - 1) * 16
    housing_extra = 0.20 * (housing_scale - 1) * 16
    # Two BGS12WN6 SPDT versus the two $0.30 switch lines in the current plan.
    spdt_low, spdt_high = 0.19, 0.46
    switch_delta_low = 16 * (2 * spdt_low - 0.60)
    switch_delta_high = 16 * (2 * spdt_high - 0.60)
    cost_low = current_cost["thirty_plus"] - passive_saving + board_extra + housing_extra + switch_delta_low
    cost_high = current_cost["ten_plus"] - passive_saving + board_extra + housing_extra + switch_delta_high

    summary = {
        "status": "study of the supplied SAWAIZ_60mm.pdf tile; not adopted and not full-wave",
        "source_pdf": "docs/hex64/SAWAIZ_60mm.pdf",
        "reference_geometry": {
            "board_across_flats_mm": 60.0,
            "board_corner_span_mm": 69.28,
            "g5_patch_af_mm": 14.0,
            "ring24_outer_inner_af_mm": [42.0, 22.0],
            "ring24_width_mm": 10.0,
            "patch_to_ring_flat_gap_mm": 4.0,
            "tx_turns_trace_gap_mm": [3, 0.38, 0.16],
            "rx_turns_trace_gap_mm": [5, 0.18, 0.14],
            "g5_feeds_xy_mm": {"H": [3.0, 0.0], "V": [0.0, 3.0]},
            "ring24_feeds_xy_mm": {"H": [16.0, 0.0], "V": [0.0, 18.5]},
        },
        "coil_geometry": {
            "tx": tx_ref,
            "rx": rx_ref,
            "radial_gap_af_mm": round(tx_ref["inner_edges_af_mm"][-1] - rx_ref["outer_edges_af_mm"][0], 3),
            "radial_overlap_af_mm": 0.0,
            "note": "No projected overlap: TX inner edge 56.73 mm, RX outer edge 56.09 mm AF, 0.64 mm gap. The PDF still places TX on L1 and RX on L4 for routing, ground and independent coil drive; that is a choice, not an overlap requirement.",
            "tx_mean_area_gain_vs_current": tx_moment_ratio,
            "rx_mean_area_gain_vs_current": rx_moment_ratio,
        },
        "aperture_area": {
            "current_2g4_solid_copper_mm2": hex_area(31.1),
            "reference_2g4_ring_copper_mm2": hex_area(42.0) - hex_area(22.0),
            "change_pct": (hex_area(42.0) - hex_area(22.0)) / hex_area(31.1) * 100 - 100,
            "current_5g_patch_copper_mm2": hex_area(13.0),
            "reference_5g_patch_copper_mm2": hex_area(14.0),
            "five_g_change_pct": (hex_area(14.0) / hex_area(13.0) - 1) * 100,
            "note": "Copper area is not gain. On directly grounded FR4 the 42/22 ring's 2.4 GHz-region pair is azimuthally n=2 and has a broadside null; A14's air-suspended carrier moves the usable n=1 broadside pair into band.",
        },
        "ring_mode_check": {
            "method": "same scalar cavity solver/calibration as the 31.1 mm solid patch; first-order only",
            "solid_31p1_k_per_mm": ks,
            "ring42_22_k_per_mm": ring_ks,
            "ring42_22_mode_centre_frequencies_ghz": [round(f, 3) for f in ring_f],
            "note": "The 42/22 ring's lowest pair is n=1 at ~1.31 GHz; the next pair is n=2 at ~2.59 GHz. An n=2 mode has a broadside null; 90 degree H/V feeds do not give two orthogonal n=2 polarisations (45 degree separation would be required). The 2.59 GHz pair is therefore not a usable target-facing 2.4 GHz broadside mode. A14 resolves the mode by air-suspending the ring.",
            "n2_tuned_outer_for_inner22_at_2p44GHz_mm": None if tuned_outer is None else round(tuned_outer, 2),
            "n2_tuned_outer_note": "This scales the n=2 pair, not the broadside n=1 mode; do not use it as a 2.44 GHz broadside design.",
        },
        "five_g_patch_resonance_on_current_stack_ghz": patch5,
        "five_g_note": "14 mm is near the 5.39 GHz range, not the 5.8 GHz band on the current 1.2906 mm FR4 stack; 13 mm is the current 5.8 GHz estimate. The PDF's layer/stack and target 5 GHz channel are not specified.",
        "board_and_housing": {
            "current_board_af_mm": 56.0,
            "current_housing_af_mm": 60.0,
            "reference_board_af_mm": 60.0,
            "required_housing_if_2mm_wall_mm": 64.0,
            "board_area_increase_pct": (board_scale - 1) * 100,
            "housing_area_increase_if_64_pct": (housing_scale - 1) * 100,
            "current_16_ring_diameter_mm": 307.55,
            "reference_16_ring_diameter_if_64_housing_mm": round(64.0 / (2 * math.sin(math.pi / 16)) * 2, 2),
            "current_component_annulus_between_patch31p1_and_loop42p4_mm2": float(
                hex_area(42.4) - hex_area(31.1)),
            "component_annulus_between_ring42_and_rx_inner_mm2": float(
                hex_area(rx_ref["inner_edges_af_mm"][-1]) - hex_area(42.0)),
            "note": "A 60 mm board does not fit the current 60 mm housing whose PCB opening is 56 mm. The PDF omits components, feeds, matching, ground clearances and mounting.",
        },
        "cost_planning": {
            "current_selected_ring16_c5_usd": current_cost,
            "assumptions": "current 16-node C5 ring; drop the 56 mm passive patch PCB; grow main board 56->60 AF and housing 60->64 AF; use two BGS12WN6 SPDT instead of two $0.30 switches",
            "passive_pcb_saving_usd": passive_saving,
            "main_pcb_area_increment_usd": board_extra,
            "housing_area_increment_usd": housing_extra,
            "bgs12wn6_price_range_usd": [spdt_low, spdt_high],
            "switch_cost_delta_usd": [switch_delta_low, switch_delta_high],
            "ring16_without_switch_price_delta_usd": [
                round(current_cost["thirty_plus"] - passive_saving + board_extra + housing_extra, 2),
                round(current_cost["ten_plus"] - passive_saving + board_extra + housing_extra, 2),
            ],
            "reference_ring16_usd": [round(cost_low, 2), round(cost_high, 2)],
            "excluded": "optional passive stacked antenna PCB, any separate active board/connectors, hubs, cables, shipping, taxes, labour, assembly, feed/matching parts",
            "note": "Area-scaled PCB/housing costs are planning estimates, not JLC quotes. Price/stock must be rechecked.",
        },
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
