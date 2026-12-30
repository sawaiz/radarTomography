"""Compare the 2.4 GHz and 915 MHz torso reconstructions in Blender.

The attenuation shells use one shared level, 0.55 Np per 100 mm, so a larger
shell means the inversion spread loss farther. Each change blob is half of
that band's own maximum: the two bands are not in the same physical units.
The cyan sphere is the 30 mm inclusion. The small marker is the reconstructed
peak.
"""
import bpy
import itertools
import sys
from pathlib import Path

import numpy as np
from mathutils import Vector

root = Path(__file__).resolve().parents[1]
out = root / "results/tomography/night1230/vector"
preview = "preview" in sys.argv
loss = np.load(out / "rust32_loss.npz")
change = np.load(out / "rust32.npz")
density = np.load(root / "results/tomography/night1230/long/density.npz")
axes_loss = (density["x"].astype(float), density["y"].astype(float), density["z"].astype(float))
grid = change["grid"].astype(float)
TRUE = np.array([79.0, 12.0, 0.0])
LEVEL = 0.55

bands = [
    ("2.400–2.480 GHz", loss["high"], change["highboth"], (0.96, 0.46, 0.16), -0.78),
    ("735–1,095 MHz", loss["sub"], change["subboth"], (0.28, 0.62, 0.98), 0.0),
    ("Both bands", loss["high"], change["joint"], (0.78, 0.86, 0.42), 0.78),
]

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 8 if preview else 48
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 4
scene.render.resolution_x = 1200 if preview else 2400
scene.render.resolution_y = 760 if preview else 1500
scene.render.resolution_percentage = 100
scene.view_settings.view_transform = "AgX"
scene.world = bpy.data.worlds.new("Night")
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.012, 0.018, 0.028, 1)
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    if any(d.type == "METAL" for d in prefs.devices):
        for d in prefs.devices:
            d.use = d.type == "METAL"
        scene.cycles.device = "GPU"
except Exception:
    pass


def material(name, rgb, opacity=1.0, glow=0.0, rough=0.35):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = "BLENDED" if opacity < 1 else "DITHERED"
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*rgb, 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Alpha"].default_value = opacity
    bsdf.inputs["Emission Color"].default_value = (*rgb, 1)
    bsdf.inputs["Emission Strength"].default_value = glow
    return m


def mesh(name, verts, faces, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    obj = bpy.data.objects.new(name, me)
    scene.collection.objects.link(obj)
    me.materials.append(mat)
    for poly in me.polygons:
        poly.use_smooth = True
    return obj


def isosurface(volume, level, axes, shift, mat, keep=None):
    shifts = np.array(list(itertools.product((0, 1), repeat=3)))
    grid_idx = np.indices(np.array(volume.shape) - 1).reshape(3, -1).T
    ids = grid_idx[:, None, :] + shifts
    vals = volume[tuple(ids.transpose(2, 0, 1))]
    good = (vals.min(1) < level) & (vals.max(1) >= level)
    ids, vals = ids[good], vals[good]
    if len(ids) == 0:
        return None
    tris = []
    for tet in [(0, 1, 3, 7), (0, 3, 2, 7), (0, 2, 6, 7), (0, 6, 4, 7), (0, 4, 5, 7), (0, 5, 1, 7)]:
        signed = vals[:, tet] - level
        codes = (signed >= 0) @ np.array([1, 2, 4, 8])
        for code in range(1, 15):
            use = codes == code
            if not use.any():
                continue
            corners = ids[use][:, tet].astype(float)
            signed_use = signed[use]
            hi = [j for j in range(4) if code & (1 << j)]
            lo = [j for j in range(4) if j not in hi]

            def edge(i, j):
                t = signed_use[:, i] / (signed_use[:, i] - signed_use[:, j])
                return corners[:, i] + t[:, None] * (corners[:, j] - corners[:, i])

            points = [edge(i, j) for i in hi for j in lo]
            tris.append(np.stack(points[:3], axis=1))
            if len(points) == 4:
                tris.append(np.stack([points[1], points[3], points[2]], axis=1))
    xyz = np.concatenate(tris)
    flat = xyz.reshape(-1, 3)
    world = np.empty_like(flat)
    for axis, samples in enumerate(axes):
        i0 = np.clip(np.floor(flat[:, axis]).astype(int), 0, len(samples) - 2)
        t = np.clip(flat[:, axis] - i0, 0, 1)
        world[:, axis] = (1 - t) * samples[i0] + t * samples[i0 + 1]
    world = world.reshape(xyz.shape) / 1000.0
    world[:, :, 0] += shift
    if keep is not None:
        center = world.mean(1)
        world = world[keep(center)]
        if len(world) == 0:
            return None
    verts, faces = np.unique(np.round(world.reshape(-1, 3), 5), axis=0, return_inverse=True)
    return mesh(mat.name, verts.tolist(), faces.reshape(-1, 3).tolist(), mat)


def ball(name, point_mm, radius, mat, shift):
    point = (point_mm / 1000.0) + np.array([shift, 0, 0])
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=radius, location=point.tolist())
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    return obj


shell = material("Body outline", (0.72, 0.78, 0.82), 0.10, 0.02)
truth_mat = material("Inclusion", (0.15, 1.0, 0.92), 1.0, 2.4, 0.2)
peak_mat = material("Reconstructed peak", (1.0, 0.82, 0.15), 1.0, 3.0, 0.15)
deck = material("Deck", (0.04, 0.05, 0.07), 1.0, 0.0, 0.5)

