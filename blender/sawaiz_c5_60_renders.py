"""Blender renders for the selected SAWAIZ C5 60/64 desktop prototype.

Build with Blender (5.x):
  blender -b -P blender/sawaiz_c5_60_renders.py -- <out_dir> [rear|front|carrier|ring]

Geometry: 16 hex modules, 64 mm housing, 60 mm active PCB, 0.8 mm suspended
2.4 GHz carrier with a 22 mm aperture, 5 mm air gap, 328.05 mm module-centre
diameter.  The 13 mm 5.8 GHz patch is on the active target face; the 42/22
2.4 GHz ring is on the carrier.  Concept coils are 3-turn TX and 5-turn RX.
The C5HR8 has 8 MB in-package PSRAM and is accompanied by a 16 MB external
QIO flash envelope.  It has two BGS12WN6 SPDT switches (no CAL throw).
Router/feed, matching, via, current limit and magnetic calibration details
are not represented.
"""
import bpy
import bmesh
import math
import os
import sys
from mathutils import Vector

MM = 0.001
N = 16
R = 64.0 / (2 * math.sin(math.pi / 16)) * MM
AF_HOUSE, AF_PCB, AF_PATCH = 64.0, 60.0, 13.0
GAP, TSP, CARRIER_T, CARRIER_IN = 5.0, 0.8, 0.8, 22.0
COPPER = 0.035

TX_LOOPS = [(58.0 + 0.38, 58.0 - 0.38),
            (56.92 + 0.38, 56.92 - 0.38),
            (55.84 + 0.38, 55.84 - 0.38)]
RX5 = [(54.26 + 0.8, 54.26 - 0.8),
       (52.26 + 0.8, 52.26 - 0.8),
       (50.26 + 0.8, 50.26 - 0.8),
       (48.26 + 0.8, 48.26 - 0.8),
       (46.26 + 0.8, 46.26 - 0.8)]


