"""A1b refined HEX ring: 60 mm housing / 56 mm PCB, USB-C on every module.

Rationale: the 52 mm/48 mm A1 module cannot hold the proved Mag60D radio
placement plus a USB-C receptacle.  A1b returns to the original 60 mm housing
(56 mm PCB) and uses 48 nodes x 23 rows = 1104 modules, ring diameter 915 mm,
1.212 m tall housing envelope.  The private 40 MHz/RF pilot over USB-C is not
modelled; the USB-C connector here is the standard USB 2.0 power/data port on
the rear face, mating tangentially through a slot in the rear housing.

Run: python3 cad/hex_a1b_solidcraft.py
"""
import json, math, subprocess, sys
from pathlib import Path
from hex_solidcraft import CLI, base, hex_points, prism, names

N = 48
BASE = ['ActivePcb', 'DrivenPatch', 'PassivePatch', 'PassivePcb',
        'FrontHousing', 'RearHousing', 'Radio', 'Selector', 'USBC']


def module_commands():
    c = []
    for n, e in [('Radius', '60 mm / (2 * tan(180 deg / 48))'), ('Pitch', '51.9615 mm'),
                 ('N', '48'), ('Rows', '23'), ('PcbAF', '56 mm'), ('PcbT', '1.6 mm'),
                 ('DrivenAF', '31.1 mm'), ('PassiveAF', '31.1 mm'), ('Gap', '6 mm'),
                 ('HouseAF', '60 mm'), ('HouseIn', '56 mm'), ('Copper', '0.035 mm'),
                 ('Tsp', '1.6 mm')]:
        c.append({"command": "parameters.add", "params": {"name": n, "expression": e,
                  **({"unit": ""} if n in ('N', 'Rows') else {})}})
    prism(c, 'ActivePcb', 'PcbAF', 'Radius', 'PcbT')
    prism(c, 'DrivenPatch', 'DrivenAF', 'Radius - Copper', 'Copper')       # inward B.Cu
    prism(c, 'PassivePatch', 'PassiveAF', 'Radius - Copper - Gap - Copper', 'Copper')
    prism(c, 'PassivePcb', 'PcbAF', 'Radius - Copper - Gap - Copper - Tsp', 'Tsp')
    prism(c, 'FrontHousing', 'HouseAF', 'Radius - Copper - Gap - Copper - Tsp - 3 mm', '3 mm', ring='HouseIn')
    prism(c, 'RearHousing', 'HouseAF', 'Radius + PcbT', '8 mm', ring='HouseIn')
    # Tangential USB-C: plug and cable leave through a cutout in the rear housing
    # on the -X side, so the cable runs around the ring rather than out of an edge.
    c.append({"command": "solid.box", "params": {"length": 6.5, "width": 8, "height": 10,
              "center": [-16.5, "Radius + 5.0", -24.0], "operation": "cut",
              "targets": ["RearHousing"], "name": "USBCableSlot"}})
    # Radio (ESP32-C3) and BGS13SN8 switch live on the rear F.Cu in the annulus.
    c.append({"command": "solid.box", "params": {"length": 5, "width": 0.9, "height": 5,
              "center": ["(PcbAF + DrivenAF) / 4", "Radius + 2.05", 0],
              "operation": "new", "name": "Radio", "body_name": "Radio"}})
    c.append({"command": "solid.box", "params": {"length": 1.1, "width": 0.5, "height": 1.1,
              "center": [18.2, "Radius + 1.85", 0], "operation": "new", "name": "Selector", "body_name": "Selector"}})
    # USB-C receptacle on the rear face, mating axis tangential (-X).
    c.append({"command": "solid.box", "params": {"length": 8.94, "width": 3.3, "height": 9,
              "center": [0, "Radius + 3.25", -24.0], "operation": "new",
              "name": "USBC", "body_name": "USBC"}})
    return c


def build(even_rows, odd_rows):
    c = module_commands()
    c.append({"command": "solid.move", "params": {"bodies": BASE, "axis": [0, 0, 1], "origin": [0, 0, 0],
              "angle": "360 deg / 96", "copy": True,
              "translate": [0, 0, "-(%d - 1) * Pitch" % odd_rows]}})
    for b in BASE:
        c.append({"command": "body.rename", "params": {"bodies": [b + ' (2)'], "name": 'O' + b}})
    c.append({"command": "solid.move", "params": {"bodies": BASE,
              "translate": [0, 0, "-(%d - 1) * Pitch" % even_rows]}})
    c.append({"command": "solid.pattern.circular", "params": {"bodies": BASE, "axis": "Z", "count": "N", "name": "EvenRing"}})
    c.append({"command": "solid.pattern.circular", "params": {"bodies": ['O' + b for b in BASE], "axis": "Z", "count": "N", "name": "OddRing"}})
    even_bodies = sum([names(b, N) for b in BASE], [])
    c.append({"command": "solid.pattern.rectangular", "params": {"bodies": even_bodies, "dir1": [0, 0, 1],
              "count1": even_rows, "spacing1": "2 * Pitch", "name": "EvenRows"}})
    odd_bodies = sum([names(b, N, prefix='O') for b in BASE], [])
    c.append({"command": "solid.pattern.rectangular", "params": {"bodies": odd_bodies, "dir1": [0, 0, 1],
              "count1": odd_rows, "spacing1": "2 * Pitch", "name": "OddRows"}})
    return {"commands": c}


def detail():
    """One module with a USB-C cable, for CAD/renders. No ring pattern."""
    c = module_commands()
    # Cable centreline in the module's radial (y) / vertical (z) plane.
    pts = [(-4.5, 3.25, -24.0), (-10.0, 3.25, -24.0), (-18.0, 3.5, -24.0),
           (-28.0, 5.0, -25.0), (-42.0, 6.0, -26.0), (-60.0, 7.0, -28.0)]
    for i, (a, b) in enumerate(zip(pts, pts[1:]), 1):
        dx, dy, dz = (b[j] - a[j] for j in range(3))
        length = math.sqrt(dx * dx + dy * dy + dz * dz)
        c.append({"command": "solid.cylinder", "params": {
            "radius": 1.4, "height": round(length, 3),
            "base": [a[0], "Radius + %g" % a[1], a[2]],
            "axis": [dx / length, dy / length, dz / length],
            "operation": "new", "name": "Cable%d" % i, "body_name": "USBCable%d" % i}})
    return {"commands": c}


if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else 'full'
    if mode == 'detail':
        out = Path(sys.argv[2]) if len(sys.argv) > 2 else base / 'RingLab-HEX-A1b-detail.solidcraft'
        script = base / 'hex_a1b_detail_commands.json'
        script.write_text(json.dumps(detail()))
        print('detail commands', len(detail()['commands']))
    else:
        even = int(sys.argv[1]) if len(sys.argv) > 1 else 12
        odd = int(sys.argv[2]) if len(sys.argv) > 2 else 11
        out = Path(sys.argv[3]) if len(sys.argv) > 3 else base / 'RingLab-HEX-A1b.solidcraft'
        script = base / 'hex_a1b_solidcraft_commands.json'
        script.write_text(json.dumps(build(even, odd)))
        print('commands', len(build(even, odd)['commands']), 'rows', even + odd, 'nodes', N * (even + odd))
    subprocess.run([CLI, 'run', str(script), '--save', str(out), '--quiet'], check=True)
    print('wrote', out, out.stat().st_size, 'bytes')
