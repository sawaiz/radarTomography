"""SAWAIZ C5 16-node desktop prototype.

Acquisition uses calibrated sequential TX. Preserve H/V/CAL switches and
clock/sync/RF-reference interface requirements in acquisition_design.json.
Physical reference routing is not represented by these concept envelopes.

The prior 64-node SAWAIZ ring used an ESP32-C3 and remains the scale-up case.
This desktop variant keeps the same 60 mm housing / 56 mm PCB / 31.1 mm
two-feed patch stack and full magnetic front end, but:

* uses an **ESP32-C5** LGA48 (6 x 6 mm; LCSC labels it QFN-48) instead of the C3;
* is **16 modules** in one ring: 60 mm module pitch, ~307.55 mm module-centre
  diameter, one ring (no elevation resolution);
* adds a separate **5.8 GHz patch** at the target-facing centre of the passive
  board, fed from the C5's dedicated ANT_5G port (pin 48) through a second
  BGS13SN8 SP3T.  The 2.4 GHz path remains on ANT_2G (pin 42) through the
  first SP3T.  Each patch has two orthogonal feed throws plus CAL; the C5
  has one 1T1R chain, so the two polarities of a band are selected
  sequentially, not simultaneously.

The C5 has separate ANT_2G/ANT_5G ports.  With two antennas the bands are
time-division multiplexed, not simultaneous; a diplexer is not used.  The
5 GHz patch is sized for the 5.8 GHz band (13.0 mm across flats, first-order
FR4 estimate); its feed through the passive-board stack, and its coexistence
with the 2.4 GHz patch, are **not designed or simulated** here.  The front
face placement is a concept, not a validated dual-band antenna.

* MMC5983MA 3-axis magnetometer on the outward (radio) face;
* TC118S/DRV8837 H-bridge envelope beside the radio;
* three-turn TX coil around the passive-board annulus;
* one-turn and five-turn pickup loops concentric with the TX coil.

The coil and pickup rings are **mechanical/electrical envelopes**, not routed
or characterised tracks.  Their layer assignment, connections, current limit,
ground-plane eddy-current model and magnetometer isolation are still open.
The single ring has no elevation resolution; stacking is deliberately left for
the next step.

Run:
  python3 cad/sawaiz_c5_desktop.py detail
  python3 cad/sawaiz_c5_desktop.py ring
"""
import json
import math
import subprocess
import sys
from pathlib import Path

from hex_solidcraft import CLI, base, hex_points, prism, names

N = 16
BASE = [
    'ActivePcb', 'DrivenPatch', 'PassivePatch', 'PassivePcb',
    'FrontHousing', 'RearHousing', 'C5', 'Selector', 'USBC', 'Patch5G',
    'Selector5G', 'Feed5GA', 'Feed5GB',
    'Mag', 'HBridge',
    'TxCoil1', 'TxCoil2', 'TxCoil3',
    'RxLoop1Turn', 'RxLoop5Turn1', 'RxLoop5Turn2', 'RxLoop5Turn3',
    'RxLoop5Turn4', 'RxLoop5Turn5',
]


def hex_points_at(af, cx=0.0, cz=0.0):
    """Six points for a hexagon in the XZ plane, optionally offset in x/z."""
    rc = af / math.sqrt(3.0)
    pts = [(af / 2, rc / 2), (0, rc), (-af / 2, rc / 2),
           (-af / 2, -rc / 2), (0, -rc), (af / 2, -rc / 2)]
    return [[str(x + cx), str(z + cz)] for x, z in pts]


