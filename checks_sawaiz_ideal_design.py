"""Validate the A16 equation-first C5 unit-cell study and its artefacts."""
import json
from pathlib import Path

import numpy as np


def main():
    s = json.loads(Path("results/sawaiz_ideal_design/summary.json").read_text())
    oe = json.loads(Path("results/sawaiz_ideal_design/openems_validation.json").read_text())
    assert s["status"].startswith("selected 60/64")
    for p in s["selected_cad"].values():
        if isinstance(p, str):
            assert Path(p).exists(), p
        else:
            for q in p:
                assert Path(q).exists(), q
    rec = s["recommendation"]
    assert rec["c5_only"] and rec["nodes"] == 16 and rec["required_layers_active"] == 4
    assert rec["selected_for_signal"] == "60 mm board / 64 mm housing"
    assert rec["compact_fallback"] == "56 mm board / 60 mm housing"
    assert rec["required_suspended_carrier"].startswith("0.8 mm FR4")
    assert "BGS12WN6" in rec["switches"] and "no CAL throw" in rec["switches"]

    g = s["geometry"]
    assert [g["ring_outer_inner_AF_mm"]] == [[42.0, 22.0]]
    assert g["five_g_patch_AF_mm"] == 13.0
    assert g["carrier_FR4_thickness_mm"] == 0.8
    assert g["air_gap_to_active_target_face_mm"] == 5.0
    assert g["carrier_central_aperture_AF_mm"] == 22.0
    assert g["housing_AF_mm"] == 64.0 and g["active_board_AF_mm"] == 60.0
    assert abs(g["ring_16_diameter_mm"] - 328.05) < .02
    assert g["ring_feeds_xy_mm"] == {"H": [16.0, 0.0], "V": [0.0, 16.0]}

    m = s["ring_modes"]
    f = m["ring_frequencies_GHz"]
    assert 1.30 < f[0] < 1.33 and 2.57 < f[2] < 2.62
    assert [p["azimuthal_n"] for p in m["feed_coupling"][:2]] == [[1, 1], [2, 2]]
    assert m["feed_coupling"][0]["rank"] == 2 and m["feed_coupling"][0]["condition"] < 1.05
    assert m["feed_coupling"][1]["rank"] == 1 and m["feed_coupling"][1]["condition"] > 50
    assert 1.22 < m["required_eps_eff_for_2.44GHz"] < 1.26

    st = s["suspended_stack"]
    assert 1.19 < st["quasistatic_eps_t0p8_gap5"] < 1.22
    assert 2.45 < st["openems_t0p8_gap5_resonance_GHz"] < 2.47
    assert 31.5 < st["openems_t0p8_gap5_Q"] < 33.0

    b = s["bandwidth"]
    assert b["2g4"]["single_-10dB_edges_GHz"][0][0] > 2.40
    assert b["2g4"]["single_-10dB_edges_GHz"][-1][1] < 2.48
    assert b["2g4"]["two_pole"]["coverage_fraction_below_m10dB"] == 1.0
    assert b["2g4"]["two_pole"]["worst_in_band_dB"] < -10.2
    assert 8.0 < b["2g4"]["two_pole"]["equivalent_parallel_plate_gap_mm"] < 8.2
    assert 5.72 < b["5g8"]["single_-10dB_edges_GHz"][0][0] < 5.74
    assert 5.86 < b["5g8"]["single_-10dB_edges_GHz"][0][1] < 5.88
    assert b["5g8"]["two_pole"]["worst_in_band_dB"] < -12
    assert 2.8 < b["5g8"]["two_pole"]["equivalent_parallel_plate_gap_mm"] < 3.1
    assert 5.78 < s["five_g_patch"]["scalar_frequency_GHz"] < 5.80

    mag = s["magnetic_front_end"]
    cur = mag["baseline"]
    assert cur["tx_trace_mm"] == 0.4 and cur["rx_trace_mm"] == 0.4  # CAD bands, not 0.8 mm
    d60 = mag["designs"]["signal_60_64"]
    d56 = mag["designs"]["compact_56_60"]
    assert d60["tx_trace_mm"] == .38 and d60["rx_trace_mm"] == .8
    assert d56["tx_trace_mm"] == .38 and d56["rx_trace_mm"] == .4
    assert 1.34 < d60["fom_ratio_vs_current"] < 1.41
    assert 1.25 < d60["power_fom_ratio_vs_current"] < 1.32
    assert .90 < d60["preamp_limited_tx_rx_product_ratio_vs_current"] < .95
    assert .93 < d56["fom_ratio_vs_current"] < 1.00
    assert .90 < d60["tx_B_per_A_at_target_T"] / cur["tx_B_per_A_at_target_T"] < .96
    assert .98 < d60["rx_turn_area_m2"] / cur["rx_turn_area_m2"] < 1.02
    assert abs(d60["ring_to_rx_annulus_AF_mm"] - 3.46) < 1e-6
    assert d60["tx_centrelines_AF_mm"] == [58.0, 56.92, 55.84]
    assert abs(d60["rx_centrelines_AF_mm"][0] - 54.26) < 1e-9
    assert abs(d60["rx_centrelines_AF_mm"][-1] - 46.26) < 1e-9
    trade = {r["rx_trace_mm"]: r for r in mag["rx_trace_trade_at_60_64"]}
    assert trade[.18]["rx_R_ohm"] > 4 * trade[.8]["rx_R_ohm"]
    assert trade[.18]["coil_noise_fom_ratio_vs_current"] < 0.8
    assert trade[.8]["coil_noise_fom_ratio_vs_current"] > 1.32
    assert trade[.18]["preamp_limited_signal_ratio_vs_current"] > trade[.8]["preamp_limited_signal_ratio_vs_current"]

    cost = s["cost_planning"]
    assert cost["compact_56_60_usd"][0] < cost["compact_56_60_usd"][1]
    assert cost["signal_60_64_usd"][1] > cost["compact_56_60_usd"][1]
    assert abs(cost["signal_60_64_usd"][0] - 130.58) < .03
    assert abs(cost["signal_60_64_usd"][1] - 144.65) < .03
    assert "C5HR8" in s["recommendation"]["mcu"]
    assert "GD25Q128ESIG" in s["recommendation"]["external_flash"]
    hr8 = cost["signal_60_64_hr8_memory_options_usd"]
    assert set(hr8) == {"GD25Q64ESIG_8MB", "GD25Q128ESIG_16MB", "W25Q256JVFIQ_32MB"}
    assert hr8["GD25Q64ESIG_8MB"][0] < hr8["GD25Q128ESIG_16MB"][0] < hr8["W25Q256JVFIQ_32MB"][0]
    assert abs(cost["selected_hr8_16mb_usd"][0] - 148.07) < .03
    assert abs(cost["selected_hr8_16mb_usd"][1] - 164.06) < .03

    assert oe["ring_validation"]["parallel_resonance_GHz"] == st["openems_t0p8_gap5_resonance_GHz"]
    assert abs(oe["ring_validation"]["Q_fit"] - st["openems_t0p8_gap5_Q"]) < 1e-9
    assert -53.0 < oe["ring_validation"]["H_to_V_probe_coupling_at_2p44GHz_dB"] < -52.0
    assert 5.10 < oe["patch_validation"]["meshes"]["1.0mm"]["parallel_resonance_GHz"] < 5.20
    assert 5.48 < oe["patch_validation"]["meshes"]["0.5mm"]["parallel_resonance_GHz"] < 5.55
    curves = np.load("results/sawaiz_ideal_design/openems_curves.npz")
    for key in ("ring_t08_gap5_S11", "ring_t08_gap5_Z", "patch13_mesh05_S11"):
        assert key in curves and np.isfinite(curves[key]).all()
    for key, lo, hi in (("ring_t08_gap5", 2.15e9, 2.75e9),
                        ("ring_t16_gap5", 2.15e9, 2.75e9),
                        ("patch13_mesh1", 5.0e9, 6.2e9),
                        ("patch13_mesh05", 5.0e9, 6.2e9)):
        assert key + "_f_Hz" in curves
        assert abs(curves[key + "_f_Hz"][0] - lo) < 1 and abs(curves[key + "_f_Hz"][-1] - hi) < 1
    assert "ring_grounded42_f_Hz" in curves  # exploratory record, not used as broadside evidence
    assert oe["processed_curves"]["runs"][:4] == [
        "ring_t16_gap5", "ring_t08_gap5", "patch13_mesh1", "patch13_mesh05"]
    assert oe["figures"]["ring"]["file"] == "renders/openems_ring_validation.png"
    assert oe["figures"]["patch"]["file"] == "renders/openems_patch_mesh.png"
    assert (oe["patch_validation"]["meshes"]["1.0mm"]["R_resonance_ohm"]
            < oe["patch_validation"]["meshes"]["0.5mm"]["R_resonance_ohm"])

    fig = Path(s["figure"])
    assert fig.exists() and fig.stat().st_size > 100000
    for path in ("renders/openems_ring_validation.png", "renders/openems_patch_mesh.png"):
        image = Path(path)
        assert image.exists() and image.stat().st_size > 100000
    assert Path("docs/hex64/A16-ideal-c5-unit.md").exists()
    assert Path("openems_validation_figures.py").exists()
    assert Path("em/hex60/antenna_sim.py").exists()
    print("Passed: C5-only A16 unit, n=1/n=2 feed rank, 5 mm air-ring validation, "
          "single/two-pole bandwidths, coil SNR/power/size trade, cost and figure.")


if __name__ == "__main__":
    main()
