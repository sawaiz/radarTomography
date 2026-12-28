"""SAWAIZ C5 16-node desktop prototype — A16 60/64 with two-part 3D-printed PETG
housing holding the second passive 2.4 GHz radiator element.

Changes vs. initial A16 concept:
* Two-part 3D-printable PETG housing (2.0 mm walls, 0.2 mm PCB slip clearance,
  interlocking tongue-and-groove joint, 6 corner M2 alignment bosses):
    1. BottomElectronicsCover (rear/outward closed shell with 10 mm electronics
       cavity, 2 mm rear wall, support-free open-topped tangent USB-C notch,
       and rear pressure/vent slots). Prints flat on its outer back face.
    2. TopRadiatorShell (target-facing shell with open 48 mm AF RF bezel,
       8.1 mm air-gap spacer for the second passive 2.4 GHz radiator element,
       and 5.0 mm air-gap spacer for the required 0.8 mm driven ring carrier).
       Prints flat on its front bezel face.
* Second passive radiator element added (PassiveCarrier 0.8 mm FR4 annulus
  60/22 mm + PassiveRing2G4 42/22 mm Cu ring, 8.1 mm ahead of Ring2G4) per
  A16 §3.3 for full 2.400-2.480 GHz (80 MHz) coupled-resonator bandwidth.
* Non-overlapping cylinder radius: pitch = 64.4 mm at the innermost front face
  (R_front = 165.05 mm, R_pcb = 181.42 mm / D_pcb = 362.84 mm, R_rear = 195.02 mm)
  so all 16x8 = 128 hex-nested modules have >= +0.40 mm horizontal and
  >= +0.48 mm diagonal clearance at every plane.
* Real GD25Q128ESIG SOP-8 208-mil envelope (5.3 x 7.95 x 2.0 mm, rotated 90 deg).

Modes:
  python3 cad/sawaiz_c5_60_desktop.py detail   # single module + USB-C cable
  python3 cad/sawaiz_c5_60_desktop.py ring     # 16-node single ring
  python3 cad/sawaiz_c5_60_desktop.py stack8   # 128-node 8-row hex-nested stack
  python3 cad/sawaiz_c5_60_desktop.py stls     # export printable PETG STLs
"""
import json
import math
import subprocess
import sys
from pathlib import Path

from hex_solidcraft import CLI, base, prism

N = 16
HOUSING_AF = 64.0
PRINT_CLEAR = 0.4
PITCH_H = HOUSING_AF + PRINT_CLEAR  # 64.4 mm at innermost front bezel

# Inward reach from active PCB target face (y = Radius):
GAP1 = 5.0         # required air gap to driven ring carrier
CARRIER_T = 0.8    # driven ring FR4 carrier
CU = 0.035
GAP2 = 8.1         # A16 ideal coupled-resonator gap to 2nd passive 2.4 GHz ring
PASSIVE_T = 0.8    # passive radiator FR4 carrier
BEZEL_T = 1.6      # front PETG retaining bezel (8 x 0.2 mm layers)
INWARD_REACH = GAP1 + CARRIER_T + CU + GAP2 + PASSIVE_T + CU + BEZEL_T  # 16.37 mm

R_FRONT = PITCH_H / (2.0 * math.sin(math.pi / N))  # 165.052 mm
R_PCB = R_FRONT + INWARD_REACH                      # 181.422 mm (D_pcb = 362.844 mm)
ROW_PITCH = PITCH_H * math.sqrt(3.0) / 2.0          # 55.772 mm

# Base bodies per module (27 bodies total, incl. 2 printable PETG parts + 2nd passive radiator)
BASE = [
    'ActivePcb', 'Patch5G', 'AntennaCarrier', 'Ring2G4',
    'PassiveCarrier', 'PassiveRing2G4',
    'TopRadiatorShell', 'BottomElectronicsCover',
    'C5HR8', 'ExternalFlash',
    'Selector2G', 'Selector5G',
    'USBC', 'Mag', 'HBridge',
    'Feed5GH', 'Feed5GV', 'Feed2GH', 'Feed2GV',
    'TxCoil1', 'TxCoil2', 'TxCoil3',
    'RxLoop5Turn1', 'RxLoop5Turn2', 'RxLoop5Turn3', 'RxLoop5Turn4',
    'RxLoop5Turn5',
]

TX_CENTRES = [58.0, 56.92, 55.84]
RX_CENTRES = [54.26, 52.26, 50.26, 48.26, 46.26]
TX_TRACE = 0.38
RX_TRACE = 0.8


