"""Check the SAWAIZ C5 16-node desktop geometry, planning data and artefacts."""
import json
import math
from pathlib import Path


def main():
    summary = json.loads(Path("results/sawaiz_c5/summary.json").read_text())
    g = summary["geometry"]
    assert g["modules"] == 16 and g["rows"] == 1
    radius = 60.0 / (2 * math.sin(math.pi / 16))
    assert abs(g["ring_radius_mm"] - radius) < 1e-9
    assert abs(g["ring_diameter_mm"] - 2 * radius) < 1e-9
    assert abs(g["ring_diameter_mm"] - 307.5498537) < 1e-6
    assert 32.9 < summary["psf"]["2g4"]["horizontal_fwhm_mm"] < 33.2
    assert 13.7 < summary["psf"]["5g8"]["horizontal_fwhm_mm"] < 14.1
    assert summary["psf"]["vertical_fwhm_mm"] is None
    assert summary["rf"]["rf_ports"] == {"ANT_2G_pin": 42, "ANT_5G_pin": 48}
    assert 12.8 < summary["rf"]["five_g_patch"]["width_across_flats_mm"] < 13.1
    assert "two orthogonal" in summary["rf"]["five_g_patch"]["polarizations"]
    assert "two BGS13SN8" in summary["rf"]["switches"]
    assert summary["timing"]["nodes"] == 16
    assert abs(summary["timing"]["one_polarization"]["single_wifi_channel"]["500"] - 0.032) < 1e-12
    d = summary["data_budget"]["sawaiz_64bin_4byte"]
    assert abs(d["one_scan_MB"] - 0.24576) < 1e-12
    assert abs(d["per_node_Mbit_s_at_10_scans"] - 1.2288) < 1e-9
    assert summary["magnetic"]["magnetometer_axes"] == 48
    assert summary["magnetic"]["all_nodes_continuous_coil_current_A_at_100mA"] == 1.6
    assert 130.5 < summary["cost"]["ring16_with_c5"]["thirty_plus"] < 130.7
    assert 135.9 < summary["cost"]["ring16_with_c5"]["ten_plus"] < 136.2
    detail = json.loads(Path("cad/sawaiz_c5_module_commands.json").read_text())
    ring = json.loads(Path("cad/sawaiz_c5_ring_commands.json").read_text())
    assert any(c["command"] == "solid.box" and c["params"].get("body_name") == "C5"
               for c in detail["commands"])
    assert any(c["command"] == "solid.extrude" and c["params"].get("body_name") == "Patch5G"
               for c in detail["commands"])
    assert any(c["command"] == "solid.box" and c["params"].get("body_name") == "Selector5G"
               for c in detail["commands"])
    assert any(c["command"] == "solid.cylinder" and c["params"].get("body_name") == "Feed5GA"
               for c in detail["commands"])
    assert any(c["command"] == "solid.cylinder" and c["params"].get("body_name") == "Feed5GB"
               for c in detail["commands"])
    assert any(c["command"] == "solid.pattern.circular" and
               c["params"].get("count") == "N" for c in ring["commands"])
    for p in ("cad/SAWAIZ-C5-desktop.solidcraft", "cad/SAWAIZ-C5-module.solidcraft",
              "renders/sawaiz_c5_desktop_ring.png", "renders/sawaiz_c5_module_rear.png",
              "renders/sawaiz_c5_module_front.png"):
        assert Path(p).stat().st_size > 1000, p
    print("Passed: C5 16x1 desktop geometry, 5.8 GHz patch placement/size, 2.4/5.8 GHz "
          "horizontal PSFs, timing/data/cost, and CAD/render artefacts.")


if __name__ == "__main__":
    main()