def mat(name, color, metallic=0.0, roughness=0.5, transmission=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get('Principled BSDF')
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (*color, 1)
        bsdf.inputs['Metallic'].default_value = metallic
        bsdf.inputs['Roughness'].default_value = roughness
        for key in ('Transmission Weight', 'Transmission'):
            if key in bsdf.inputs:
                bsdf.inputs[key].default_value = transmission
                break
        if 'Coat Weight' in bsdf.inputs:
            bsdf.inputs['Coat Weight'].default_value = 0.15
    return m


def hexpts(af):
    rc = af / math.sqrt(3)
    return [(af / 2, rc / 2), (0, rc), (-af / 2, rc / 2),
            (-af / 2, -rc / 2), (0, -rc), (af / 2, -rc / 2)]


def hex_prism_mesh(name, af, y0, y1, material, inner_af=None):
    """Hexagonal prism (or ring) with thickness along +Y; x/z in mm, y in m."""
    loops = [[(x * MM, z * MM) for x, z in hexpts(af)]]
    if inner_af:
        loops.append([(x * MM, z * MM) for x, z in hexpts(inner_af)])
    n = 6
    verts = []
    for y in (y0, y1):
        for lp in loops:
            for x, z in lp:
                verts.append((x, y, z))
    faces = []
    for li in range(len(loops)):
        base = li * n
        for i in range(n):
            j = (i + 1) % n
            faces.append((base + i, base + j, n + base + j, n + base + i))
    if inner_af:
        for yoff in (0, n):
            for i in range(n):
                j = (i + 1) % n
                faces.append((yoff + i, yoff + j, yoff + n + j, yoff + n + i))
    else:
        faces.append(tuple(range(n)))
        faces.append(tuple(range(n, 2 * n)))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    me.materials.append(material)
    return me


def box_mesh(name, center, size, material):
    cx, cy, cz = center
    sx, sy, sz = (s * 0.5 for s in size)
    verts = [(cx + dx * sx, cy + dy * sy, cz + dz * sz)
             for dz in (-1, 1) for dy in (-1, 1) for dx in (-1, 1)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6),
             (0, 2, 6, 4), (1, 5, 7, 3)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    me.materials.append(material)
    return me


def obj(mesh, name, location=(0, 0, 0), rotz=0.0):
    ob = bpy.data.objects.new(name, mesh)
    ob.location = location
    ob.rotation_euler[2] = rotz
    bpy.context.collection.objects.link(ob)
    return ob


def make_cable(material, plug_material):
    pts_mm = [(-4.5, 3.25, -24.0), (-10.0, 3.25, -24.0), (-18.0, 3.5, -24.0),
              (-28.0, 5.0, -25.0), (-42.0, 6.0, -26.0), (-60.0, 7.0, -28.0)]
    cu = bpy.data.curves.new('USBCable', 'CURVE')
    cu.dimensions = '3D'
    sp = cu.splines.new('BEZIER')
    sp.bezier_points.add(len(pts_mm) - 1)
    for bp, (x, y, z) in zip(sp.bezier_points, pts_mm):
        bp.co = (x * MM, R + y * MM, z * MM)
        bp.handle_left_type = bp.handle_right_type = 'AUTO'
    cu.bevel_depth = 1.4 * MM
    cu.bevel_resolution = 4
    cu.resolution_u = 24
    cu.materials.append(material)
    ob = bpy.data.objects.new('USBCable', cu)
    bpy.context.collection.objects.link(ob)
    for i, (x, y, z, ln) in enumerate(
            [(-10.0, 3.25, -24.0, 14.0), (-55.0, 6.7, -27.6, 10.0)]):
        m = box_mesh('CableOvermould%d' % i, (x * MM, R + y * MM, z * MM),
                     (ln * MM, 5.5 * MM, 10 * MM), plug_material)
        obj(m, 'CableOvermould%d' % i)
    return ob


def base_meshes(mats):
    ms = {}
    ms['ActivePcb'] = hex_prism_mesh('ActivePcb', AF_PCB, R, R + 1.6 * MM, mats['pcb'])
    y_front = R - (GAP + CARRIER_T) * MM
    y_rear = R - GAP * MM
    # Active target-facing patch and the selected 13 mm 5.8 GHz element.
    ms['Patch5G'] = hex_prism_mesh('Patch5G', AF_PATCH, R - COPPER * MM, R,
                                   mats['copper'])
    # Suspended annular carrier and its 42/22 mm 2.4 GHz ring.
    ms['AntennaCarrier'] = hex_prism_mesh(
        'AntennaCarrier', AF_PCB, y_front, y_rear, mats['pcb'],
        inner_af=CARRIER_IN)
    ms['Ring2G4'] = hex_prism_mesh(
        'Ring2G4', 42.0, y_front - COPPER * MM, y_front, mats['copper'],
        inner_af=22.0)
    # Housing shell in front of the carrier copper, and the rear shell.
    ms['FrontHousing'] = hex_prism_mesh(
        'FrontHousing', AF_HOUSE, y_front - COPPER * MM - 3.0 * MM,
        y_front - COPPER * MM, mats['petg'], inner_af=AF_PCB)
    ms['RearHousing'] = hex_prism_mesh(
        'RearHousing', AF_HOUSE, R + 1.6 * MM, R + 9.6 * MM, mats['petg'],
        inner_af=AF_PCB)
    ms['C5HR8'] = box_mesh('C5HR8', (22.2 * MM, R + 2.05 * MM, 0),
                           (6 * MM, 0.9 * MM, 6 * MM), mats['silicon'])
    ms['ExternalFlash'] = box_mesh(
        'ExternalFlash', (24.0 * MM, R + 2.0 * MM, -9.5 * MM),
        (5.3 * MM, 0.8 * MM, 5.3 * MM), mats['silicon'])
    ms['Selector2G'] = box_mesh('Selector2G', (18.2 * MM, R + 1.85 * MM, 0),
                                (1.1 * MM, 0.5 * MM, 1.1 * MM), mats['silicon'])
    ms['Selector5G'] = box_mesh('Selector5G', (18.2 * MM, R + 1.85 * MM, 8.0 * MM),
                                (1.1 * MM, 0.5 * MM, 1.1 * MM), mats['silicon'])
    ms['USBC'] = box_mesh('USBC', (0, R + 3.25 * MM, -24.0 * MM),
                          (8.94 * MM, 3.3 * MM, 9 * MM), mats['metal'])
    ms['Mag'] = box_mesh('Mag', (0, R + 2.1 * MM, 24.0 * MM),
                         (3 * MM, 1.0 * MM, 3 * MM), mats['mag'])
    ms['HBridge'] = box_mesh('HBridge', (-20.0 * MM, R + 2.375 * MM, 0),
                             (4.9 * MM, 1.55 * MM, 3.9 * MM), mats['bridge'])
    # Feed-transition markers: 5 GHz through the active board, 2.4 GHz across
    # the air gap to the carrier front.  These are concept pins, not routed
    # coax/via transitions.
    ms['Feed5GH'] = box_mesh('Feed5GH', (3.0 * MM, R + 0.8 * MM, 0),
                             (0.5 * MM, 1.45 * MM, 0.5 * MM), mats['gold'])
    ms['Feed5GV'] = box_mesh('Feed5GV', (0, R + 0.8 * MM, 3.0 * MM),
                             (0.5 * MM, 1.45 * MM, 0.5 * MM), mats['gold'])
    h2 = (R - (y_front - COPPER * MM))
    ms['Feed2GH'] = box_mesh('Feed2GH', (16.0 * MM, (R + y_front) / 2, 0),
                             (0.7 * MM, h2, 0.7 * MM), mats['gold'])
    ms['Feed2GV'] = box_mesh('Feed2GV', (0, (R + y_front) / 2, 16.0 * MM),
                             (0.7 * MM, h2, 0.7 * MM), mats['gold'])
    for i, (outer, inner) in enumerate(TX_LOOPS, 1):
        ms['TxCoil%d' % i] = hex_prism_mesh(
            'TxCoil%d' % i, outer, y_front - COPPER * MM, y_front,
            mats['copper'],
            inner_af=inner)
    for i, (outer, inner) in enumerate(RX5, 1):
        ms['RxLoop5Turn%d' % i] = hex_prism_mesh(
            'RxLoop5Turn%d' % i, outer, y_rear, y_rear + COPPER * MM,
            mats['copper'],
            inner_af=inner)
    return ms


def setup_scene(samples=64, res=(1600, 1000)):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.film_transparent = False
    sc.view_settings.exposure = -0.4
    sc.world = bpy.data.worlds.new('World')
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value = (0.015, 0.018, 0.022, 1)
    bg.inputs[1].default_value = 0.4
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for dev_type in ('OPTIX', 'CUDA', 'METAL'):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                gpu = [d for d in prefs.devices if d.type != 'CPU']
                if gpu:
                    for d in prefs.devices:
                        d.use = (d.type != 'CPU')
                    sc.cycles.device = 'GPU'
                    print('Using', dev_type, 'GPU', [d.name for d in gpu])
                    break
            except Exception as e:
                print('device', dev_type, 'error', e)
    except Exception as e:
        print('GPU setup skipped:', e)


def add_light(loc, energy, size=0.6, color=(1, 1, 1)):
    data = bpy.data.lights.new('Area', 'AREA')
    data.energy = energy
    data.size = size
    data.color = color
    ob = bpy.data.objects.new('Area', data)
    ob.location = loc
    ob.rotation_euler = (Vector((0, R, 0)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.collection.objects.link(ob)


def add_camera(loc, target=(0, R, 0), lens=50):
    data = bpy.data.cameras.new('Camera')
    data.lens = lens
    ob = bpy.data.objects.new('Camera', data)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = ob
    return ob


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def materials():
    return dict(
        pcb=mat('FR4', (0.012, 0.08, 0.04), 0.0, 0.55),
        copper=mat('Copper', (0.78, 0.30, 0.07), 1.0, 0.25),
        petg=mat('PETG', (0.22, 0.25, 0.29), 0.0, 0.40, 0.0),
        silicon=mat('Silicon', (0.015, 0.015, 0.018), 0.0, 0.35),
        metal=mat('Shield', (0.55, 0.58, 0.62), 1.0, 0.3),
        black=mat('Rubber', (0.006, 0.006, 0.008), 0.0, 0.7),
        plug=mat('Plug', (0.02, 0.02, 0.025), 0.0, 0.45),
        gold=mat('Gold', (0.9, 0.65, 0.2), 1.0, 0.25),
        mag=mat('MagPackage', (0.45, 0.30, 0.12), 0.8, 0.30),
        bridge=mat('MagBridge', (0.08, 0.10, 0.13), 0.3, 0.40),
    )


def rear_scene(outdir):
    clear_scene()
    mats = materials()
    ms = base_meshes(mats)
    for name, mesh in ms.items():
        obj(mesh, name)
    make_cable(mats['black'], mats['plug'])
    setup_scene(samples=80)
    add_light((0.35, R + 0.32, 0.32), 55, 1.0, (1.0, 0.95, 0.88))
    add_light((-0.35, R + 0.18, 0.20), 35, 0.8, (0.78, 0.87, 1.0))
    add_light((0.0, R + 0.30, -0.32), 25, 0.7, (1.0, 0.9, 0.8))
    add_camera((0.30, R + 0.25, 0.16), (0.0, R, 0.0), lens=100)
    bpy.context.scene.render.filepath = os.path.join(outdir, 'sawaiz_c5_60_module_rear.png')
    bpy.ops.render.render(write_still=True)


def front_scene(outdir):
    clear_scene()
    mats = materials()
    ms = base_meshes(mats)
    # Open the target-facing side: remove the front housing so the 42/22 ring
    # and TX coils on the suspended carrier are visible, with the 13 mm patch
    # seen through the carrier aperture.  This is not the as-built face.
    for name, mesh in ms.items():
        if name == 'FrontHousing':
            continue
        obj(mesh, name)
    setup_scene(samples=80)
    bpy.context.scene.view_settings.exposure = -0.8
    add_light((0.28, R - 0.28, 0.20), 32, 0.9, (1.0, 0.95, 0.88))
    add_light((-0.30, R - 0.20, 0.10), 22, 0.8, (0.78, 0.87, 1.0))
    add_light((0.0, R - 0.25, -0.30), 16, 0.7, (1.0, 0.9, 0.8))
    add_camera((0.135, R - 0.235, 0.105), (0.0, R - 0.006, 0.006), lens=85)
    bpy.context.scene.render.filepath = os.path.join(outdir, 'sawaiz_c5_60_module_front.png')
    bpy.ops.render.render(write_still=True)


def carrier_scene(outdir):
    """Internal carrier view from the active-board side, showing the RX turns."""
    clear_scene()
    mats = materials()
    ms = base_meshes(mats)
    keep = ('AntennaCarrier', 'Ring2G4', 'TxCoil1', 'TxCoil2', 'TxCoil3',
            'RxLoop5Turn1', 'RxLoop5Turn2', 'RxLoop5Turn3', 'RxLoop5Turn4',
            'RxLoop5Turn5', 'Feed2GH', 'Feed2GV')
    for name, mesh in ms.items():
        if name in keep:
            obj(mesh, name)
    setup_scene(samples=80)
    bpy.context.scene.view_settings.exposure = -0.8
    add_light((0.25, R + 0.10, 0.18), 50, 0.9, (1.0, 0.95, 0.88))
    add_light((-0.28, R + 0.12, 0.08), 32, 0.8, (0.78, 0.87, 1.0))
    add_camera((0.11, R + 0.10, 0.07), (0.0, R - 0.005, 0.0), lens=85)
    bpy.context.scene.render.filepath = os.path.join(outdir, 'sawaiz_c5_60_carrier_rear.png')
    bpy.ops.render.render(write_still=True)


def ring_scene(outdir):
    clear_scene()
    mats = materials()
    ms = base_meshes(mats)
    names_ = list(ms)
    for k in range(N):
        ang = 2 * math.pi * k / N
        for name in names_:
            obj(ms[name], '%s_%d' % (name, k), (0, 0, 0), ang)
    setup_scene(samples=40, res=(1700, 1100))
    add_light((0.8, 0.5, 0.9), 140, 1.5, (1.0, 0.95, 0.88))
    add_light((-0.8, 0.6, 0.25), 90, 1.3, (0.78, 0.87, 1.0))
    add_light((0.0, 0.2, -0.9), 50, 1.0, (1.0, 0.9, 0.8))
    add_camera((-0.36, 0.36, 0.30), (0, 0, 0.0), lens=40)
    bpy.context.scene.render.filepath = os.path.join(outdir, 'sawaiz_c5_60_desktop_ring.png')
    bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    outdir = argv[0] if argv else os.path.join(os.path.dirname(__file__), 'renders')
    which = argv[1] if len(argv) > 1 else 'rear'
    os.makedirs(outdir, exist_ok=True)
    if which == 'rear':
        rear_scene(outdir)
    elif which == 'front':
        front_scene(outdir)
    elif which == 'carrier':
        carrier_scene(outdir)
    elif which == 'ring':
        ring_scene(outdir)
    else:
        raise SystemExit('unknown mode ' + which)
