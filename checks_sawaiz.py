"""Check the SAWAIZ one-ring geometry, planning numbers and generated artefacts."""
import csv
import json
import math
from pathlib import Path

import numpy as np


def main():
    summary = json.loads(Path("results/sawaiz/summary.json").read_text())
    g = summary["geometry"]
    assert g["modules"] == 64 and g["rows"] == 1
    radius = 60.0 / (2 * math.tan(math.pi / 64))
    assert np.isclose(g["ring_radius_mm"], radius, atol=1e-9)
    assert np.isclose(g["ring_diameter_mm"], 2 * radius, atol=1e-9)
    assert np.isclose(g["alternate_row_offset_deg"], 2.8125)
    assert 32.0 < summary["psf"]["horizontal_fwhm_mm"] < 32.3
    assert summary["psf"]["vertical_fwhm_mm"] is None
    assert summary["timing"]["nodes"] == 64
    assert summary["timing"]["one_polarization"]["single_wifi_channel"]["100"] == 0.64
    assert summary["timing"]["two_feeds_both_ends_4_polarizations"]["four_ht20"]["500"] == 2.048
    d = summary["data_budget"]["sawaiz_64bin_4byte"]
    assert d["one_scan_MB"] == 4.128768
    assert abs(d["per_node_Mbit_s_at_10_scans"] - 5.16096) < 1e-9
    assert summary["magnetic"]["magnetometer_axes_one_ring"] == 192
    assert summary["magnetic"]["all_nodes_continuous_coil_current_A_at_100mA"] == 6.4
    rows = list(csv.DictReader(
        Path("docs/manufacturing/sawaiz-estimated-costs-2026-12-27.csv").open()))
    per_node = sum(float(r["USD_per_node"]) for r in rows if r["Item"] != "Total")
    per_64 = sum(float(r["USD_per_64_nodes"]) for r in rows if r["Item"] != "Total")
    assert abs(per_node - summary["cost"]["usd_per_node"]) < 1e-9
    assert abs(per_64 - summary["cost"]["usd_per_64_nodes"]) < 1e-9
    assert abs(per_64 - 421.632) < 1e-9
    # CAD command files and rendered views.
    detail = json.loads(Path("cad/sawaiz_module_commands.json").read_text())
    ring = json.loads(Path("cad/sawaiz_ring_commands.json").read_text())
    assert any(c["command"] == "solid.pattern.circular" and
               c["params"].get("count") == "N" for c in ring["commands"])
    assert any(c["command"] == "solid.box" and c["params"].get("body_name") == "Mag"
               for c in detail["commands"])
    assert any(c["command"] == "solid.box" and c["params"].get("body_name") == "HBridge"
               for c in detail["commands"])
    assert any(c["command"] == "solid.extrude" and c["params"].get("body_name") == "TxCoil3"
               for c in detail["commands"])
    assert any(c["command"] == "solid.extrude" and c["params"].get("body_name") == "RxLoop5Turn5"
               for c in detail["commands"])
    for p in ("cad/SAWAIZ-ring.solidcraft", "cad/SAWAIZ-module.solidcraft",
              "renders/sawaiz_ring.png", "renders/sawaiz_module_rear.png",
              "renders/sawaiz_module_front.png"):
        assert Path(p).stat().st_size > 1000, p
    print("Passed: SAWAIZ 64x1 geometry, 32.1 mm horizontal PSF, planning timing/data/cost, "
          "magnetometer/bridge/coil CAD bodies and renders.")


if __name__ == "__main__":
    main()