def hex_points_at(af, cx=0.0, cz=0.0):
    """Six points for a pointy-top hexagon in the XZ plane."""
    rc = af / math.sqrt(3.0)
    pts = [(af / 2, rc / 2), (0, rc), (-af / 2, rc / 2),
           (-af / 2, -rc / 2), (0, -rc), (af / 2, -rc / 2)]
    return [[str(x + cx), str(z + cz)] for x, z in pts]


def ring_prism(c, name, outer_af, inner_af, y_expr, thickness='Copper',
               cx=0.0, cz=0.0, op='new', target=None):
    """Hexagonal prism or hollow annulus extruded along +Y from y_expr."""
    c.append({"command": "sketch.create",
              "params": {"plane": "XZ", "offset": y_expr, "name": name + "Sketch"}})
    c.append({"command": "sketch.line",
              "params": {"points": hex_points_at(outer_af, cx, cz), "closed": True}})
    if inner_af is not None:
        c.append({"command": "sketch.line",
                  "params": {"points": hex_points_at(inner_af, cx, cz), "closed": True}})
    c.append({"command": "sketch.finish", "params": {}})
    params = {"distance": thickness, "operation": op, "name": name}
    if op == 'new':
        params["body_name"] = name
    elif target:
        params["targets"] = [target]
    c.append({"command": "solid.extrude", "params": params})


def boss_coords(radius_mm=30.8):
    """Six corner M2 alignment/fastener boss positions clear of coils and IC envelopes."""
    return [
        (radius_mm * math.cos(math.radians(a)), radius_mm * math.sin(math.radians(a)))
        for a in (30, 90, 150, 210, 270, 330)
    ]


def add_petg_housing(c, which='both'):
    """Add two single-solid, 3D-printable PETG housing parts:
      * BottomElectronicsCover: closed back + perimeter walls + lip + M2 bosses + USB notch + vents
      * TopRadiatorShell: open 48 mm AF bezel + 8.1 mm passive shelf + 5.0 mm driven carrier posts + groove
    """
    if which in ('both', 'bottom'):
        # --- Part 1: BottomElectronicsCover ---
        # Closed outer back wall (2.0 mm thick) + hollow perimeter walls (64/60.4 mm AF, 10 mm cavity)
        ring_prism(c, 'BottomElectronicsCover', 64.0, None, 'Radius + PcbT + CavityD', 'BackWall')
        ring_prism(c, 'BottomWalls', 64.0, 60.4, 'Radius', 'PcbT + CavityD',
                   op='join', target='BottomElectronicsCover')
        # Interlocking male lip protruding forward into TopRadiatorShell groove (1.0 mm wall, 1.8 mm tall)
        ring_prism(c, 'BottomLip', 62.2, 60.4, 'Radius - LipH', 'LipH',
                   op='join', target='BottomElectronicsCover')
        # 6 corner M2 screw bosses (heat-set or M2 self-tap, joined inside cavity walls)
        for i, (bx, bz) in enumerate(boss_coords(31.2), 1):
            c.append({"command": "solid.cylinder",
                      "params": {"radius": 2.2, "height": 'CavityD',
                                 "base": [round(bx, 3), 'Radius + PcbT', round(bz, 3)],
                                 "axis": [0, 1, 0], "operation": "join",
                                 "targets": ["BottomElectronicsCover"],
                                 "name": f"BotBoss{i}"}})
            c.append({"command": "solid.cylinder",
                      "params": {"radius": 0.9, "height": 8.0,
                                 "base": [round(bx, 3), 'Radius + PcbT', round(bz, 3)],
                                 "axis": [0, 1, 0], "operation": "cut",
                                 "targets": ["BottomElectronicsCover"],
                                 "name": f"BotPilot{i}"}})
        # Support-free open-topped tangent USB-C cable notch on -X side wall
        c.append({"command": "solid.box",
                  "params": {"length": 8.0, "width": 8.5, "height": 10.5,
                             "center": [-31.0, "Radius + 4.25", -24.0],
                             "operation": "cut", "targets": ["BottomElectronicsCover"],
                             "name": "USBCableNotch"}})
        # Two slim rear vent/status slots (away from MCU/USB-C)
        for i, (vx, vz) in enumerate([(-10.0, 14.0), (10.0, 14.0)], 1):
            c.append({"command": "solid.box",
                      "params": {"length": 12.0, "width": 4.0, "height": 2.2,
                                 "center": [vx, "Radius + PcbT + CavityD + 1.0", vz],
                                 "operation": "cut", "targets": ["BottomElectronicsCover"],
                                 "name": f"RearVent{i}"}})

    if which in ('both', 'top'):
        # --- Part 2: TopRadiatorShell ---
        # Front retaining bezel (1.6 mm thick, 64 mm outer / 48 mm AF open RF aperture)
        # Prints flat on its front face with zero overhangs!
        ring_prism(c, 'TopRadiatorShell', 64.0, 48.0, 'FrontY', 'BezelT')
        # Perimeter outer shell enclosing both PassiveCarrier (8.1 mm gap) and AntennaCarrier (5.0 mm gap)
        ring_prism(c, 'TopWalls', 64.0, 60.4, 'FrontY + BezelT',
                   'PassiveT + Copper + Gap2 + CarrierT + Copper + Gap1',
                   op='join', target='TopRadiatorShell')
        # 6 corner alignment & M2-clearance standoff columns: hold PassiveCarrier at Gap2=8.1 mm
        # and AntennaCarrier at Gap1=5.0 mm above ActivePcb.
        for i, (bx, bz) in enumerate(boss_coords(31.2), 1):
            c.append({"command": "solid.cylinder",
                      "params": {"radius": 2.3, "height": 'PassiveT + Copper + Gap2 + CarrierT + Copper + Gap1',
                                 "base": [round(bx, 3), 'FrontY + BezelT', round(bz, 3)],
                                 "axis": [0, 1, 0], "operation": "join",
                                 "targets": ["TopRadiatorShell"],
                                 "name": f"TopPost{i}"}})
            c.append({"command": "solid.cylinder",
                      "params": {"radius": 1.1, "height": 'InwardReach + 1.0 mm',
                                 "base": [round(bx, 3), 'FrontY - 0.5 mm', round(bz, 3)],
                                 "axis": [0, 1, 0], "operation": "cut",
                                 "targets": ["TopRadiatorShell"],
                                 "name": f"TopScrewHole{i}"}})
        # Mating female lip groove recessed into rear face of TopRadiatorShell
        ring_prism(c, 'TopMateGroove', 62.5, 60.1, 'Radius - LipH', 'LipH + 0.2 mm',
                   op='cut', target='TopRadiatorShell')
        # Tangent side relief notch matching BottomElectronicsCover USB entry (clean exterior profile)
        c.append({"command": "solid.box",
                  "params": {"length": 6.0, "width": 3.0, "height": 10.5,
                             "center": [-31.0, "Radius - 1.2", -24.0],
                             "operation": "cut", "targets": ["TopRadiatorShell"],
                             "name": "TopUSBRelief"}})


