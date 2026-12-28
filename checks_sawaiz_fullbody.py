"""Validate the 64 x 32 full-body planning estimate and concept figures."""
import json
import math
from pathlib import Path

from PIL import Image


def main():
    s = json.loads(Path("results/fullbody_64x32/summary.json").read_text())
    assert s["status"].startswith("planning estimate only")
    g = s["geometry"]
    assert g["nodes"] == g["nodes_per_ring"] * g["rings"] == 2048
    assert g["ports"] == 4096
    assert g["housing_pitch_mm"] == 64.4 and g["housing_print_clearance_mm"] == 0.4
    assert g["rings"] == 32 and g["nodes_per_ring"] == 64
    assert abs(g["module_centre_diameter_mm"] - 1345.213) < 0.01
    assert abs(g["outer_housing_diameter_mm"] - 1372.413) < 0.01
    assert abs(g["front_clear_diameter_mm"] - 1312.473) < 0.01
    assert abs(g["row_pitch_mm"] - 55.772) < 0.001
    assert abs(g["outer_envelope_height_mm"] - 1803.296) < 0.01
    assert g["row_centre_span_mm"] < g["outer_envelope_height_mm"]

    # Four H/V path combinations per ordered node pair. The reciprocal model
    # stores the conjugate-symmetric half.
    n = g["nodes"]
    assert s["data"]["ordered_cross_node_links_per_tone_four_paths"] == 4 * n * (n - 1)
    assert s["data"]["reciprocal_links_per_tone"] == 2 * n * (n - 1)
    for key, tones in (("current_12_tone", 12), ("one_band_81_tone", 81),
                       ("both_bands_162_tone", 162)):
        row = s["data"]["tones"][key]
        assert row["complex_readings_ordered"] == tones * 4 * n * (n - 1)
        assert row["complex_readings_reciprocal_modelled"] == tones * 2 * n * (n - 1)
        assert abs(row["GB_ordered_complex64"] - tones * 4 * n * (n - 1) * 8 / 1e9) < 1e-9

    fast = s["fast_synthetic_forward_model"]
    assert fast["scenes"]["torso"]["estimated_seconds"] > 57
    assert fast["scenes"]["torso"]["node_squared_factor"] == 64
    for scene in ("torso", "arm32", "arm16"):
        row = fast["scenes"][scene]
        assert math.isclose(row["estimated_seconds"],
                            row["current_seconds"] * row["node_squared_factor"])

    native = s["native_fdtd_estimate"]
    assert native["high_band"]["current_timing_run_valid"] is False
    assert native["mesh_estimate"]["low"]["cell_ratio"] > 8
    assert native["mesh_estimate"]["high"]["cell_ratio"] > 10
    assert native["low_band_full_H_torso_plus_empty_hours"] > 1200
    assert native["high_band"]["minimum_single_torso_hours"] > 2.9
    assert "not measured 64 x 32 FDTD" in native["interpretation"]

    scan = s["scan_time"]
    short = scan["suites"]["current_12_tone"]
    long = scan["suites"]["both_bands_162_tone"]
    assert short["slots"] == 4 * n * 12
    assert long["slots"] == 4 * n * 162
    assert all(math.isclose(a, b) for a, b in zip(
        short["range_min_at_500_to_100_slots_per_s"], [3.2768, 16.384]))
    assert all(math.isclose(a, b) for a, b in zip(
        long["range_min_at_500_to_100_slots_per_s"], [44.2368, 221.184]))

    render = s["render_estimate"]
    assert render["full_generator_modules"] == n
    assert render["full_generator_bodies_at_27_per_module"] == 27 * n
    assert render["voxels_at_10mm_ellipsoid"] == 303537
    assert render["voxels_at_5mm_ellipsoid"] == 2442165
    shot = render["illustrative_blender_render"]
    assert shot["image"] == "renders/sawaiz_fullbody_64x32_concept.png"
    assert shot["node_objects"] == n
    assert shot["visible_in_cutaway"] + shot["hidden_for_cutaway_only"] == n
    assert shot["render_internal_s"] > 50 and shot["wall_s"] >= 60

    for path, size in (
        ("renders/sawaiz_fullbody_64x32_geometry.png", None),
        ("renders/sawaiz_fullbody_64x32_concept.png", (1600, 2624)),
    ):
        image = Image.open(path)
        assert image.width >= 1500, path
        if size:
            assert image.size == size, path
    assert Path("sawaiz_fullbody_estimate.py").exists()
    assert Path("blender/sawaiz_fullbody_renders.py").exists()
    assert Path("blender/caption_fullbody.py").exists()
    print(
        "Passed: 64 x 32 full-body geometry, 2,048-node link/data scaling, "
        "synthetic and FDTD estimates, render timing and concept figures."
    )


if __name__ == "__main__":
    main()
