"""Contact sheets with the Workbench engine in background mode (issue #7356). No window is opened.

One sheet is one render: every posed copy is turned to face the camera and laid out in a grid.
"""
import math
import os
import bpy
import numpy as np
from mathutils import Vector

GREY = (0.55, 0.55, 0.55)
UNWEIGHTED = (0.85, 0.0, 0.85)


def view_axes(kind, bones):
    """Screen right, screen up and viewing direction for each skeleton type."""
    if kind == "hand":
        # Seen from the palm side, turned 35 degrees so that a curl still shows.
        palm = np.array(next(b for b in bones if b["name"] == "DEF-palm.02.L")["z_axis"])
        t = math.radians(35)
        turn = np.array(((math.cos(t), -math.sin(t), 0), (math.sin(t), math.cos(t), 0), (0, 0, 1)))
        d, up = turn @ -palm, np.array((0.0, 0.0, 1.0))
    else:
        yaw, pitch = {"biped": (25, 8), "quad": (60, 18), "wing": (30, 35), "head": (35, 5), "foot": (60, 30)}[kind]
        y, p = math.radians(yaw), math.radians(pitch)
        d = np.array((-math.sin(y) * math.cos(p), math.cos(y) * math.cos(p), -math.sin(p)))
        up = np.array((0.0, 0.0, 1.0))
    d = d / np.linalg.norm(d)
    right = np.cross(d, up)
    right /= np.linalg.norm(right)
    return np.array((right, d, np.cross(right, d)))


def heat(values, weighted):
    stops = np.array([(0.05, 0.1, 0.55), (0.0, 0.65, 0.75), (0.2, 0.75, 0.15), (0.95, 0.85, 0.05), (0.85, 0.05, 0.02)])
    t = np.clip(values, 0, 1) * (len(stops) - 1)
    i = np.minimum(t.astype(int), len(stops) - 2)
    c = stops[i] + (stops[i + 1] - stops[i]) * (t - i)[:, None]
    c[~weighted] = UNWEIGHTED
    return c


def wrong_colours(share, weighted):
    """Grey is right, red is weight from the wrong part (full red from 30 % on)."""
    t = np.clip(share / 0.3, 0, 1)[:, None]
    c = np.array(GREY) * (1 - t) + np.array((0.9, 0.02, 0.0)) * t
    c[~weighted] = UNWEIGHTED
    return c


def _mesh(name, co, faces, colours):
    me = bpy.data.meshes.new(name)
    me.from_pydata(co.tolist(), [], faces)
    att = me.color_attributes.new("c", 'FLOAT_COLOR', 'POINT')
    att.data.foreach_set("color", np.c_[colours, np.ones(len(co))].astype(np.float32).ravel())
    me.color_attributes.active_color_index = 0
    return me


def render(path, tiles, faces, axes, title, cols=4, width=1600):
    """tiles: list of (label, posed points, point colours)."""
    scene = bpy.data.scenes.new("sheet")
    bpy.context.window.scene = scene
    turned = [co @ axes.T for _, co, _ in tiles]
    lo = np.min([c.min(0) for c in turned], axis=0)
    hi = np.max([c.max(0) for c in turned], axis=0)
    span = (hi - lo)[[0, 2]] * 1.08
    cell_w = max(span[0], span[1] * 0.45)
    text_h = cell_w * 0.055
    cell_h = span[1] + 1.6 * text_h
    cols = min(cols, len(tiles))
    rows = math.ceil(len(tiles) / cols)
    total_w, total_h = cols * cell_w, rows * cell_h + 1.6 * text_h
    made = []

    def text(body, x, z, size):
        cu = bpy.data.curves.new("t", 'FONT')
        cu.body, cu.size, cu.align_x = body, size, 'CENTER'
        ob = bpy.data.objects.new("t", cu)
        ob.location, ob.rotation_euler = (x, lo[1] - cell_w, z), (math.pi / 2, 0, 0)
        scene.collection.objects.link(ob)
        made.append((ob, cu))

    text(title, total_w / 2, -1.2 * text_h, text_h)
    for k, ((label, _, colours), co) in enumerate(zip(tiles, turned)):
        col, row = k % cols, k // cols
        centre = np.array(((col + 0.5) * cell_w, 0, -1.6 * text_h - (row + 1) * cell_h + 1.6 * text_h + span[1] / 2))
        place = co - np.array(((lo[0] + hi[0]) / 2, 0, (lo[2] + hi[2]) / 2)) + centre
        me = _mesh("tile", place, faces, colours)
        ob = bpy.data.objects.new("tile", me)
        scene.collection.objects.link(ob)
        made.append((ob, me))
        text(label, centre[0], -1.6 * text_h - row * cell_h - text_h * 0.9, text_h * 0.85)
    cam = bpy.data.cameras.new("cam")
    cam.type, cam.ortho_scale = 'ORTHO', max(total_w, total_h)
    cam.clip_start, cam.clip_end = total_w * 0.001, total_w * 100
    camob = bpy.data.objects.new("cam", cam)
    camob.location = (total_w / 2, lo[1] - total_w * 5, -total_h / 2)
    camob.rotation_euler = (math.pi / 2, 0, 0)
    scene.collection.objects.link(camob)
    scene.camera = camob
    world = bpy.data.worlds.new("w")
    world.color = (0.09, 0.09, 0.1)
    scene.world = world
    r = scene.render
    r.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.color_type = 'VERTEX'
    scene.display.render_aa = '5'
    scene.view_settings.view_transform = 'Standard'
    r.resolution_x, r.resolution_y = width, max(64, int(round(width * total_h / total_w)))
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    r.image_settings.compression = 90
    r.dither_intensity = 0.0          # dithering triples the file size
    r.filepath = path
    bpy.ops.render.render(write_still=True, scene=scene.name)
    for ob, data in made:
        bpy.data.objects.remove(ob)
        (bpy.data.meshes if isinstance(data, bpy.types.Mesh) else bpy.data.curves).remove(data)
    bpy.data.objects.remove(camob)
    bpy.data.cameras.remove(cam)
    bpy.data.scenes.remove(scene)
    return os.path.exists(path)
