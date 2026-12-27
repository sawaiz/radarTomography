"""SAWAIZ C5 16-node desktop prototype — selected A16 60/64 geometry.

This is a concept-envelope CAD, not a routed PCB.  It implements the selected
A16 unit cell:

* 60 mm active PCB in a 64 mm two-piece PETG housing, 16-node ring at
  328.05 mm module-centre diameter;
* 5.8 GHz 13 mm hex patch on the target-facing face of the active board;
* 2.4 GHz 42/22 mm hex ring on a **required** 0.8 mm annular carrier held
  5 mm in front of the active target face; the carrier has a 22 mm central
  aperture;
* 3-turn TX on the target-facing carrier face and 5-turn RX on the rear face;
  the corrected radial widths are 0.38 mm TX and 0.8 mm RX, with no projected
  TX/RX overlap;
* ESP32-C5HR8-V1.2 (8 MB in-package PSRAM) plus a 16 MB GD25Q128ESIG
  external QIO flash, two BGS12WN6 SPDT switches, MMC5983MA and H-bridge
  envelopes.
  The SPDTs have no CAL throw; a separate calibration provision is unresolved.

The ring carrier, copper, coil and housing parts are geometric envelopes.
No PCB routing, feed transition, matching, via, current limit, ground cutout
or magnetic calibration is represented.  See A16 for the equation-first
design, openEMS ring check and unresolved full-wave/bench gates.

Run:
  python3 cad/sawaiz_c5_60_desktop.py detail
  python3 cad/sawaiz_c5_60_desktop.py ring
"""
import json
import math
import subprocess
import sys
from pathlib import Path

from hex_solidcraft import CLI, base, prism

N = 16
BASE = [
    'ActivePcb', 'Patch5G', 'AntennaCarrier', 'Ring2G4',
    'FrontHousing', 'RearHousing', 'C5HR8', 'ExternalFlash',
    'Selector2G', 'Selector5G',
    'USBC', 'Mag', 'HBridge',
    'Feed5GH', 'Feed5GV', 'Feed2GH', 'Feed2GV',
    'TxCoil1', 'TxCoil2', 'TxCoil3',
    'RxLoop5Turn1', 'RxLoop5Turn2', 'RxLoop5Turn3', 'RxLoop5Turn4',
    'RxLoop5Turn5',
]

# Across-flats centrelines.  The radial copper width / gap convention is
# documented in A16 section 5.1; a radial width w spans +/-w AF.
TX_CENTRES = [58.0, 56.92, 55.84]
RX_CENTRES = [54.26, 52.26, 50.26, 48.26, 46.26]
TX_TRACE = 0.38
RX_TRACE = 0.8


def hex_points_at(af, cx=0.0, cz=0.0):
    """Six points for a hexagon in the XZ plane, optionally offset in x/z."""
    rc = af / math.sqrt(3.0)
    pts = [(af / 2, rc / 2), (0, rc), (-af / 2, rc / 2),
           (-af / 2, -rc / 2), (0, -rc), (af / 2, -rc / 2)]
    return [[str(x + cx), str(z + cz)] for x, z in pts]


def ring_prism(c, name, outer_af, inner_af, y_expr, thickness='Copper',
               cx=0.0, cz=0.0):
    """Thin hexagonal copper envelope on an XZ face."""
    c.append({"command": "sketch.create",
              "params": {"plane": "XZ", "offset": y_expr, "name": name + "Sketch"}})
    c.append({"command": "sketch.line",
              "params": {"points": hex_points_at(outer_af, cx, cz), "closed": True}})
    c.append({"command": "sketch.line",
              "params": {"points": hex_points_at(inner_af, cx, cz), "closed": True}})
    c.append({"command": "sketch.finish", "params": {}})
    c.append({"command": "solid.extrude",
              "params": {"distance": thickness, "operation": "new",
                         "name": name, "body_name": name}})


