"""Scale estimate for a 64 x 32 full-body SAWAIZ array.

This is a planning calculation, not an electromagnetic or reconstruction run.
It scales the measured 32 x 8 synthetic sweep and native openEMS timings to
2048 nodes and estimates data, memory, acquisition and FDTD cost.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results" / "fullbody_64x32"
RENDER = ROOT / "renders" / "sawaiz_fullbody_64x32_geometry.png"

N_RING = 64
ROWS = 32
NODES = N_RING * ROWS
PORTS = 2 * NODES
PITCH = 64.4
PRINT_CLEAR = 0.4
ROW_PITCH = PITCH * math.sqrt(3.0) / 2.0
INWARD_REACH = 16.37
R_FRONT = PITCH / (2.0 * math.sin(math.pi / N_RING))
R_PCB = R_FRONT + INWARD_REACH
R_REAR = R_PCB + 13.6
HEX_CIRCUMRADIUS = PITCH / math.sqrt(3.0)
CENTRE_SPAN = (ROWS - 1) * ROW_PITCH
OUTER_HEIGHT = CENTRE_SPAN + 2.0 * HEX_CIRCUMRADIUS

# Current 12-tone synthetic suite, measured on the local arm64 machine after
# focus_links --fresh --wave (results/tomography/focus32/links/fresh.json).
CURRENT_SWEEP = {
    "torso": {"nodes": 256, "readings": 3133440, "seconds": 0.8997274590074085},
    "arm32": {"nodes": 256, "readings": 3133440, "seconds": 1.7926648339926032},
    "arm16": {"nodes": 128, "readings": 780288, "seconds": 0.5340078750014072},
}

# Current native 32 x 8 torso benchmark from Chimera. The high-band sample is
# deliberately marked invalid because its excitation was cut off at 256 steps.
NATIVE_LOW_TORSO = {
    "cells": 3069495, "steps": 616, "total_s": 194.44879820011556,
    "solver_s": 58.08, "final_db": -34.52,
}
NATIVE_LOW_EMPTY = {
    "cells": 3069495, "steps": 632, "total_s": 70.1057282006368,
    "solver_s": 58.09, "final_db": -35.75,
}
NATIVE_HIGH_INVALID = {
    "cells": 15463539, "steps": 256, "total_s": 662.2087171999738,
    "solver_s": 82.93, "final_db": -5.96,
}
OLD_GEOMETRY = {
    "low_extents_mm": (486.44, 484.44, 343.44),
    "high_extents_mm": (435.708, 434.708, 293.208),
    "old_radius_mm": 344.884,
    "old_z_outer_mm": 232.15,
}


def readings_per_tone():
    ordered = 4 * NODES * (NODES - 1)
    return ordered, ordered // 2


def mesh_scale():
    """Approximate cell ratio by extending the current mesh margins around the
    new node radius and row extent. This is a planning ratio, not a mesh."""
    out = {}
    for band, extents, cells in (
        ("low", OLD_GEOMETRY["low_extents_mm"], NATIVE_LOW_TORSO["cells"]),
        ("high", OLD_GEOMETRY["high_extents_mm"], NATIVE_HIGH_INVALID["cells"]),
    ):
        mx = extents[0] - OLD_GEOMETRY["old_radius_mm"]
        my = extents[1] - OLD_GEOMETRY["old_radius_mm"]
        mz = extents[2] - OLD_GEOMETRY["old_z_outer_mm"]
        new = (
            R_PCB + mx,
            R_PCB + my,
            CENTRE_SPAN / 2.0 + HEX_CIRCUMRADIUS + mz,
        )
        ratio = math.prod(new) / math.prod(extents)
        out[band] = {
            "current_grid_extents_mm": extents,
            "new_extents_with_same_margins_mm": new,
            "cell_ratio": ratio,
            "estimated_cells": cells * ratio,
        }
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ordered_tone, reciprocal_tone = readings_per_tone()
    meshes = mesh_scale()

    # Scaling of the fast synthetic field generator. This only scales the
    # measured local calculation; it does not establish that the 2048-node
    # allocation fits on this 8 GB machine.
    synthetic = {}
    for name, data in CURRENT_SWEEP.items():
        factor = (NODES / data["nodes"]) ** 2
        synthetic[name] = {
            "current_nodes": data["nodes"],
            "current_seconds": data["seconds"],
            "node_squared_factor": factor,
            "estimated_seconds": data["seconds"] * factor,
            "estimated_reading_count": data["readings"] * factor,
        }

    # Native scaling. The low-band build-minus-solver time is attributed to the
    # operator/mesh setup; all components are scaled with cell count as a first
    # order planning estimate. These are not measured 2048-node runtimes.
    low = {}
    for label, value in (("torso", NATIVE_LOW_TORSO), ("empty", NATIVE_LOW_EMPTY)):
        ratio = meshes["low"]["cell_ratio"]
        low[label] = {
            "estimated_cells": meshes["low"]["estimated_cells"],
            "estimated_steps": value["steps"],
            "estimated_solve_s": value["solver_s"] * ratio,
            "estimated_total_s": value["total_s"] * ratio,
            "estimate_note": "solver and operator times scaled with cell count",
        }
    low_pair_s = low["torso"]["estimated_total_s"] + low["empty"]["estimated_total_s"]
    high_ratio = meshes["high"]["cell_ratio"]
    high_step_s = NATIVE_HIGH_INVALID["solver_s"] / NATIVE_HIGH_INVALID["steps"]
    high_build_s = NATIVE_HIGH_INVALID["total_s"] - NATIVE_HIGH_INVALID["solver_s"]
    high_min_steps = 3 * 496
    high_torso_min_s = (
        high_build_s * high_ratio + high_step_s * high_ratio * high_min_steps
    )

    tones = {}
    for label, count in (("current_12_tone", 12), ("one_band_81_tone", 81),
                         ("both_bands_162_tone", 162)):
        ordered = ordered_tone * count
        reciprocal = reciprocal_tone * count
        tones[label] = {
            "complex_readings_ordered": ordered,
            "complex_readings_reciprocal_modelled": reciprocal,
            "GB_ordered_complex64": ordered * 8 / 1e9,
            "GB_reciprocal_complex64": reciprocal * 8 / 1e9,
            "GB_three_synthetic_arrays_ordered": ordered * 8 * 3 / 1e9,
            "GB_three_synthetic_arrays_reciprocal": reciprocal * 8 * 3 / 1e9,
        }

    summary = {
        "status": (
            "planning estimate only; 64 x 32 array is not simulated, "
            "reconstructed, fabricated or measured"
        ),
        "geometry": {
            "nodes": NODES,
            "rings": ROWS,
            "nodes_per_ring": N_RING,
            "ports": PORTS,
            "housing_pitch_mm": PITCH,
            "housing_print_clearance_mm": PRINT_CLEAR,
            "row_pitch_mm": ROW_PITCH,
            "ring_front_diameter_mm": 2 * R_FRONT,
            "module_centre_diameter_mm": 2 * R_PCB,
            "outer_housing_diameter_mm": 2 * R_REAR,
            "row_centre_span_mm": CENTRE_SPAN,
            "outer_envelope_height_mm": OUTER_HEIGHT,
            "front_clear_diameter_mm": 2 * R_FRONT,
        },
        "data": {
            "ordered_cross_node_links_per_tone_four_paths": ordered_tone,
            "reciprocal_links_per_tone": reciprocal_tone,
            "tones": tones,
        },
        "fast_synthetic_forward_model": {
            "basis": "current local 12-tone 32 x 8 sweep; N^2 scaling, same code and host",
            "scenes": synthetic,
            "total_three_scene_estimate_s": sum(
                x["estimated_seconds"] for x in synthetic.values()
            ),
        },
        "native_fdtd_estimate": {
            "mesh_estimate": meshes,
            "low_band": low,
            "low_band_torso_plus_empty_s": low_pair_s,
            "low_band_full_H_torso_plus_empty_hours": low_pair_s * NODES / 3600,
            "high_band": {
                "current_timing_run_valid": False,
                "cell_scaled_operator_s": high_build_s * high_ratio,
                "cell_scaled_step_s": high_step_s * high_ratio,
                "minimum_steps_for_full_pulse_plus_decay": high_min_steps,
                "minimum_single_torso_s": high_torso_min_s,
                "minimum_single_torso_hours": high_torso_min_s / 3600,
                "note": "lower-bound planning only; no high-band empty run exists",
            },
            "interpretation": (
                "these are extrapolations from one 32 x 8 column; they are not "
                "measured 64 x 32 FDTD timings or a full-wave accuracy claim"
            ),
        },
        "scan_time": {
            "suites": {
                "current_12_tone": {
                    "channels": 12,
                    "slots": 4 * NODES * 12,
                    "range_s_at_500_to_100_slots_per_s": [
                        4 * NODES * 12 / 500,
                        4 * NODES * 12 / 100,
                    ],
                    "range_min_at_500_to_100_slots_per_s": [
                        4 * NODES * 12 / 500 / 60,
                        4 * NODES * 12 / 100 / 60,
                    ],
                },
                "both_bands_162_tone": {
                    "channels": 162,
                    "slots": 4 * NODES * 162,
                    "range_s_at_500_to_100_slots_per_s": [
                        4 * NODES * 162 / 500,
                        4 * NODES * 162 / 100,
                    ],
                    "range_min_at_500_to_100_slots_per_s": [
                        4 * NODES * 162 / 500 / 60,
                        4 * NODES * 162 / 100 / 60,
                    ],
                },
            },
            "note": "planning slot rate; excludes retunes, calibration, comms and motion",
        },
        "render_estimate": {
            "body_height_mm": 1800.0,
            "body_width_mm": 600.0,
            "body_depth_mm": 360.0,
            "voxels_at_10mm_ellipsoid": 303537,
            "voxels_at_5mm_ellipsoid": 2442165,
            "full_generator_modules": NODES,
            "full_generator_bodies_at_27_per_module": NODES * 27,
            "illustrative_blender_render": {
                "image": "renders/sawaiz_fullbody_64x32_concept.png",
                "raw_image_pixels": [1600, 2000],
                "labelled_poster_pixels": [1600, 2624],
                "samples": 64,
                "device": "Apple M3 Metal GPU, Cycles",
                "node_objects": NODES,
                "visible_in_cutaway": 1280,
                "hidden_for_cutaway_only": 768,
                "render_internal_s": 57.153,
                "wall_s": 60,
                "note": (
                    "This is a stylised visualisation of an array and mannequin, "
                    "not a reconstructed scan. The 57-60 s timing covers Blender "
                    "rendering only, not electromagnetic simulation or inversion."
                ),
            },
            "note": (
                "displaying a reconstructed ~0.3M-voxel volume is cheap; "
                "producing it is the hard part. A simplified illustrative "
                "Blender render is generated separately and labelled as a concept."
            ),
        },
    }

    # Cross-check arithmetic used in the note.
    assert summary["geometry"]["nodes"] == 2048
    assert abs(summary["geometry"]["module_centre_diameter_mm"] - 1345.213) < 0.01
    assert abs(summary["geometry"]["outer_envelope_height_mm"] - 1803.296) < 0.01
    assert summary["native_fdtd_estimate"]["low_band_full_H_torso_plus_empty_hours"] > 1000
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")

    # Technical plan/elevation drawing.
    fig, (plan, elev) = plt.subplots(1, 2, figsize=(11.5, 6.8))
    fig.patch.set_facecolor("#071423")
    for ax in (plan, elev):
        ax.set_facecolor("#071423")
        ax.tick_params(colors="#abc3d9")
        for spine in ax.spines.values():
            spine.set_color("#2b4660")
    # Plan view: 64 modules in one row.
    for k in range(N_RING):
        a = 2 * math.pi * k / N_RING
        x, y = R_PCB * math.cos(a), R_PCB * math.sin(a)
        plan.add_patch(Circle((x, y), 31.0, facecolor="#153d46", edgecolor="#63e6db", lw=0.9))
    plan.add_patch(Circle((0, 0), R_FRONT, fill=False, ls=":", lw=1.2, color="#ffc96b"))
    plan.add_patch(Circle((0, 0), 330, fill=False, ls="--", lw=1.0, color="#529fd6"))
    plan.add_patch(Circle((0, 0), 160, facecolor="#1f2d3d", edgecolor="#b58a6a", lw=1.2))
    plan.set_xlim(-760, 760); plan.set_ylim(-760, 760); plan.set_aspect("equal")
    plan.set_title("Plan: 64 nodes per ring", color="white", weight="bold")
    plan.set_xlabel("x (mm)", color="#abc3d9"); plan.set_ylabel("y (mm)", color="#abc3d9")
    plan.set_xticks([-600, -300, 0, 300, 600]); plan.set_yticks([-600, -300, 0, 300, 600])
    plan.annotate("", xy=(-R_PCB, 0), xytext=(R_PCB, 0),
                  arrowprops=dict(arrowstyle="<->", color="#e8f5ff", lw=1.2))
    plan.text(0, 55, "module-centre Ø 1345 mm", ha="center", color="#e8f5ff", fontsize=9)
    # Elevation: nodes and a schematic body.
    for row in range(ROWS):
        z = (row - (ROWS - 1) / 2) * ROW_PITCH
        for side in (-1, 1):
            elev.add_patch(Rectangle((side * R_PCB - 30, z - 30), 60, 60,
                                     facecolor="#153d46", edgecolor="#63e6db", lw=0.5))
    elev.add_patch(plt.Polygon([(-300, -900), (300, -900), (300, 900), (-300, 900)],
                               closed=True, fill=False, ls="--", lw=1, color="#529fd6"))
    elev.plot([0, 0], [-900, 900], color="#529fd6", lw=0.8, ls=":")
    elev.set_xlim(-760, 760); elev.set_ylim(-980, 980)
    elev.set_title("Elevation: 32 rows at 55.77 mm pitch", color="white", weight="bold")
    elev.set_xlabel("x (mm)", color="#abc3d9")
    elev.set_xticks([-600, -300, 0, 300, 600])
    elev.set_yticks([-900, -600, -300, 0, 300, 600, 900])
    elev.annotate("", xy=(-660, -902), xytext=(-660, 902),
                  arrowprops=dict(arrowstyle="<->", color="#e8f5ff", lw=1.2))
    elev.text(-710, 0, "1803 mm", rotation=90, va="center", ha="right", color="#e8f5ff", fontsize=9)
    elev.text(0, 0, "1.8 m subject", ha="center", va="center", color="#d9a878", fontsize=11)
    fig.suptitle("SAWAIZ 64 × 32 full-body scale concept  ·  2,048 nodes  ·  planning estimate",
                 color="white", weight="bold", fontsize=15)
    fig.text(.5, .025,
             "Concept only. 64.4 mm pitch; 16.37 mm inward reach; 31 row pitches = 1.729 m. "
             "No 64 × 32 EM or inverse-scattering result exists.", ha="center", color="#abc3d9", fontsize=9)
    fig.tight_layout(rect=[0, .052, 1, .93])
    fig.savefig(RENDER, dpi=170, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(json.dumps({
        "summary": str(OUT / "summary.json"),
        "drawing": str(RENDER),
        "nodes": NODES,
        "diameter_mm": summary["geometry"]["module_centre_diameter_mm"],
        "height_mm": summary["geometry"]["outer_envelope_height_mm"],
        "ordered_links_per_tone_4pol": ordered_tone,
        "fast_torso_12tone_s": synthetic["torso"]["estimated_seconds"],
        "low_FDTD_pair_minutes": low_pair_s / 60,
        "high_FDTD_one_torso_hours": high_torso_min_s / 3600,
    }, indent=2))


if __name__ == "__main__":
    main()
