# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""F12 through the real operator invoke path (a render job): the stored picture of a layered image is
refreshed on the main thread BEFORE the job starts, and the render shows the refreshed picture.
A plane shows the flat as a texture (Workbench, flat lighting, texture colours, Standard view transform).
The stack is changed by a property write (nothing refreshes by itself), then render.render('INVOKE_DEFAULT').
Run windowed:  bforartists.exe --factory-startup --enable-event-simulate --python test_render_refresh.py
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *

T = Test("render_refresh")


def gen():
    sp = setup_editor('VIEW', ui=False)
    flat = make_img("flat", 64, 64)
    px = np.zeros((64, 64, 4), np.float32)
    px[..., 0] = 1.0
    px[..., 3] = 1.0
    set_pix(flat, px)
    op("bfa_make_layered", "flat")
    op("bfa_layer_new", "flat")
    green = flat["bfa_paint"]["layers"]["L001"]["image"]
    g = np.zeros((64, 64, 4), np.float32)
    g[:, :, 1] = 1.0
    g[:, :, 3] = 1.0
    set_pix(green, g)
    refresh()
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_WORKBENCH'
    sc.render.resolution_x = sc.render.resolution_y = 64
    sc.render.resolution_percentage = 100
    sc.display.shading.light = 'FLAT'
    sc.display.shading.color_type = 'TEXTURE'
    sc.view_settings.view_transform = 'Standard'
    sc.render.image_settings.file_format = 'PNG'
    sc.render.film_transparent = False
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    bpy.ops.mesh.primitive_plane_add()
    pl = bpy.context.active_object
    mat = bpy.data.materials.new("m")
    mat.use_nodes = True
    tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = flat
    mat.node_tree.nodes.active = tex
    pl.data.materials.append(mat)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = 2.0
    cam.location = (0, 0, 5)
    sc.camera = cam
    yield 0.5
    T.check("start: the picture is fresh and shows the green layer", not is_stale() and abs(pix(flat)[32, 32, 1] - 1.0) < 1e-3,
            str(pix(flat)[32, 32]))
    # hide the green layer by a property write: nothing refreshes, the stored picture is stale and green
    flat["bfa_paint"]["layers"]["L001"]["visible"] = 0
    T.check("after the script edit: stale, the stored picture still green", is_stale() and pix(flat)[32, 32, 1] > 0.9)
    win = bpy.context.window_manager.windows[0]
    with ctx():
        r = bpy.ops.render.render('INVOKE_DEFAULT')
    stale_now = is_stale()
    T.check("render operator invoked", 'RUNNING_MODAL' in r or 'FINISHED' in r, str(r))
    T.check("the picture was refreshed by the time the invoke returned (before the job runs)", not stale_now,
            "stale=%s, centre %s" % (stale_now, pix(flat)[32, 32]))
    T.check("... and shows red (the layer is hidden)", pix(flat)[32, 32, 0] > 0.9 and pix(flat)[32, 32, 1] < 0.05)
    t = 0.0
    while bpy.app.is_job_running('RENDER') and t < 60:
        yield 0.2
        t += 0.2
    yield 0.5
    rr = bpy.data.images.get("Render Result")
    res = None
    if rr is not None:
        path = os.path.join(TMP, "render_refresh_out.png")
        rr.save_render(path)
        out = bpy.data.images.load(path)
        a = np.empty(out.size[0] * out.size[1] * 4, np.float32)
        out.pixels.foreach_get(a)
        res = a.reshape(out.size[1], out.size[0], 4)
    T.check("the render finished", res is not None, "%.1f s" % t)
    if res is not None:
        c = res[32, 32]
        T.check("the render shows the refreshed picture (red, not green)", c[0] > 0.8 and c[1] < 0.2, str(c.round(3)))


run_gen(T, gen)
