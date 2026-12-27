"""Build the RingLab HEX-64 SolidCraft assembly from a parametric command script.

Usage: python3 cad/hex_solidcraft.py [even_rows odd_rows output.sc]
Default builds 23 layers (12 even rows + 11 odd rows) at 64 nodes each.
Requires /Applications/SolidCraft.app/Contents/MacOS/solidcraft-cli.
"""
import json, subprocess, sys
from pathlib import Path

CLI = '/Applications/SolidCraft.app/Contents/MacOS/solidcraft-cli'
base = Path(__file__).parent
cfg = json.loads((base / 'hex_parameters.json').read_text())

# The ring is centred at z=0, the module is at azimuth 0, radial outward = +Y.
BASE = ['ActivePcb', 'DrivenPatch', 'PassivePatch', 'PassivePcb',
        'FrontHousing', 'RearHousing', 'Radio', 'Selector', 'USBC']


def hex_points(af_expr):
    """6 line points for a regular hexagon across flats af_expr (flat left/right)."""
    return [["%s/2" % af_expr, "%s/(2*sqrt(3))" % af_expr],
            ["0", "%s/sqrt(3)" % af_expr],
            ["-%s/2" % af_expr, "%s/(2*sqrt(3))" % af_expr],
            ["-%s/2" % af_expr, "-%s/(2*sqrt(3))" % af_expr],
            ["0", "-%s/sqrt(3)" % af_expr],
            ["%s/2" % af_expr, "-%s/(2*sqrt(3))" % af_expr]]


def prism(cmds, name, af_expr, offset_expr, distance_expr, body=None, ring=None):
    """Hexagonal prism (or ring if ring=(outer_af, inner_af)) in the XZ plane."""
    cmds.append({"command": "sketch.create", "params": {"plane": "XZ", "offset": offset_expr, "name": name + "Sketch"}})
    cmds.append({"command": "sketch.line", "params": {"points": hex_points(af_expr), "closed": True}})
    if ring:
        cmds.append({"command": "sketch.line", "params": {"points": hex_points(ring), "closed": True}})
    cmds.append({"command": "sketch.finish", "params": {}})
    cmds.append({"command": "solid.extrude", "params": {"distance": distance_expr, "operation": "new",
                                                        "name": name, "body_name": body or name}})


def module_commands():
    c = []
    for n, e in [('Radius', '60 mm / (2 * tan(180 deg / 64))'), ('Pitch', '51.9615 mm'),
                 ('N', '64'), ('Rows', '23'), ('PcbAF', '56 mm'), ('PcbT', '1.6 mm'),
                 ('DrivenAF', '31.1 mm'), ('PassiveAF', '31.1 mm'), ('Gap', '6 mm'),
                 ('HouseAF', '60 mm'), ('HouseIn', '54 mm'), ('Copper', '0.035 mm'),
                 ('Tsp', '1.6 mm')]:
        c.append({"command": "parameters.add", "params": {"name": n, "expression": e, **({"unit": ""} if n in ('N', 'Rows') else {})}})
    # Geometry of one module at azimuth 0, row z=0.
    prism(c, 'ActivePcb', 'PcbAF', 'Radius', 'PcbT')
    prism(c, 'DrivenPatch', 'DrivenAF', 'Radius - Copper', 'Copper')
    prism(c, 'PassivePatch', 'PassiveAF', 'Radius - Copper - Gap - Copper', 'Copper')
    prism(c, 'PassivePcb', 'PcbAF', 'Radius - Copper - Gap - Copper - Tsp', 'Tsp')
    prism(c, 'FrontHousing', 'HouseAF', 'Radius - Copper - Gap - Copper - Tsp - 3 mm', '3 mm', ring='HouseIn')
    prism(c, 'RearHousing', 'HouseAF', 'Radius + PcbT', '8 mm', ring='HouseIn')
    c.append({"command": "solid.box", "params": {"length": 5, "width": 0.9, "height": 5,
              "center": [-8, "Radius + 2.05", 0], "operation": "new", "name": "Radio", "body_name": "Radio"}})
    c.append({"command": "solid.box", "params": {"length": 2, "width": 0.6, "height": 2,
              "center": [0, "Radius + 1.9", 0], "operation": "new", "name": "Selector", "body_name": "Selector"}})
    c.append({"command": "solid.box", "params": {"length": 8.94, "width": 3.3, "height": 9,
              "center": [17, "Radius + 3.25", 0], "operation": "new", "name": "USBC", "body_name": "USBC"}})
    return c


def ring(odd):
    """Circular pattern of the base module or its half-step rotated copy."""
    return [{"command": "solid.pattern.circular", "params": {"bodies": BASE, "axis": "Z",
             "count": "N", "name": "OddRing" if odd else "EvenRing"}}]


def names(root, count, prefix=''):
    return [prefix + root] + ['%s%s (%d)' % (prefix, root, i) for i in range(2, count + 1)]


def build(even_rows, odd_rows):
    c = module_commands()
    # Odd-parity base copies: half-pitch rotation and the odd-row starting height.
    c.append({"command": "solid.move", "params": {"bodies": BASE, "axis": [0, 0, 1], "origin": [0, 0, 0],
              "angle": "360 deg / 128", "copy": True,
              "translate": [0, 0, "-(%d - 1) * Pitch" % odd_rows]}})
    for b in BASE:
        c.append({"command": "body.rename", "params": {"bodies": [b + ' (2)'], "name": 'O' + b}})
    # Move the original module to the even-row starting height.
    c.append({"command": "solid.move", "params": {"bodies": BASE,
              "translate": [0, 0, "-(%d - 1) * Pitch" % even_rows]}})
    # One full ring of 64 for each parity.
    c.append({"command": "solid.pattern.circular", "params": {"bodies": BASE, "axis": "Z", "count": "N", "name": "EvenRing"}})
    c.append({"command": "solid.pattern.circular", "params": {"bodies": ['O' + b for b in BASE], "axis": "Z", "count": "N", "name": "OddRing"}})
    # Rows: even rows at -(even-1)P, ... +(even-1)P; odd rows likewise.
    even_bodies = sum([names(b, 64) for b in BASE], [])
    c.append({"command": "solid.pattern.rectangular", "params": {"bodies": even_bodies, "dir1": [0, 0, 1],
              "count1": even_rows, "spacing1": "2 * Pitch", "name": "EvenRows"}})
    odd_bodies = sum([names(b, 64, prefix='O') for b in BASE], [])
    c.append({"command": "solid.pattern.rectangular", "params": {"bodies": odd_bodies, "dir1": [0, 0, 1],
              "count1": odd_rows, "spacing1": "2 * Pitch", "name": "OddRows"}})
    return {"commands": c}


if __name__ == '__main__':
    even = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    odd = int(sys.argv[2]) if len(sys.argv) > 2 else 11
    out = Path(sys.argv[3]) if len(sys.argv) > 3 else base / 'RingLab-HEX64.sc'
    script = base / 'hex_solidcraft_commands.json'
    script.write_text(json.dumps(build(even, odd)))
    print('commands', len(build(even, odd)['commands']), 'rows', even + odd, 'nodes', 64 * (even + odd))
    subprocess.run([CLI, 'run', str(script), '--save', str(out), '--quiet'], check=True)
    print('wrote', out, out.stat().st_size, 'bytes')
