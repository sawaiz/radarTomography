"""Validate the SAWAIZ 60 mm reference-tile study outputs."""
import json
from pathlib import Path


def main():
    summary = json.loads(Path("results/sawaiz_60mm_study/summary.json").read_text())
    assert summary["reference_geometry"]["board_across_flats_mm"] == 60
    assert summary["reference_geometry"]["ring24_outer_inner_af_mm"] == [42.0, 22.0]
    assert summary["reference_geometry"]["g5_patch_af_mm"] == 14.0
    cg = summary["coil_geometry"]
    assert cg["tx"]["turns"] == 3 and cg["tx"]["outer_clearance_to_board_mm"] == 0.905
    assert cg["rx"]["turns"] == 5 and cg["rx"]["outer_clearance_to_board_mm"] == 1.955
    assert cg["radial_gap_af_mm"] == 0.64 and cg["radial_overlap_af_mm"] == 0.0
    assert cg["tx"]["turn_centrelines_af_mm"] == [58.0, 57.46, 56.92]
    assert cg["rx"]["turn_centrelines_af_mm"] == [56.0, 55.68, 55.36, 55.04, 54.72]
    assert 1.18 < cg["tx_mean_area_gain_vs_current"] < 1.23
    assert 1.45 < cg["rx_mean_area_gain_vs_current"] < 1.55
    modes = summary["ring_mode_check"]["ring42_22_mode_centre_frequencies_ghz"]
    assert 1.25 < modes[0] < 1.40
    assert 2.50 < modes[2] < 2.70
    assert 45.0 < summary["ring_mode_check"]["n2_tuned_outer_for_inner22_at_2p44GHz_mm"] < 47.0
    assert 5.2 < summary["five_g_patch_resonance_on_current_stack_ghz"]["14.0"] / 1000 < 5.5
    assert 5.6 < summary["five_g_patch_resonance_on_current_stack_ghz"]["13.0"] / 1000 < 5.9
    assert 1050 < summary["board_and_housing"]["component_annulus_between_ring42_and_rx_inner_mm2"] < 1065
    cost = summary["cost_planning"]
    assert 126.4 < cost["reference_ring16_usd"][0] < 126.8
    assert 140.4 < cost["reference_ring16_usd"][1] < 140.9
    assert 129.9 < cost["ring16_without_switch_price_delta_usd"][0] < 130.3
    assert 135.3 < cost["ring16_without_switch_price_delta_usd"][1] < 135.8
    assert Path("docs/hex64/SAWAIZ_60mm.pdf").stat().st_size > 10000
    print("Passed: reference 60 mm tile geometry/coil clearances, ring modes, patch resonances, "
          "board/component area and cost planning.")


if __name__ == "__main__":
    main()