def module_commands():
    c = []
    for n, e in [
        ('Radius', '64 mm / (2 * sin(180 deg / 16))'),
        ('Pitch', '64 mm'),
        ('N', '16'), ('Rows', '1'),
        ('PcbAF', '60 mm'), ('PcbT', '1.6 mm'),
        ('HouseAF', '64 mm'), ('HouseIn', '60 mm'),
        ('Gap', '5 mm'), ('CarrierT', '0.8 mm'), ('CarrierIn', '22 mm'),
        ('Copper', '0.035 mm'), ('PatchAF', '13 mm'),
        ('RingAF', '42 mm'), ('RingIn', '22 mm'),
        ('CoilY', 'Radius - Gap - CarrierT'),
        ('FrontWall', '3 mm'), ('RearDepth', '8 mm'),
    ]:
        c.append({"command": "parameters.add",
                  "params": {"name": n, "expression": e,
                             **({"unit": ""} if n in ('N', 'Rows') else {})}})

    # Active board, target-facing 5.8 GHz patch, and suspended ring carrier.
    prism(c, 'ActivePcb', 'PcbAF', 'Radius', 'PcbT')
    prism(c, 'Patch5G', 'PatchAF', 'Radius - Copper', 'Copper')
    prism(c, 'AntennaCarrier', 'PcbAF', 'Radius - Gap - CarrierT',
          'CarrierT', ring='CarrierIn')

    # Two-piece PETG housing: front shell in front of the carrier copper and
    # rear shell around the active board.  The centre is open in this envelope.
    prism(c, 'FrontHousing', 'HouseAF', 'CoilY - Copper - FrontWall',
          'FrontWall', ring='HouseIn')
    prism(c, 'RearHousing', 'HouseAF', 'Radius + PcbT',
          'RearDepth', ring='HouseIn')

    # USB-C receptacle and cable port.
    c.append({"command": "solid.box",
              "params": {"length": 6.5, "width": 8, "height": 10,
                         "center": [-16.5, "Radius + 5.0", -24.0],
                         "operation": "cut", "targets": ["RearHousing"],
                         "name": "USBCableSlot"}})
    c.append({"command": "solid.box",
              "params": {"length": 8.94, "width": 3.3, "height": 9,
                         "center": [0, "Radius + 3.25", -24.0],
                         "operation": "new", "name": "USBC",
                         "body_name": "USBC"}})

    # C5HR8, external 16 MB QIO flash, two identical BGS12WN6 SPDT switches,
    # magnetometer and H-bridge on the outward radio face.  The switches have
    # no CAL throw.
    c.append({"command": "solid.box",
              "params": {"length": 6, "width": 0.9, "height": 6,
                         "center": [22.2, "Radius + 2.05", 0],
                         "operation": "new", "name": "C5HR8",
                         "body_name": "C5HR8"}})
    c.append({"command": "solid.box",
              "params": {"length": 5.3, "width": 0.8, "height": 5.3,
                         "center": [24.0, "Radius + 2.0", -9.5],
                         "operation": "new", "name": "ExternalFlash",
                         "body_name": "ExternalFlash"}})
    c.append({"command": "solid.box",
              "params": {"length": 1.1, "width": 0.5, "height": 1.1,
                         "center": [18.2, "Radius + 1.85", 0],
                         "operation": "new", "name": "Selector2G",
                         "body_name": "Selector2G"}})
    c.append({"command": "solid.box",
              "params": {"length": 1.1, "width": 0.5, "height": 1.1,
                         "center": [18.2, "Radius + 1.85", 8.0],
                         "operation": "new", "name": "Selector5G",
                         "body_name": "Selector5G"}})
    c.append({"command": "solid.box",
              "params": {"length": 3, "width": 1, "height": 3,
                         "center": [0, "Radius + PcbT + 0.5 mm", 24.0],
                         "operation": "new", "name": "Mag", "body_name": "Mag"}})
    c.append({"command": "solid.box",
              "params": {"length": 4.9, "width": 1.55, "height": 3.9,
                         "center": [-20.0, "Radius + PcbT + 0.775 mm", 0],
                         "operation": "new", "name": "HBridge",
                         "body_name": "HBridge"}})

    # Concept feed posts.  5 GHz feeds pass from F.Cu through the 1.6 mm
    # active board to B.Cu patch; 2 GHz ring feeds cross the 5.8 mm gap/carrier.
    c.append({"command": "solid.cylinder",
              "params": {"radius": 0.25, "height": "PcbT",
                         "base": [3.0, "Radius + PcbT", 0],
                         "axis": [0, -1, 0], "operation": "new",
                         "name": "Feed5GH", "body_name": "Feed5GH"}})
    c.append({"command": "solid.cylinder",
              "params": {"radius": 0.25, "height": "PcbT",
                         "base": [0, "Radius + PcbT", 3.0],
                         "axis": [0, -1, 0], "operation": "new",
                         "name": "Feed5GV", "body_name": "Feed5GV"}})
    c.append({"command": "solid.cylinder",
              "params": {"radius": 0.35, "height": "Gap + CarrierT + Copper",
                         "base": [16.0, "Radius", 0],
                         "axis": [0, -1, 0], "operation": "new",
                         "name": "Feed2GH", "body_name": "Feed2GH"}})
    c.append({"command": "solid.cylinder",
              "params": {"radius": 0.35, "height": "Gap + CarrierT + Copper",
                         "base": [0, "Radius", 16.0],
                         "axis": [0, -1, 0], "operation": "new",
                         "name": "Feed2GV", "body_name": "Feed2GV"}})

    # 2.4 GHz ring on the target-facing carrier face.  Carrier hole and ring
    # inner edge are both 22 mm AF.
    ring_prism(c, 'Ring2G4', 42.0, 22.0, 'CoilY - Copper')

    # 3-turn TX on the target-facing carrier face.
    for i, centre in enumerate(TX_CENTRES, 1):
        ring_prism(c, 'TxCoil%d' % i, centre + TX_TRACE, centre - TX_TRACE,
                   'CoilY - Copper')
    # 5-turn RX on the rear carrier face.  The copper is drawn on the active
    # side of the carrier, at the plane measured 5.0 mm from the target face.
    for i, centre in enumerate(RX_CENTRES, 1):
        ring_prism(c, 'RxLoop5Turn%d' % i, centre + RX_TRACE,
                   centre - RX_TRACE, 'CoilY + CarrierT')
    return c


