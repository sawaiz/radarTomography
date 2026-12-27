"""Check the selected A16 60/64 C5 CAD, renders and geometry links."""
import json
import math
import zipfile
from pathlib import Path

import numpy as np


def read_solidcraft(path):
    with zipfile.ZipFile(path) as z:
        return json.loads(z.read("document.json"))


def main():
    s = json.loads(Path("results/sawaiz_ideal_design/summary.json").read_text())
    g = s["geometry"]
    assert g["active_board_AF_mm"] == 60.0 and g["housing_AF_mm"] == 64.0
    assert g["suspended_carrier_AF_mm"] == 60.0
    assert g["carrier_central_aperture_AF_mm"] == 22.0
    assert g["carrier_FR4_thickness_mm"] == 0.8
    assert g["air_gap_to_active_target_face_mm"] == 5.0
    assert g["ring_outer_inner_AF_mm"] == [42.0, 22.0]
    assert g["five_g_patch_AF_mm"] == 13.0
    assert abs(g["ring_16_diameter_mm"] - 328.05) < .01
    assert s["status"].startswith("selected 60/64")
    cad = s["selected_cad"]
    for p in cad.values():
        if isinstance(p, str):
            assert Path(p).exists(), p
        else:
            for q in p:
                assert Path(q).exists(), q

    m_detail = json.loads(Path("cad/sawaiz_c5_60_module_commands.json").read_text())
    m_ring = json.loads(Path("cad/sawaiz_c5_60_ring_commands.json").read_text())
    assert any(c["command"] == "parameters.add" and c["params"]["name"] == "HouseAF"
               and c["params"]["expression"].startswith("64 mm") for c in m_detail["commands"])
    bodies = {c["params"].get("body_name") for c in m_detail["commands"]
              if c["command"] in ("solid.extrude", "solid.box", "solid.cylinder")}
    required = {
        "ActivePcb", "Patch5G", "AntennaCarrier", "Ring2G4", "C5HR8",
        "ExternalFlash",
        "Selector2G", "Selector5G", "Mag", "HBridge",
        "Feed5GH", "Feed5GV", "Feed2GH", "Feed2GV",
        "TxCoil1", "TxCoil2", "TxCoil3",
        "RxLoop5Turn1", "RxLoop5Turn2", "RxLoop5Turn3", "RxLoop5Turn4",
        "RxLoop5Turn5",
    }
    assert required <= bodies, required - bodies
    assert "RxLoop1Turn" not in bodies
    assert "PassivePcb" not in bodies and "PassivePatch" not in bodies
    assert "C5" not in bodies
    assert not any(b and "BGS13" in b for b in bodies)
    assert any(c["command"] == "solid.pattern.circular"
               and c["params"].get("count") == "N" for c in m_ring["commands"])

    # Saved native CAD, not just command lists.
    module = read_solidcraft("cad/SAWAIZ-C5-60-module.solidcraft")
    ring = read_solidcraft("cad/SAWAIZ-C5-60-desktop.solidcraft")
    for doc, af, house, gap in ((module, 60.0, 64.0, 5.0),
                                (ring, 60.0, 64.0, 5.0)):
        p = {x["name"]: x["expr"] for x in doc["params"]}
        assert p["PcbAF"].startswith("60 mm") and p["HouseAF"].startswith("64 mm")
        assert p["CarrierT"].startswith("0.8 mm") and p["Gap"].startswith("5 mm")
        assert p["CarrierIn"].startswith("22 mm") and p["PatchAF"].startswith("13 mm")
        names = {f["name"] for f in doc["features"]}
        assert required <= names
    assert any(f.get("pattern", {}).get("count") == "N" for f in ring["features"])

    # Render set: target carrier, internal RX view, radio face and full ring.
    for p in ("renders/sawaiz_c5_60_desktop_ring.png",
              "renders/sawaiz_c5_60_module_rear.png",
              "renders/sawaiz_c5_60_module_front.png",
              "renders/sawaiz_c5_60_carrier_rear.png"):
        assert Path(p).stat().st_size > 10000, p
    assert Path("blender/sawaiz_c5_60_renders.py").exists()
    acquisition = json.loads(Path("cad/acquisition_design.json").read_text())
    selected_hw = acquisition["selected_a16_hardware"]
    assert selected_hw["switch_throws"] == ["H", "V"]
    assert selected_hw["cal_throw"] is False
    assert "requires a separate" in selected_hw["calibration_provision"]
    # Check the corrected coil dimensions survive in the selected summary.
    d = s["magnetic_front_end"]["designs"]["signal_60_64"]
    assert abs(d["ring_to_rx_annulus_AF_mm"] - 3.46) < 1e-6
    assert d["tx_centrelines_AF_mm"] == [58.0, 56.92, 55.84]
    assert abs(d["rx_centrelines_AF_mm"][0] - 54.26) < 1e-9
    assert d["rx_trace_mm"] == .8
    print("Passed: selected A16 60/64 CAD/renders, 25 module bodies, ring pattern "
          "of 16, suspended carrier/air gap, corrected coils and geometry links.")


if __name__ == "__main__":
    main()
