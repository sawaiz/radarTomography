"""Illustrative Blender render of the 64 x 32 full-body SAWAIZ concept.

Build:
  blender -b -P blender/sawaiz_fullbody_renders.py -- /tmp/fullbody_raw.png
  .venv/bin/python blender/caption_fullbody.py /tmp/fullbody_raw.png \
      renders/sawaiz_fullbody_64x32_concept.png

This is a lightweight visualisation, not the detailed A16 CAD: each node is a
simplified hexagonal housing with a gold ring and a cyan feed marker, and a
stylised mannequin stands inside. A front sector is hidden only for the render
cut-away; the geometry estimate contains all 2048 nodes.
"""
import bpy
import bmesh
import math
import os
import sys
from mathutils import Vector


MM = 0.001
N_RING = 64
ROWS = 32
NODES = N_RING * ROWS
PITCH = 64.4
R_FRONT = PITCH / (2.0 * math.sin(math.pi / N_RING))
R_PCB = R_FRONT + 16.37
R_REAR = R_PCB + 13.6
ROW_PITCH = PITCH * math.sqrt(3.0) / 2.0
HEX_CIRCUMRADIUS = PITCH / math.sqrt(3.0)
CAMERA = (1.25, -3.30, 0.55)
CAMERA_TARGET = (0.0, 0.0, 0.02)
CAMERA_AZIMUTH = math.atan2(CAMERA[1], CAMERA[0])
CUT_HALF_ANGLE = math.radians(68.0)