def build_ring():
    c = module_commands()
    c.append({"command": "solid.pattern.circular",
              "params": {"bodies": BASE, "axis": "Z", "count": "N",
                         "name": "SAWAIZRing"}})
    return {"commands": c}


def detail():
    """Single module plus the USB-C cable (no ring pattern)."""
    c = module_commands()
    pts = [(-4.5, 3.25, -24.0), (-10.0, 3.25, -24.0), (-18.0, 3.5, -24.0),
           (-28.0, 5.0, -25.0), (-42.0, 6.0, -26.0), (-60.0, 7.0, -28.0)]
    for i, (a, b) in enumerate(zip(pts, pts[1:]), 1):
        dx, dy, dz = (b[j] - a[j] for j in range(3))
        length = math.sqrt(dx * dx + dy * dy + dz * dz)
        c.append({"command": "solid.cylinder",
                  "params": {"radius": 1.4, "height": round(length, 3),
                             "base": [a[0], "Radius + %g" % a[1], a[2]],
                             "axis": [dx / length, dy / length, dz / length],
                             "operation": "new", "name": "Cable%d" % i,
                             "body_name": "USBCable%d" % i}})
    return {"commands": c}


if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else 'ring'
    if mode == 'detail':
        out = Path(sys.argv[2]) if len(sys.argv) > 2 else base / 'SAWAIZ-C5-60-module.solidcraft'
        script = base / 'sawaiz_c5_60_module_commands.json'
        data = detail()
    else:
        out = Path(sys.argv[2]) if len(sys.argv) > 2 else base / 'SAWAIZ-C5-60-desktop.solidcraft'
        script = base / 'sawaiz_c5_60_ring_commands.json'
        data = build_ring()
    script.write_text(json.dumps(data))
    print('commands', len(data['commands']), 'bodies per module', len(BASE),
          'ring nodes', N if mode != 'detail' else 1)
    subprocess.run([CLI, 'run', str(script), '--save', str(out), '--quiet'], check=True)
    print('wrote', out, out.stat().st_size, 'bytes')
