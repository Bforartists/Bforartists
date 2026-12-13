# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike test helpers
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = os.environ.get("BFA_TEST_OUT", r"D:\bfa_wt\paint-spike\tmp_roundtrip")
os.makedirs(TMP, exist_ok=True)
os.environ["BFA_SPIKE_TMP"] = TMP
sys.path.insert(0, HERE)

import bfa_paint_roundtrip_spike as spike                       # noqa: E402
from bfa_paint_roundtrip_spike import stack_min, render_pixels  # noqa: E402
import layer_test_util as tl  # noqa: E402


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if not spike.registered:
        spike.register()


def make_scene(w=480, h=270, view="Standard", lens=50.0, ortho=False):
    s = bpy.context.scene
    s.render.engine = 'BLENDER_EEVEE'
    s.eevee.taa_render_samples = 8
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = w, h, 100
    s.view_settings.view_transform = view
    s.view_settings.look = 'None'
    s.render.film_transparent = False
    world = bpy.data.worlds.new("W")
    world.color = (0.2, 0.2, 0.25)
    s.world = world

    def mat(name, color, strength):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        em = nt.nodes.new('ShaderNodeEmission')
        em.inputs[0].default_value = color
        em.inputs[1].default_value = strength
        out = nt.nodes.new('ShaderNodeOutputMaterial')
        nt.links.new(em.outputs[0], out.inputs[0])
        return m

    bpy.ops.mesh.primitive_cube_add(size=1.5, location=(-1.2, 0, 0))
    cube = bpy.context.object
    cube.name = "BrightCube"
    cube.data.materials.append(mat("Bright", (1.0, 0.5, 0.2, 1.0), 5.0))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, location=(1.3, 0, 0.0))
    sph = bpy.context.object
    sph.name = "Ball"
    m = bpy.data.materials.new("Grey")
    m.diffuse_color = (0.5, 0.5, 0.5, 1)
    sph.data.materials.append(m)
    bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, -1.0))
    sun = bpy.data.lights.new("Sun", 'SUN')
    sun.energy = 3.0
    so = bpy.data.objects.new("Sun", sun)
    so.rotation_euler = (0.8, 0.2, 0.5)
    s.collection.objects.link(so)
    cd = bpy.data.cameras.new("Cam")
    cd.lens = lens
    if ortho:
        cd.type = 'ORTHO'
        cd.ortho_scale = 7.0
    cam = bpy.data.objects.new("Cam", cd)
    s.collection.objects.link(cam)
    cam.location = (0, -7, 0.5)
    cam.rotation_euler = (1.5708, 0, 0)
    s.camera = cam
    return s


def render_array(scene):
    bpy.ops.render.render()
    return render_pixels.render_pixels(scene)


def render_file_array(scene, name="out"):
    """Render to a float EXR file, load it back, return (h, w, 4)."""
    path = os.path.join(TMP, name + ".exr")
    rd = scene.render.image_settings
    rd.file_format, rd.color_depth, rd.color_mode = 'OPEN_EXR', '32', 'RGBA'
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    arr = stack_min.get_pixels(img).copy()
    bpy.data.images.remove(img)
    return arr


def srgb_encode(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def rep(label, ok, extra=""):
    print("%s %s %s" % ("PASS" if ok else "FAIL", label, extra), flush=True)
    return ok
