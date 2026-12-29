"""Check the A16 60/64 C5 CAD, its current working revision and outputs.

The committed scalar summary (`results/sawaiz_ideal_design/summary.json`) is
the selected 328.05 mm single-ring baseline. The newer CAD in the working tree
adds the second passive 2.4 GHz ring and PETG housing and moves to a
non-overlapping 362.84 mm module-centre diameter. Both are checked explicitly:
this script must not silently conflate the two revisions.
"""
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
        "PassiveCarrier", "PassiveRing2G4",
        "TopRadiatorShell", "BottomElectronicsCover",
        "Selector2G", "Selector5G",
        "Feed5GH", "Feed5GV", "Feed2GH", "Feed2GV",
    }
    assert required <= bodies, required - bodies
    forbidden = ("TxCoil", "RxLoop", "Mag", "HBridge", "Accelerometer")
    assert not any(b and b.startswith(forbidden) for b in bodies)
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
        assert p["CarrierT"].startswith("0.8 mm") and p["Gap1"].startswith("5.0 mm")
        assert p["Gap2"].startswith("8.1 mm") and p["PassiveT"].startswith("0.8 mm")
        assert p["PitchH"].startswith("64.4 mm")
        assert p["InwardReach"].startswith("16.37 mm")
        assert p["CarrierIn"].startswith("22 mm") and p["PatchAF"].startswith("13 mm")
        names = {f["name"] for f in doc["features"]}
        assert required <= names
    assert any(f.get("pattern", {}).get("count") == "N" for f in ring["features"])

    # The second passive ring puts the active-board radius beyond the first
    # housing contact. Current working diameter: 362.844 mm at 16 nodes.
    r_front = 64.4 / (2.0 * math.sin(math.pi / 16.0))
    assert abs(2.0 * r_front - 330.104) < 0.01  # front-face diameter
    assert abs(2.0 * (r_front + 16.37) - 362.844) < 0.01
    assert abs(64.4 * math.sqrt(3.0) / 2.0 - 55.772) < 0.001
    assert abs(7.0 * 55.772 + 2.0 * 64.0 / math.sqrt(3.0) - 464.305) < 0.01

    # 16 x 8 stacked CAD: two half-slot-shifted 16-node rings, 4 rows each.
    stack = read_solidcraft("cad/SAWAIZ-C5-60-stack8.solidcraft")
    for doc in (module, ring, stack):
        assert not any(f["name"].startswith(forbidden) for f in doc["features"])
    names = {f["name"] for f in stack["features"]}
    assert {"EvenRing", "OddRing", "EvenRows", "OddRows"} <= names
    patterns = {f["name"]: f["pattern"] for f in stack["features"] if "pattern" in f}
    assert patterns["EvenRing"]["count"] == "N"
    assert patterns["OddRing"]["count"] == "N"
    assert patterns["EvenRows"]["count1"] == "4"
    assert patterns["OddRows"]["count1"] == "4"
    assert patterns["EvenRows"]["spacing1"] == "2 * RowPitch"
    assert 16 * 4 * 2 == 128

    # Two-piece printable PETG housing, exported as STL for the print bed.
    for part in ("TopRadiatorShell", "BottomElectronicsCover"):
        doc = read_solidcraft(f"cad/print/{part}.solidcraft")
        part_names = {f["name"] for f in doc["features"]}
        assert part in part_names
        assert Path(f"cad/print/{part}.solidcraft").exists()
        assert Path(f"cad/print/{part}.stl").stat().st_size > 1_000_000
        commands = json.loads(Path(f"cad/print/{part}_commands.json").read_text())
        assert commands

    # Concept PCB: intentionally incomplete. Presence and known DRC state are
    # checked so it cannot be mistaken for a fabrication-ready board.
    assert Path("cad/SAWAIZ-C5-60-HR8.kicad_pcb").stat().st_size > 50_000
    assert Path("cad/SAWAIZ-C5-60-HR8.svg").stat().st_size > 50_000
    pcb_source = Path("cad/sawaiz_c5_60_hr8_pcb.py").read_text()
    assert "NOT a fabrication release" in " ".join(pcb_source.split())
    drc = json.loads(Path("cad/sawaiz-c5-60-hr8-drc.json").read_text())
    pcb = Path("cad/SAWAIZ-C5-60-HR8.kicad_pcb").read_text()
    assert not any(s in pcb for s in ("MMC5983", "DRV8837", "TC118S", "COILS", '"U3"', '"U4"'))
    for part in ("U1", "U2", "U5", "U6", "J1"):
        assert f'(property "Reference" "{part}"' in pcb
    assert len(drc["violations"]) == 32
    assert len(drc["unconnected_items"]) == 18
    assert drc["schematic_parity"] == []

    # Render set: target carrier, bare carrier rear, radio face and full ring.
    for p in ("renders/sawaiz_c5_60_desktop_ring.png",
              "renders/sawaiz_c5_60_module_rear.png",
              "renders/sawaiz_c5_60_module_front.png",
              "renders/sawaiz_c5_60_carrier_rear.png"):
        assert Path(p).stat().st_size > 10000, p
    assert Path("blender/sawaiz_c5_60_renders.py").exists()
    for p in ("renders/sawaiz_c5_60_hr8_pcb_front.png",
              "renders/sawaiz_c5_60_hr8_pcb_back.png"):
        assert Path(p).stat().st_size > 10_000, p
    acquisition = json.loads(Path("cad/acquisition_design.json").read_text())
    selected_hw = acquisition["selected_a16_hardware"]
    assert selected_hw["switch_throws"] == ["H", "V"]
    assert selected_hw["cal_throw"] is False
    assert "requires a separate" in selected_hw["calibration_provision"]
    # Preserve historical A16 study data independently of the RF-only A20 CAD.
    d = s["magnetic_front_end"]["designs"]["signal_60_64"]
    assert abs(d["ring_to_rx_annulus_AF_mm"] - 3.46) < 1e-6
    assert d["tx_centrelines_AF_mm"] == [58.0, 56.92, 55.84]
    assert abs(d["rx_centrelines_AF_mm"][0] - 54.26) < 1e-9
    assert d["rx_trace_mm"] == .8
    print(
        "Passed: A16 60/64 baseline summary, current working CAD with second "
        "passive ring and PETG housing, 362.844 mm working diameter, 16 x 8 "
        "stacked CAD, concept-PCB DRC qualification, renders, A20 RF-only checks and links."
    )


if __name__ == "__main__":
    main()