def module_commands(include_housing=True, housing_only=None):
    c = []
    for n, e in [
        ('PitchH', f'{PITCH_H} mm'),
        ('InwardReach', f'{INWARD_REACH} mm'),
        ('Radius', 'PitchH / (2 * sin(180 deg / 16)) + InwardReach'),
        ('N', '16'), ('Rows', '1'),
        ('PcbAF', '60 mm'), ('PcbT', '1.6 mm'),
        ('HouseAF', '64 mm'), ('HouseIn', '60.4 mm'),
        ('Gap1', f'{GAP1} mm'), ('CarrierT', f'{CARRIER_T} mm'), ('CarrierIn', '22 mm'),
        ('Gap2', f'{GAP2} mm'), ('PassiveT', f'{PASSIVE_T} mm'),
        ('Copper', f'{CU} mm'), ('PatchAF', '13 mm'),
        ('RingAF', '42 mm'), ('RingIn', '22 mm'),
        ('BezelT', f'{BEZEL_T} mm'),
        ('FrontY', 'Radius - InwardReach'),
        ('CoilY', 'Radius - Gap1 - CarrierT'),
        ('PassiveY', 'CoilY - Copper - Gap2 - PassiveT'),
        ('CavityD', '10 mm'), ('BackWall', '2 mm'), ('LipH', '1.8 mm'),
    ]:
        c.append({"command": "parameters.add",
                  "params": {"name": n, "expression": e,
                             **({"unit": ""} if n in ('N', 'Rows') else {})}})

    if housing_only in ('bottom', 'top'):
        add_petg_housing(c, which=housing_only)
        return c

    # Active board, target-facing 5.8 GHz patch, driven ring carrier + 2nd passive radiator element.
    prism(c, 'ActivePcb', 'PcbAF', 'Radius', 'PcbT')
    prism(c, 'Patch5G', 'PatchAF', 'Radius - Copper', 'Copper')
    prism(c, 'AntennaCarrier', 'PcbAF', 'CoilY', 'CarrierT', ring='CarrierIn')
    prism(c, 'PassiveCarrier', 'PcbAF', 'PassiveY', 'PassiveT', ring='CarrierIn')

    if include_housing:
        add_petg_housing(c)

    # USB-C receptacle (rear outward face, tangent orientation)
    c.append({"command": "solid.box",
              "params": {"length": 8.94, "width": 3.3, "height": 9,
                         "center": [0, "Radius + 3.25", -24.0],
                         "operation": "new", "name": "USBC",
                         "body_name": "USBC"}})

    # C5HR8 (QFN48 6x6x0.9 mm), GD25Q128ESIG 16 MB QIO flash (208-mil SOP-8:
    # 5.3 mm body, 7.95 mm lead span, 2.0 mm height), two BGS12WN6 SPDTs, MMC5983MA, H-bridge.
    c.append({"command": "solid.box",
              "params": {"length": 6, "width": 0.9, "height": 6,
                         "center": [22.2, "Radius + 2.05", 0],
                         "operation": "new", "name": "C5HR8",
                         "body_name": "C5HR8"}})
    c.append({"command": "solid.box",
              "params": {"length": 5.3, "width": 2.0, "height": 7.95,
                         "center": [22.2, "Radius + 2.6", -9.5],
                         "operation": "new", "name": "ExternalFlash",
                         "body_name": "ExternalFlash"}})
    c.append({"command": "solid.box",
              "params": {"length": 1.1, "width": 0.5, "height": 1.1,
                         "center": [15.2, "Radius + 1.85", -3.2],
                         "operation": "new", "name": "Selector2G",
                         "body_name": "Selector2G"}})
    c.append({"command": "solid.box",
              "params": {"length": 1.1, "width": 0.5, "height": 1.1,
                         "center": [15.2, "Radius + 1.85", 6.2],
                         "operation": "new", "name": "Selector5G",
                         "body_name": "Selector5G"}})
    c.append({"command": "solid.box",
              "params": {"length": 3, "width": 1, "height": 3,
                         "center": [0, "Radius + PcbT + 0.5 mm", 23.5],
                         "operation": "new", "name": "Mag", "body_name": "Mag"}})
    c.append({"command": "solid.box",
              "params": {"length": 4.9, "width": 1.55, "height": 3.9,
                         "center": [-20.0, "Radius + PcbT + 0.775 mm", 0],
                         "operation": "new", "name": "HBridge",
                         "body_name": "HBridge"}})

    # Concept feed posts: 5.8 GHz through active board; 2.4 GHz across 5 mm air gap to driven ring.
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
              "params": {"radius": 0.35, "height": "Gap1 + CarrierT + Copper",
                         "base": [16.0, "Radius", 0],
                         "axis": [0, -1, 0], "operation": "new",
                         "name": "Feed2GH", "body_name": "Feed2GH"}})
    c.append({"command": "solid.cylinder",
              "params": {"radius": 0.35, "height": "Gap1 + CarrierT + Copper",
                         "base": [0, "Radius", 16.0],
                         "axis": [0, -1, 0], "operation": "new",
                         "name": "Feed2GV", "body_name": "Feed2GV"}})

    # Driven 2.4 GHz ring + 2nd passive parasitic 2.4 GHz ring (8.1 mm ahead)
    ring_prism(c, 'Ring2G4', 42.0, 22.0, 'CoilY - Copper')
    ring_prism(c, 'PassiveRing2G4', 42.0, 22.0, 'PassiveY - Copper')

    # 3-turn TX on front of driven carrier; 5-turn RX on rear of driven carrier
    for i, centre in enumerate(TX_CENTRES, 1):
        ring_prism(c, f'TxCoil{i}', centre + TX_TRACE, centre - TX_TRACE, 'CoilY - Copper')
    for i, centre in enumerate(RX_CENTRES, 1):
        ring_prism(c, f'RxLoop5Turn{i}', centre + RX_TRACE, centre - RX_TRACE, 'CoilY + CarrierT')
    return c