def ring_prism(c, name, outer_af, inner_af, y_expr, thickness='0.05 mm',
               cx=0.0, cz=0.0):
    """A thin hexagonal ring (copper envelope) on the passive-board face."""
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
        ('Radius', '60 mm / (2 * sin(180 deg / 16))'),
        ('Pitch', '51.9615 mm'),
        ('N', '16'), ('Rows', '1'),
        ('PcbAF', '56 mm'), ('PcbT', '1.6 mm'),
        ('DrivenAF', '31.1 mm'), ('PassiveAF', '31.1 mm'),
        ('Gap', '6 mm'), ('HouseAF', '60 mm'), ('HouseIn', '56 mm'),
        ('Copper', '0.035 mm'), ('Tsp', '1.6 mm'),
        ('CoilY', 'Radius - Copper - Gap - Copper - Tsp'),
    ]:
        c.append({"command": "parameters.add",
                  "params": {"name": n, "expression": e,
                             **({"unit": ""} if n in ('N', 'Rows') else {})}})

    # Existing A1b RF/mechanical stack.
    prism(c, 'ActivePcb', 'PcbAF', 'Radius', 'PcbT')
    prism(c, 'DrivenPatch', 'DrivenAF', 'Radius - Copper', 'Copper')
    prism(c, 'PassivePatch', 'PassiveAF', 'Radius - Copper - Gap - Copper', 'Copper')
    prism(c, 'PassivePcb', 'PcbAF', 'Radius - Copper - Gap - Copper - Tsp', 'Tsp')
    prism(c, 'FrontHousing', 'HouseAF',
          'Radius - Copper - Gap - Copper - Tsp - 3 mm', '3 mm', ring='HouseIn')
    prism(c, 'RearHousing', 'HouseAF', 'Radius + PcbT', '8 mm', ring='HouseIn')
    c.append({"command": "solid.box",
              "params": {"length": 6.5, "width": 8, "height": 10,
                         "center": [-16.5, "Radius + 5.0", -24.0],
                         "operation": "cut", "targets": ["RearHousing"],
                         "name": "USBCableSlot"}})
    c.append({"command": "solid.box",
              "params": {"length": 6, "width": 0.9, "height": 6,
                         "center": [22.2, "Radius + 2.05", 0],
                         "operation": "new", "name": "C5", "body_name": "C5"}})
    c.append({"command": "solid.box",
              "params": {"length": 1.1, "width": 0.5, "height": 1.1,
                         "center": [18.2, "Radius + 1.85", 0],
                         "operation": "new", "name": "Selector", "body_name": "Selector"}})
    # Second wideband BGS13SN8 (0.1-6 GHz) selects the two orthogonal 5 GHz
    # feeds plus CAL.  It can share SEL1/SEL2 with the 2.4 GHz switch because
    # the C5's separate ANT_2G/ANT_5G ports are time-division multiplexed.
    c.append({"command": "solid.box",
              "params": {"length": 1.1, "width": 0.5, "height": 1.1,
                         "center": [18.2, "Radius + 1.85", 8.0],
                         "operation": "new", "name": "Selector5G",
                         "body_name": "Selector5G"}})
    c.append({"command": "solid.box",
              "params": {"length": 8.94, "width": 3.3, "height": 9,
                         "center": [0, "Radius + 3.25", -24.0],
                         "operation": "new", "name": "USBC", "body_name": "USBC"}})

    # Dedicated 5.8 GHz patch on the target-facing face of the passive board,
    # in front of the 31.1 mm 2.4 GHz passive patch.  C5 ANT_5G is pin 48.
    # The feed/return and 2.4 GHz coexistence are open concept issues.
    prism(c, 'Patch5G', '13 mm',
          'Radius - Copper - Gap - Copper - Tsp - Copper', 'Copper')
    # First-order dual-feed positions: two orthogonal slant feeds at radius
    # 3.3 mm and +/-45 deg on the 13 mm 5 GHz patch.  The vertical feed posts
    # are concept markers, not routed transitions.
    for i, z in enumerate((2.33, -2.33), 1):
        c.append({"command": "solid.cylinder",
                  "params": {"radius": 0.4, "height": 1.0,
                             "base": [2.33,
                                      "Radius - Copper - Gap - Copper - Tsp - Copper",
                                      z],
                             "axis": [0, 1, 0], "operation": "new",
                             "name": "Feed5G%s" % chr(64 + i),
                             "body_name": "Feed5G%s" % chr(64 + i)}})

    # Magnetic front end: sensor and bridge on the outward face.
    c.append({"command": "solid.box",
              "params": {"length": 3, "width": 1, "height": 3,
                         "center": [0, "Radius + PcbT + 0.5 mm", 24.0],
                         "operation": "new", "name": "Mag", "body_name": "Mag"}})
    c.append({"command": "solid.box",
              "params": {"length": 4.9, "width": 1.55, "height": 3.9,
                         "center": [-20.0, "Radius + PcbT + 0.775 mm", 0],
                         "operation": "new", "name": "HBridge", "body_name": "HBridge"}})

    # Three-turn TX coil and concentric pickup loops on the target-facing face
    # of the passive board.  The rings are concept envelopes; no vias/leads are
    # modelled and the actual layer stack/return path is not yet assigned.
    for i, (outer, inner) in enumerate(
            [(54.0, 53.2), (52.8, 52.0), (51.6, 50.8)], 1):
        ring_prism(c, 'TxCoil%d' % i, outer, inner, 'CoilY - 0.05 mm')
    ring_prism(c, 'RxLoop1Turn', 49.8, 49.0, 'CoilY - 0.05 mm')
    for i, (outer, inner) in enumerate(
            [(48.0, 47.2), (46.8, 46.0), (45.6, 44.8), (44.4, 43.6),
             (43.2, 42.4)], 1):
        ring_prism(c, 'RxLoop5Turn%d' % i, outer, inner, 'CoilY - 0.05 mm')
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
        out = Path(sys.argv[2]) if len(sys.argv) > 2 else base / 'SAWAIZ-C5-module.solidcraft'
        script = base / 'sawaiz_c5_module_commands.json'
        data = detail()
    else:
        out = Path(sys.argv[2]) if len(sys.argv) > 2 else base / 'SAWAIZ-C5-desktop.solidcraft'
        script = base / 'sawaiz_c5_ring_commands.json'
        data = build_ring()
    script.write_text(json.dumps(data))
    print('commands', len(data['commands']), 'bodies per module', len(BASE),
          'ring nodes', N if mode != 'detail' else 1)
    subprocess.run([CLI, 'run', str(script), '--save', str(out), '--quiet'], check=True)
    print('wrote', out, out.stat().st_size, 'bytes')