for name, atten, delta, color, shift in bands:
    shell_mat = material(name + " loss", color, 0.38, 0.12)
    change_mat = material(name + " change", tuple(min(1, c * 1.3) for c in color), 0.34, 0.45, 0.18)
    # Open the near side so the inclusion and the peak are visible.
    isosurface(atten, LEVEL, axes_loss, shift, shell_mat, keep=lambda c: c[:, 1] < 0.02)
    isosurface(density["conductivity"], 0.35, axes_loss, shift, shell, keep=lambda c: c[:, 1] < 0.02)
    change_axes = (grid, grid, grid)
    isosurface(delta, 0.72 * delta.max(), change_axes, shift, change_mat)
    ij = np.unravel_index(delta.argmax(), delta.shape)
    peak = np.array([grid[i] for i in ij])
    for marker in (
        ball(name + " truth", TRUE, 0.018, truth_mat, shift),
        ball(name + " peak", peak, 0.020, peak_mat, shift),
    ):
        marker.visible_shadow = False
    link = bpy.data.curves.new(name + " miss", "CURVE")
    link.dimensions = "3D"
    link.bevel_depth = 0.0045
    link.bevel_resolution = 3
    spline = link.splines.new("POLY")
    spline.points.add(1)
    ends = np.vstack([TRUE, peak]) / 1000.0
    ends[:, 0] += shift
    spline.points.foreach_set("co", np.c_[ends, np.ones(2)].ravel())
    link_obj = bpy.data.objects.new(name + " miss", link)
    scene.collection.objects.link(link_obj)
    link.materials.append(peak_mat)
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=0.30, depth=0.012,
                                        location=(shift, 0, -0.24))
    base = bpy.context.object
    base.name = name + " base"
    base.data.materials.append(deck)

def light(loc, energy, size, color):
    bpy.ops.object.light_add(type="AREA", location=loc)
    lamp = bpy.context.object
    lamp.data.energy = energy
    lamp.data.shape = "DISK"
    lamp.data.size = size
    lamp.data.color = color
    lamp.rotation_euler = (-Vector(loc)).to_track_quat("-Z", "Y").to_euler()

light((2.4, -2.6, 2.2), 180, 2.4, (1, 0.96, 0.9))
light((-2.2, -1.2, 1.6), 90, 1.8, (0.65, 0.78, 1))
light((0.2, 2.4, 1.1), 40, 1.6, (1, 0.8, 0.62))

camera_data = bpy.data.cameras.new("Compare")
camera = bpy.data.objects.new("View", camera_data)
scene.collection.objects.link(camera)
scene.camera = camera
camera_data.type = "ORTHO"
camera_data.ortho_scale = 2.55
direction = Vector((0.15, -0.92, 0.42)).normalized()
rotation = (-direction).to_track_quat("-Z", "Y")
camera.rotation_euler = rotation.to_euler()
camera.location = direction * 4.2

def text_material(name, color):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    node = m.node_tree.nodes.new("ShaderNodeEmission")
    node.inputs[0].default_value = (*color, 1)
    m.node_tree.links.new(node.outputs[0], m.node_tree.nodes["Material Output"].inputs[0])
    return m

ink = text_material("Type", (1.7, 1.85, 1.95))
dim = text_material("Secondary", (0.62, 0.74, 0.86))
accent = text_material("Mint", (0.2, 1.5, 1.2))
regular = bpy.data.fonts.load("/System/Library/Fonts/Supplemental/Arial.ttf")
bold = bpy.data.fonts.load("/System/Library/Fonts/Supplemental/Arial Bold.ttf")

def label(body, x, y, size, mat=ink, strong=False):
    curve = bpy.data.curves.new(body, "FONT")
    curve.body = body
    curve.size = size
    curve.font = bold if strong else regular
    obj = bpy.data.objects.new(body, curve)
    scene.collection.objects.link(obj)
    curve.materials.append(mat)
    obj.location = camera.location + rotation @ Vector((x, y, -2.2))
    obj.rotation_euler = camera.rotation_euler
    obj.visible_shadow = False

label("2.4 GHz AND 915 MHz", -1.15, 0.78, 0.055, accent, True)
label("Same loss level   ·   each change scaled to itself", -1.15, 0.70, 0.028, dim)
columns = [
    (-1.02, "2.400–2.480 GHz", "Both channels   miss  30.1 mm"),
    (-0.18, "735–1,095 MHz", "Both channels   miss  63.6 mm"),
    (0.62, "Both bands", "Fused change   miss  51.6 mm"),
]
for x, title, miss in columns:
    label(title, x, -0.62, 0.032, ink, True)
    label(miss, x, -0.68, 0.024, dim)
label("Cyan    true inclusion", -1.15, -0.73, 0.024, accent)
label("Gold    reconstructed peak", -0.42, -0.73, 0.024, dim)
label("Shell    0.55 Np / 100 mm", 0.42, -0.73, 0.024, dim)

dest = Path("/tmp/band_compare_preview.png") if preview else out / "bands.png"
scene.render.filepath = str(dest)
if not preview:
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "bands.blend"), compress=True)
bpy.ops.render.render(write_still=True)
print("wrote", dest)