def build_ring():
    c = module_commands()
    c.append({"command": "solid.pattern.circular",
              "params": {"bodies": BASE, "axis": "Z", "count": "N",
                         "name": "SAWAIZRing"}})
    return {"commands": c}


def _pattern_names(root, count, prefix=''):
    return [prefix + root] + [f'{prefix}{root} ({i})' for i in range(2, count + 1)]


def build_stack(even_rows=4, odd_rows=4):
    """Build 16x8 = 128-node hex-nested cylindrical array (odd rows rotated 11.25 deg)."""
    c = module_commands()
    c.append({"command": "parameters.add",
              "params": {"name": "RowPitch", "expression": "PitchH * sqrt(3) / 2"}})
    c.append({"command": "solid.move",
              "params": {"bodies": BASE, "axis": [0, 0, 1], "origin": [0, 0, 0],
                         "angle": "360 deg / (2 * N)", "copy": True,
                         "translate": [0, 0, f"-({odd_rows} - 1.5) * RowPitch"]}})
    for b in BASE:
        c.append({"command": "body.rename",
                  "params": {"bodies": [b + ' (2)'], "name": 'O' + b}})
    c.append({"command": "solid.move",
              "params": {"bodies": BASE,
                         "translate": [0, 0, f"-({even_rows} - 0.5) * RowPitch"]}})
    c.append({"command": "solid.pattern.circular",
              "params": {"bodies": BASE, "axis": "Z", "count": "N", "name": "EvenRing"}})
    c.append({"command": "solid.pattern.circular",
              "params": {"bodies": ['O' + b for b in BASE], "axis": "Z", "count": "N", "name": "OddRing"}})
    even_bodies = sum([_pattern_names(b, N) for b in BASE], [])
    c.append({"command": "solid.pattern.rectangular",
              "params": {"bodies": even_bodies, "dir1": [0, 0, 1],
                         "count1": even_rows, "spacing1": "2 * RowPitch", "name": "EvenRows"}})
    odd_bodies = sum([_pattern_names(b, N, prefix='O') for b in BASE], [])
    c.append({"command": "solid.pattern.rectangular",
              "params": {"bodies": odd_bodies, "dir1": [0, 0, 1],
                         "count1": odd_rows, "spacing1": "2 * RowPitch", "name": "OddRows"}})
    return {"commands": c}