def material(name, color, metallic=0.0, roughness=0.5, emission=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get('Principled BSDF')
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (*color, 1)
        bsdf.inputs['Metallic'].default_value = metallic
        bsdf.inputs['Roughness'].default_value = roughness
        if emission:
            for key in ('Emission Color', 'Emission'):
                if key in bsdf.inputs:
                    bsdf.inputs[key].default_value = (*emission[:3], 1)
                    break
            if 'Emission Strength' in bsdf.inputs:
                bsdf.inputs['Emission Strength'].default_value = emission[3]
    return m


def hex_points(af):
    rc = af / math.sqrt(3.0)
    return [
        (af * 0.5, rc * 0.5), (0, rc), (-af * 0.5, rc * 0.5),
        (-af * 0.5, -rc * 0.5), (0, -rc), (af * 0.5, -rc * 0.5),
    ]


def hex_prism(name, af, r0_mm, r1_mm, mat, inner_af=None):
    """Hexagonal plate/prism extruded radially; local +Y is outward."""
    loops = [[(x * MM, z * MM) for x, z in hex_points(af)]]
    if inner_af is not None:
        loops.append([(x * MM, z * MM) for x, z in hex_points(inner_af)])
    n = 6
    verts = []
    for y in (r0_mm * MM, r1_mm * MM):
        for lp in loops:
            for x, z in lp:
                verts.append((x, y, z))
    faces = []
    for li in range(len(loops)):
        base = li * n
        for i in range(n):
            j = (i + 1) % n
            faces.append((base + i, base + j, n + base + j, n + base + i))
    if inner_af is None:
        faces += [tuple(range(n)), tuple(range(n, 2 * n))]
    else:
        off = n
        for i in range(n):
            j = (i + 1) % n
            faces += [
                (i, j, j + off, i + off),
                (i + n, j + n, j + n + off, i + n + off),
            ]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    return me


def add_uv_sphere(name, location, scale, mat, segments=40, rings=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings,
                                        radius=1.0, location=location)
    ob = bpy.context.object
    ob.name = name
    ob.scale = scale
    ob.data.materials.append(mat)
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def add_capsule(name, start, end, radius, mat):
    a, b = Vector(start), Vector(end)
    mid = (a + b) * 0.5
    direction = b - a
    length = direction.length
    bpy.ops.mesh.primitive_cone_add(
        vertices=32, radius1=radius * 0.92, radius2=radius,
        depth=length, location=mid,
    )
    ob = bpy.context.object
    ob.name = name
    ob.rotation_euler = direction.to_track_quat('Z', 'Y').to_euler()
    ob.data.materials.append(mat)
    for p in ob.data.polygons:
        p.use_smooth = True
    add_uv_sphere(name + 'A', a, (radius,) * 3, mat, 32, 16)
    add_uv_sphere(name + 'B', b, (radius,) * 3, mat, 32, 16)
    return ob


def mannequin(mat):
    # A neutral mannequin, not a patient or anatomical model.
    add_capsule('Neck', (0, 0, .61), (0, 0, .69), .058, mat)
    add_uv_sphere('Head', (0, .008, .79), (.093, .104, .119), mat)
    add_uv_sphere('ShoulderGirdle', (0, 0, .555), (.245, .115, .105), mat)
    add_uv_sphere('Chest', (0, .002, .36), (.225, .135, .265), mat)
    add_uv_sphere('Abdomen', (0, .0, .10), (.195, .12, .21), mat)
    add_uv_sphere('Pelvis', (0, 0, -.085), (.185, .13, .16), mat)
    for side, tag in ((-1, 'L'), (1, 'R')):
        add_capsule('UpperArm' + tag, (side * .232, 0, .54),
                    (side * .284, .01, .30), .057, mat)
        add_capsule('Forearm' + tag, (side * .284, .01, .30),
                    (side * .296, .015, .055), .046, mat)
        add_uv_sphere('Hand' + tag, (side * .30, .018, .02),
                      (.038, .028, .065), mat)
        add_capsule('Thigh' + tag, (side * .10, 0, -.09),
                    (side * .118, .005, -.44), .084, mat)
        add_capsule('Calf' + tag, (side * .118, .005, -.44),
                    (side * .12, 0, -.80), .061, mat)
        add_uv_sphere('Foot' + tag, (side * .12, -.055, -.845),
                      (.075, .14, .045), mat)
    add_uv_sphere('Skull', (0, .005, .81), (.094, .106, .103), mat)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def setup_scene(samples, resolution, preview=False):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = resolution
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.film_transparent = False
    sc.view_settings.exposure = 0.15
    sc.world = bpy.data.worlds.new('World')
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value = (0.004, 0.009, 0.018, 1)
    bg.inputs[1].default_value = 0.22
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


def area_light(location, target, energy, size, color):
    data = bpy.data.lights.new('Area', 'AREA')
    data.energy = energy
    data.size = size
    data.color = color
    ob = bpy.data.objects.new('Area', data)
    ob.location = location
    ob.rotation_euler = (Vector(target) - Vector(location)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.collection.objects.link(ob)


def add_camera(location, target, lens):
    data = bpy.data.cameras.new('Camera')
    data.lens = lens
    ob = bpy.data.objects.new('Camera', data)
    ob.location = location
    ob.rotation_euler = (Vector(target) - Vector(location)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = ob
    return ob


def build_scene(samples=64, res=(1600, 2000)):
    clear_scene()
    housing = material('Node housing', (0.018, 0.075, 0.085), 0.35, 0.38)
    bezel = material('Bezel', (0.045, 0.15, 0.16), 0.5, 0.32)
    signal = material('Aperture', (0.80, 0.28, 0.055), 0.85, 0.28,
                      emission=(1.0, 0.23, 0.035, 0.6))
    led = material('Node marker', (0.04, 0.85, 0.78), 0.1, 0.22,
                   emission=(0.10, 0.95, 0.8, 2.1))
    skin = material('Mannequin', (0.52, 0.31, 0.20), 0.0, 0.38)
    stage = material('Stage', (0.012, 0.022, 0.035), 0.5, 0.26)
    trim = material('Stage trim', (0.025, 0.35, 0.35), 0.5, 0.25,
                    emission=(0.03, 0.30, 0.32, 0.6))

    # One linked mesh is reused by all node objects.
    shell_mesh = hex_prism('shell', PITCH, R_FRONT + 1.6, R_REAR, housing,
                           inner_af=48.0)
    # The bezel has a 48 mm opening so the 42/22 mm ring is visible from the
    # bore, as on the real A16 stack.
    bezel_mesh = hex_prism('bezel', PITCH, R_FRONT, R_FRONT + 1.6, bezel,
                           inner_af=48.0)
    signal_mesh = hex_prism('signal', 42.0, R_FRONT + 0.05, R_FRONT + 0.8, signal,
                            inner_af=22.0)
    led_mesh = hex_prism('led', 10.0, R_FRONT - 0.4, R_FRONT + 0.4, led)

    visible = hidden = 0
    for row in range(ROWS):
        z = (row - (ROWS - 1) / 2.0) * ROW_PITCH * MM
        offset = (math.pi / N_RING) if row % 2 else 0.0
        for k in range(N_RING):
            az = 2.0 * math.pi * k / N_RING + offset
            # Remove a wide sector aimed at the camera so the mannequin and
            # inward-facing apertures are visible.  This is a render cut-away
            # only; every node is still present in the geometry estimate.
            # Local +Y is the outward module axis: rotating by az points it to
            # (x, y) = (-sin az, cos az), i.e. azimuth az + 90 degrees.
            outward = az + math.pi / 2.0
            delta = (outward - CAMERA_AZIMUTH + math.pi) % (2.0 * math.pi) - math.pi
            is_hidden = abs(delta) < CUT_HALF_ANGLE
            for mesh, name in ((shell_mesh, 'Shell'), (bezel_mesh, 'Bezel'),
                               (signal_mesh, 'Ring'), (led_mesh, 'Marker')):
                ob = bpy.data.objects.new(f'{name}_{row}_{k}', mesh)
                ob.rotation_euler[2] = az
                ob.location[2] = z
                bpy.context.collection.objects.link(ob)
                if is_hidden:
                    ob.hide_render = True
            if is_hidden:
                hidden += 1
            else:
                visible += 1
    assert visible + hidden == NODES
    print('nodes', NODES, 'visible in cutaway', visible, 'hidden', hidden)

    before = set(bpy.data.objects)
    mannequin(skin)
    # Scale the 1.80 m figure about the platform top so that the 32-row
    # (1.80 m outer) array contains it; this is a stylised 1.73 m mannequin.
    z0 = -0.915 + 0.055 / 2.0
    figure_scale = 0.96
    for ob in set(bpy.data.objects) - before:
        ob.location.z = z0 + (ob.location.z - z0) * figure_scale
        ob.scale = tuple(component * figure_scale for component in ob.scale)
    # Round platform and a low service plinth.
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=0.83, depth=0.055,
                                        location=(0, 0, -0.915))
    plinth = bpy.context.object
    plinth.name = 'Platform'
    plinth.data.materials.append(stage)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.79, minor_radius=0.008,
                                     major_segments=128, minor_segments=12,
                                     location=(0, 0, -0.885))
    rim = bpy.context.object
    rim.name = 'Platform indicator'
    rim.data.materials.append(trim)

    area_light((1.7, -2.9, 2.5), (0, 0, 0.0), 780, 2.6, (0.80, 0.91, 1.0))
    area_light((-2.2, -1.4, 0.9), (0, 0, 0.0), 430, 2.2, (1.0, 0.57, 0.32))
    area_light((0.5, 2.3, 1.6), (0, 0, 0.1), 550, 2.0, (0.35, 0.75, 1.0))
    area_light((0.0, 0.0, 2.5), (0, 0, 0.0), 185, 1.2, (0.58, 0.95, 0.92))
    add_camera(CAMERA, CAMERA_TARGET, 52)
    setup_scene(samples, res)
    # Keep the camera's vertical axis upright for a stable portrait composition.
    cam = bpy.context.scene.camera
    cam.rotation_euler[1] = 0


if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    out = argv[0] if argv else '/tmp/sawaiz_fullbody_64x32_raw.png'
    preview = len(argv) > 1 and argv[1] == 'preview'
    os.makedirs(os.path.dirname(out), exist_ok=True)
    build_scene(samples=20 if preview else 64,
                res=(800, 1000) if preview else (1600, 2000))
    bpy.context.scene.render.filepath = os.path.abspath(out)
    bpy.ops.render.render(write_still=True)
