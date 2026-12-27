"""A1 cost-reduced HEX ring: radio in the hex annulus, 52 mm modules.

48 nodes per ring x 25 staggered rows = 1200 modules. Module housing across
flats 52 mm; PCB 48 mm; driven/passive hexagons 31.1 mm; 6 mm gap.
Run with the project venv: python3 cad/hex_a1_solidcraft.py
"""
import json, subprocess, sys
from pathlib import Path
from hex_solidcraft import CLI, base, hex_points, prism, names

N = 48
BASE = ['ActivePcb', 'DrivenPatch', 'PassivePatch', 'PassivePcb',
        'FrontHousing', 'RearHousing', 'Radio', 'Selector', 'HubLink']


def module_commands():
    c = []
    for n, e in [('Radius', '52 mm / (2 * tan(180 deg / 48))'), ('Pitch', '45.033 mm'),
                 ('N', '48'), ('Rows', '25'), ('PcbAF', '48 mm'), ('PcbT', '1.6 mm'),
                 ('DrivenAF', '31.1 mm'), ('PassiveAF', '31.1 mm'), ('Gap', '6 mm'),
                 ('HouseAF', '52 mm'), ('HouseIn', '48 mm'), ('Copper', '0.035 mm'),
                 ('Tsp', '1.6 mm')]:
        c.append({"command": "parameters.add", "params": {"name": n, "expression": e,
                  **({"unit": ""} if n in ('N', 'Rows') else {})}})
    prism(c, 'ActivePcb', 'PcbAF', 'Radius', 'PcbT')
    prism(c, 'DrivenPatch', 'DrivenAF', 'Radius - Copper', 'Copper')       # inward B.Cu
    prism(c, 'PassivePatch', 'PassiveAF', 'Radius - Copper - Gap - Copper', 'Copper')
    prism(c, 'PassivePcb', 'PcbAF', 'Radius - Copper - Gap - Copper - Tsp', 'Tsp')
    prism(c, 'FrontHousing', 'HouseAF', 'Radius - Copper - Gap - Copper - Tsp - 3 mm', '3 mm', ring='HouseIn')
    prism(c, 'RearHousing', 'HouseAF', 'Radius + PcbT', '8 mm', ring='HouseIn')
    # Radio sits in the annulus on the rear (F.Cu) face, centred in the flat strip.
    c.append({"command": "solid.box", "params": {"length": 5, "width": 0.9, "height": 5,
              "center": ["(PcbAF + DrivenAF) / 4", "Radius + 2.05", 0],
              "operation": "new", "name": "Radio", "body_name": "Radio"}})
    # BGS13SN8 switch stays at the centre behind the patch.
    c.append({"command": "solid.box", "params": {"length": 1.1, "width": 0.5, "height": 1.1,
              "center": [0, "Radius + 1.85", 0], "operation": "new", "name": "Selector", "body_name": "Selector"}})
    # Hub link replaces the per-module USB-C (hub/backplane design is deferred).
    c.append({"command": "solid.box", "params": {"length": 6, "width": 1.2, "height": 2,
              "center": [0, "Radius + 2.1", -22], "operation": "new", "name": "HubLink", "body_name": "HubLink"}})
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


if __name__ == '__main__':
    even = int(sys.argv[1]) if len(sys.argv) > 1 else 13
    odd = int(sys.argv[2]) if len(sys.argv) > 2 else 12
    out = Path(sys.argv[3]) if len(sys.argv) > 3 else base / 'RingLab-HEX-A1.solidcraft'
    script = base / 'hex_a1_solidcraft_commands.json'
    script.write_text(json.dumps(build(even, odd)))
    print('commands', len(build(even, odd)['commands']), 'rows', even + odd, 'nodes', N * (even + odd))
    subprocess.run([CLI, 'run', str(script), '--save', str(out), '--quiet'], check=True)
    print('wrote', out, out.stat().st_size, 'bytes')