def detail():
    """Single module with two-part PETG housing, 2nd passive radiator, and USB-C cable."""
    c = module_commands()
    pts = [(-4.5, 3.25, -24.0), (-10.0, 3.25, -24.0), (-18.0, 3.5, -24.0),
           (-28.0, 5.0, -25.0), (-42.0, 6.0, -26.0), (-60.0, 7.0, -28.0)]
    for i, (a, b) in enumerate(zip(pts, pts[1:]), 1):
        dx, dy, dz = (b[j] - a[j] for j in range(3))
        length = math.sqrt(dx * dx + dy * dy + dz * dz)
        c.append({"command": "solid.cylinder",
                  "params": {"radius": 1.4, "height": round(length, 3),
                             "base": [a[0], f"Radius + {a[1]:g}", a[2]],
                             "axis": [dx / length, dy / length, dz / length],
                             "operation": "new", "name": f"Cable{i}",
                             "body_name": f"USBCable{i}"}})
    return {"commands": c}


def export_stls():
    print_dir = base / 'print'
    print_dir.mkdir(exist_ok=True)
    for part_key, fname in [('bottom', 'BottomElectronicsCover'), ('top', 'TopRadiatorShell')]:
        script = print_dir / f'{fname}_commands.json'
        out_stl = print_dir / f'{fname}.stl'
        out_sc = print_dir / f'{fname}.solidcraft'
        script.write_text(json.dumps({"commands": module_commands(housing_only=part_key)}))
        subprocess.run([CLI, 'run', str(script), '--save', str(out_sc),
                        '--out', str(out_stl), '--quality', 'fine', '--quiet'], check=True)
        print('wrote', out_stl, out_stl.stat().st_size, 'bytes')


if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else 'ring'
    if mode == 'stls':
        export_stls()
        sys.exit(0)
    if mode == 'detail':
        out = Path(sys.argv[2]) if len(sys.argv) > 2 else base / 'SAWAIZ-C5-60-module.solidcraft'
        script = base / 'sawaiz_c5_60_module_commands.json'
        data = detail()
        total_nodes = 1
    elif mode == 'stack8':
        out = Path(sys.argv[2]) if len(sys.argv) > 2 else base / 'SAWAIZ-C5-60-stack8.solidcraft'
        script = base / 'sawaiz_c5_60_stack8_commands.json'
        data = build_stack(4, 4)
        total_nodes = N * 8
    else:
        out = Path(sys.argv[2]) if len(sys.argv) > 2 else base / 'SAWAIZ-C5-60-desktop.solidcraft'
        script = base / 'sawaiz_c5_60_ring_commands.json'
        data = build_ring()
        total_nodes = N
    script.write_text(json.dumps(data))
    print('commands', len(data['commands']), 'bodies per module', len(BASE),
          'ring nodes', total_nodes)
    subprocess.run([CLI, 'run', str(script), '--save', str(out), '--quiet'], check=True)
    print('wrote', out, out.stat().st_size, 'bytes')
