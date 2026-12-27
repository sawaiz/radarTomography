"""Blender (5.x) renders for the HEX-A1b refined module/ring.

Build with Blender command line:
  blender -b -P blender/hex_a1b_renders.py -- <out_dir> [detail|cutaway|exploded|sector|full]
Units: metres.  The model matches the A1b SolidCraft dimensions:
60 mm housing, 56 mm PCB, 31.1 mm patches, 6 mm gap, 48 nodes x 23 rows,
ring radius 457.70 mm, pitch 51.9615 mm, USB-C on the rear face with a mating
axis tangent (-X) to the ring and a cable slot in the rear housing.
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector

MM = 0.001
R = 60.0 / (2 * math.tan(math.pi / 48)) * MM      # 0.457701 m
PITCH = 51.9615 * MM
ROWS = 23
NODES = 48
AF_HOUSE, AF_PCB, AF_PATCH = 60.0, 56.0, 31.1
GAP = 6.0
TSP = 1.6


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
    """Hexagonal prism (or ring if inner_af) with thickness along +Y."""
    loop_out = [(x * MM, z * MM) for x, z in hexpts(af)]
    loops = [loop_out]
    if inner_af:
        loops.append([(x * MM, z * MM) for x, z in hexpts(inner_af)])
    n = 6
    verts = []
    for y in (y0, y1):
        for lp in loops:
            for x, z in lp:
                verts.append((x, y, z))
    faces = []
    # each loop side
    for li in range(len(loops)):
        base = li * n
        for i in range(n):
            j = (i + 1) % n
            faces.append((base + i, base + j, n + base + j, n + base + i))
    if inner_af:
        # bottom/top annuli between outer and inner loops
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
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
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
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    me.materials.append(material)
    return me


def obj(mesh, name, location=(0, 0, 0), rotz=0.0):
    ob = bpy.data.objects.new(name, mesh)
    ob.location = location
    ob.rotation_euler[2] = rotz
    bpy.context.collection.objects.link(ob)
    return ob


def boolean_cut(ob, cutter):
    mod = ob.modifiers.new('cutaway', 'BOOLEAN')
    mod.operation = 'DIFFERENCE'
    mod.object = cutter
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=mod.name)


def make_cable(material, plug_material):
    pts_mm = [(-4.5, 3.25, -24.0), (-10.0, 3.25, -24.0), (-18.0, 3.5, -24.0),
              (-28.0, 5.0, -25.0), (-42.0, 6.0, -26.0), (-60.0, 7.0, -28.0)]
    cu = bpy.data.curves.new('USBCable', 'CURVE')
    cu.dimensions = '3D'
    sp = cu.splines.new('BEZIER')
    sp.bezier_points.add(len(pts_mm) - 1)
    for bp, (x, y, z) in zip(sp.bezier_points, pts_mm):
        bp.co = (x * MM, (R + y * MM), z * MM)
        bp.handle_left_type = bp.handle_right_type = 'AUTO'
    cu.bevel_depth = 1.4 * MM
    cu.bevel_resolution = 4
    cu.resolution_u = 24
    cu.materials.append(material)
    ob = bpy.data.objects.new('USBCable', cu)
    bpy.context.collection.objects.link(ob)
    # plug overmould near the module end and a second ferrule at the far end
    for i, (x, y, z, ln) in enumerate([(-10.0, 3.25, -24.0, 14.0), (-55.0, 6.7, -27.6, 10.0)]):
        m = box_mesh('CableOvermould%d' % i, (x * MM, R + y * MM, z * MM),
                     (ln * MM, 5.5 * MM, 10 * MM), plug_material)
        obj(m, 'CableOvermould%d' % i)
    return ob


def base_meshes(mats):
    ms = {}
    ms['ActivePcb'] = hex_prism_mesh('ActivePcb', AF_PCB, R, R + 1.6 * MM, mats['pcb'])
    ms['DrivenPatch'] = hex_prism_mesh('DrivenPatch', AF_PATCH, R - 0.035 * MM, R, mats['copper'])
    yp = R - (0.035 + GAP + 0.035) * MM
    ms['PassivePatch'] = hex_prism_mesh('PassivePatch', AF_PATCH, yp, yp + 0.035 * MM, mats['copper'])
    ms['PassivePcb'] = hex_prism_mesh('PassivePcb', AF_PCB,
                                      R - (0.035 + GAP + 0.035 + TSP) * MM,
                                      R - (0.035 + GAP + 0.035) * MM, mats['pcb'])
    ms['FrontHousing'] = hex_prism_mesh('FrontHousing', AF_HOUSE,
                                        R - (0.035 + GAP + 0.035 + TSP + 3) * MM,
                                        R - (0.035 + GAP + 0.035 + TSP) * MM,
                                        mats['petg'], inner_af=AF_PCB)
    ms['RearHousing'] = hex_prism_mesh('RearHousing', AF_HOUSE, R + 1.6 * MM,
                                       R + 9.6 * MM, mats['petg'], inner_af=AF_PCB)
    ms['Radio'] = box_mesh('Radio', ((AF_PCB + AF_PATCH) / 4 * MM, R + 2.05 * MM, 0),
                           (5 * MM, 0.9 * MM, 5 * MM), mats['silicon'])
    ms['Selector'] = box_mesh('Selector', (18.2 * MM, R + 1.85 * MM, 0),
                              (1.1 * MM, 0.5 * MM, 1.1 * MM), mats['silicon'])
    ms['USBC'] = box_mesh('USBC', (0, R + 3.25 * MM, -24.0 * MM),
                          (8.94 * MM, 3.3 * MM, 9 * MM), mats['metal'])
    ms['USBCPort'] = box_mesh('USBCPort', (-4.5 * MM, R + 3.25 * MM, -24.0 * MM),
                              (0.5 * MM, 1.2 * MM, 6.5 * MM), mats['black'])
    # Cut the cable/plug slot into the rear housing mesh once; linked ring copies inherit it.
    rear = obj(ms['RearHousing'], 'RearHousingSlotSource')
    cut = obj(box_mesh('RearSlotCutter', (-16.5 * MM, R + 5.0 * MM, -24.0 * MM),
                       (6.5 * MM, 8 * MM, 10 * MM), mats['black']), 'RearSlotCutter')
    boolean_cut(rear, cut)
    ms['RearHousing'] = rear.data
    bpy.data.objects.remove(cut, do_unlink=True)
    bpy.data.objects.remove(rear, do_unlink=True)
    return ms


def setup_scene(mats, samples=64, res=(1600, 1000)):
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
    # GPU if available
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for dev_type in ('OPTIX', 'CUDA'):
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
    bpy.context.collection.objects.link(ob)
    bpy.context.scene.camera = ob
    return ob


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def detail_scene(outdir, cutaway=False):
    clear_scene()
    mats = dict(pcb=mat('FR4', (0.012, 0.08, 0.04), 0.0, 0.55),
                copper=mat('Copper', (0.78, 0.30, 0.07), 1.0, 0.25),
                petg=mat('PETG', (0.22, 0.25, 0.29), 0.0, 0.40, 0.0),
                silicon=mat('Silicon', (0.015, 0.015, 0.018), 0.0, 0.35),
                metal=mat('Shield', (0.55, 0.58, 0.62), 1.0, 0.3),
                black=mat('Rubber', (0.006, 0.006, 0.008), 0.0, 0.7),
                plug=mat('Plug', (0.02, 0.02, 0.025), 0.0, 0.45),
                gold=mat('Gold', (0.9, 0.65, 0.2), 1.0, 0.25))
    ms = base_meshes(mats)
    objs = {}
    for name, mesh in ms.items():
        objs[name] = obj(mesh, name)
    # USB-C cable
    make_cable(mats['black'], mats['plug'])
    if cutaway:
        # Cut the right/front half of the passive stack and housing, and the
        # right half of the rear housing, leaving the active PCB, radio and
        # cable visible.
        cmesh = box_mesh('CutFront', (50 * MM, R - 20 * MM, 50 * MM),
                         (120 * MM, 120 * MM, 120 * MM), mats['black'])
        cutter = obj(cmesh, 'CutFront')
        for n in ('FrontHousing', 'PassivePcb', 'PassivePatch'):
            boolean_cut(objs[n], cutter)
        bpy.data.objects.remove(cutter, do_unlink=True)
    setup_scene(mats, samples=96 if cutaway else 80)
    add_light((0.35, R - 0.28, 0.32), 55, 1.0, (1.0, 0.95, 0.88))
    add_light((-0.35, R - 0.10, 0.20), 35, 0.8, (0.78, 0.87, 1.0))
    add_light((0.0, R - 0.25, -0.32), 25, 0.7, (1.0, 0.9, 0.8))
    if cutaway:
        add_camera((0.135, R - 0.265, 0.115), (0.0, R - 0.004, -0.006), lens=70)
        name = 'hex_a1b_module_cutaway.png'
    else:
        add_camera((0.30, R - 0.25, 0.16), (0.0, R, 0.0), lens=60)
        name = 'hex_a1b_module.png'
    bpy.context.scene.render.filepath = os.path.join(outdir, name)
    bpy.ops.render.render(write_still=True)


def exploded_scene(outdir):
    clear_scene()
    mats = dict(pcb=mat('FR4', (0.012, 0.08, 0.04), 0.0, 0.55),
                copper=mat('Copper', (0.78, 0.30, 0.07), 1.0, 0.25),
                petg=mat('PETG', (0.22, 0.25, 0.29), 0.0, 0.40),
                silicon=mat('Silicon', (0.015, 0.015, 0.018), 0.0, 0.35),
                metal=mat('Shield', (0.55, 0.58, 0.62), 1.0, 0.3),
                black=mat('Rubber', (0.006, 0.006, 0.008), 0.0, 0.7),
                plug=mat('Plug', (0.02, 0.02, 0.025), 0.0, 0.45),
                gold=mat('Gold', (0.9, 0.65, 0.2), 1.0, 0.25))
    ms = base_meshes(mats)
    # layer groups and Y offsets (mm); front is -Y, radio/rear is +Y
    groups = [('FrontHousing', -66), ('PassivePatch', -50), ('PassivePcb', -35),
              ('DrivenPatch', -18), ('ActivePcb', 0), ('Radio', 12), ('Selector', 12),
              ('RearHousing', 30), ('USBC', 12), ('USBCPort', 12)]
    for name, off in groups:
        obj(ms[name], name, (0, off * MM, 0))
    setup_scene(mats, samples=80, res=(1600, 1000))
    add_light((0.35, R - 0.30, 0.35), 60, 1.0, (1.0, 0.95, 0.88))
    add_light((-0.4, R - 0.15, 0.2), 40, 0.8, (0.78, 0.87, 1.0))
    add_camera((0.32, R - 0.36, 0.22), (0.0, R - 0.0, 0.0), lens=65)
    bpy.context.scene.render.filepath = os.path.join(outdir, 'hex_a1b_module_exploded.png')
    bpy.ops.render.render(write_still=True)


def ring_scene(outdir, full=False):
    clear_scene()
    mats = dict(pcb=mat('FR4', (0.012, 0.08, 0.04), 0.0, 0.55),
                copper=mat('Copper', (0.78, 0.30, 0.07), 1.0, 0.25),
                petg=mat('PETG', (0.68, 0.72, 0.76), 0.0, 0.32),
                silicon=mat('Silicon', (0.015, 0.015, 0.018), 0.0, 0.35),
                metal=mat('Shield', (0.55, 0.58, 0.62), 1.0, 0.3),
                black=mat('Rubber', (0.006, 0.006, 0.008), 0.0, 0.7),
                plug=mat('Plug', (0.02, 0.02, 0.025), 0.0, 0.45),
                gold=mat('Gold', (0.9, 0.65, 0.2), 1.0, 0.25))
    ms = base_meshes(mats)
    cols = -4 if not full else 0
    col_count = 8 if not full else NODES
    rows = 3 if not full else ROWS
    for r in range(rows):
        z = (r - (rows - 1) / 2) * PITCH
        off = math.pi / 48 if r % 2 else 0.0
        for k in range(col_count):
            kk = k if full else k - 4
            ang = 2 * math.pi * kk / NODES + off
            for name in ('ActivePcb', 'DrivenPatch', 'PassivePatch', 'PassivePcb',
                         'FrontHousing', 'RearHousing', 'Radio', 'Selector', 'USBC'):
                if full and name in ('PassivePcb', 'FrontHousing', 'PassivePatch'):
                    continue
                obj(ms[name], '%s_%d_%d' % (name, r, k), (0, 0, z), ang)
    # one USB-C cable from the central module of the sector (or one full-ring node)
    if not full:
        # temporary cable at the module in row 1, k=4 (azimuth 0, z=0)
        make_cable(mats['black'], mats['plug'])
    setup_scene(mats, samples=48, res=((1100, 1400) if full else (1600, 1000)))
    add_light((0.5, 0.35, 0.6), 120, 1.4, (1.0, 0.95, 0.88))
    add_light((-0.6, 0.45, 0.2), 80, 1.2, (0.78, 0.87, 1.0))
    add_light((0.0, 0.2, -0.7), 45, 1.0, (1.0, 0.9, 0.8))
    if full:
        add_camera((-1.35, 1.35, 0.9), (0, 0, 0.0), lens=35)
        name = 'hex_a1b_full_ring.png'
    else:
        add_camera((-0.55, 1.00, 0.32), (0.0, R, 0.02), lens=50)
        name = 'hex_a1b_ring_sector.png'
    bpy.context.scene.render.filepath = os.path.join(outdir, name)
    bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    outdir = argv[0] if argv else os.path.join(os.path.dirname(__file__), 'renders')
    which = argv[1] if len(argv) > 1 else 'detail'
    os.makedirs(outdir, exist_ok=True)
    if which == 'cutaway':
        detail_scene(outdir, cutaway=True)
    elif which == 'detail':
        detail_scene(outdir, cutaway=False)
    elif which == 'exploded':
        exploded_scene(outdir)
    elif which == 'sector':
        ring_scene(outdir, full=False)
    elif which == 'full':
        ring_scene(outdir, full=True)
    else:
        raise SystemExit('unknown mode ' + which)
