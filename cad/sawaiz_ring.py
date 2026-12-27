"""SAWAIZ one-ring prototype: 64 hex modules with the full magnetic front end.

The RF stack is the already-optimised A1b two-feed hex patch stack (60 mm
housing / 56 mm PCB / 31.1 mm driven and passive patches).  The SAWAIZ change
is the 64-module, ~1.22 m single ring and the magnetic hardware added to every
module:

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
  python3 cad/sawaiz_ring.py detail
  python3 cad/sawaiz_ring.py ring
"""
import json
import math
import subprocess
import sys
from pathlib import Path

from hex_solidcraft import CLI, base, hex_points, prism, names

N = 64
BASE = [
    'ActivePcb', 'DrivenPatch', 'PassivePatch', 'PassivePcb',
    'FrontHousing', 'RearHousing', 'Radio', 'Selector', 'USBC',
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
        ('Radius', '60 mm / (2 * tan(180 deg / 64))'),
        ('Pitch', '51.9615 mm'),
        ('N', '64'), ('Rows', '1'),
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
              "params": {"length": 5, "width": 0.9, "height": 5,
                         "center": ["(PcbAF + DrivenAF) / 4", "Radius + 2.05", 0],
                         "operation": "new", "name": "Radio", "body_name": "Radio"}})
    c.append({"command": "solid.box",
              "params": {"length": 1.1, "width": 0.5, "height": 1.1,
                         "center": [18.2, "Radius + 1.85", 0],
                         "operation": "new", "name": "Selector", "body_name": "Selector"}})
    c.append({"command": "solid.box",
              "params": {"length": 8.94, "width": 3.3, "height": 9,
                         "center": [0, "Radius + 3.25", -24.0],
                         "operation": "new", "name": "USBC", "body_name": "USBC"}})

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
        out = Path(sys.argv[2]) if len(sys.argv) > 2 else base / 'SAWAIZ-module.solidcraft'
        script = base / 'sawaiz_module_commands.json'
        data = detail()
    else:
        out = Path(sys.argv[2]) if len(sys.argv) > 2 else base / 'SAWAIZ-ring.solidcraft'
        script = base / 'sawaiz_ring_commands.json'
        data = build_ring()
    script.write_text(json.dumps(data))
    print('commands', len(data['commands']), 'bodies per module', len(BASE),
          'ring nodes', N if mode != 'detail' else 1)
    subprocess.run([CLI, 'run', str(script), '--save', str(out), '--quiet'], check=True)
    print('wrote', out, out.stat().st_size, 'bytes')
