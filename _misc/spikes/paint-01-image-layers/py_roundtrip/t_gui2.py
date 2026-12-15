# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Windowed run: does the 3D view show a changed camera background image at once?
import os, sys, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
LOG = os.path.join(TMP, "gui2.log")
def log(*a):
    with open(LOG, "a") as f: f.write(" ".join(str(x) for x in a) + "\n")
open(LOG, "w").close()
state = {"step": 0}

def shot(win, area, region, name):
    with bpy.context.temp_override(window=win, area=area, region=region):
        bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)
        p = os.path.join(TMP, name)
        bpy.ops.screen.screenshot_area(filepath=p)
    im = bpy.data.images.load(p)
    arr = stack_min.get_pixels(im).copy()
    bpy.data.images.remove(im)
    return arr

def run():
    try:
        bpy.ops.wm.read_factory_settings(use_empty=False)
        spike.register()
        for o in list(bpy.data.objects): bpy.data.objects.remove(o)
        win = bpy.context.window_manager.windows[0]
        area = next(a for a in win.screen.areas if a.type == 'VIEW_3D')
        region = next(r for r in area.regions if r.type == 'WINDOW')
        with bpy.context.temp_override(window=win, area=area, region=region):
            s = make_scene()
            bpy.ops.render.render()
            bpy.ops.bfa_paint.paint_over_render()
            flat = [i for i in bpy.data.images if stack_min.is_stack(i)][0]
            P = stack_min.layer(flat, 1)["image"]
            area.spaces[0].region_3d.view_perspective = 'CAMERA'
            area.spaces[0].shading.type = 'SOLID'
            bpy.ops.bfa_paint.show_in_camera(image_name=flat.name, opacity=1.0)
        base = shot(win, area, region, "g_base.png")
        art = np.zeros((270, 480, 4), np.float32); art[50:200, 50:400] = (1, 0, 0, 1)
        # a) change layer + flatten, no explicit update (set_pixels(update=False) then raw flatten)
        tl.set_pixels(P, art, update=False)
        out = tl.flatten_array(flat)
        flat.pixels.foreach_set(out.reshape(-1))
        a = shot(win, area, region, "g_a_pixels_only.png")
        log("A) flat.pixels.foreach_set only, redraw: changed pixels vs base:", int((np.abs(a - base).max(-1) > 0.02).sum()))
        flat.update()
        b = shot(win, area, region, "g_b_update.png")
        log("B) + flat.update(), redraw: changed vs base:", int((np.abs(b - base).max(-1) > 0.02).sum()))
        # c) change again, then gl_free
        art2 = art.copy(); art2[:] = 0; art2[100:240, 200:450] = (0, 0, 1, 1)
        tl.set_pixels(P, art2, update=False)
        flat.pixels.foreach_set(tl.flatten_array(flat).reshape(-1))
        flat.update(); flat.gl_free()
        c = shot(win, area, region, "g_c_update_glfree.png")
        blue = (c[..., 2] > 0.5) & (c[..., 0] < 0.3)
        log("C) new blue rect after update()+gl_free(), blue pixels in screenshot:", int(blue.sum()))
        # d) change with only tag_redraw, no update
        art3 = art2.copy(); art3[:] = 0; art3[10:80, 10:100] = (0, 1, 0, 1)
        tl.set_pixels(P, art3, update=False)
        flat.pixels.foreach_set(tl.flatten_array(flat).reshape(-1))
        area.tag_redraw()
        d = shot(win, area, region, "g_d_tag_redraw_only.png")
        green = (d[..., 1] > 0.6) & (d[..., 0] < 0.3) & (d[..., 2] < 0.3)
        log("D) green rect, foreach_set + tag_redraw only, green pixels:", int(green.sum()))
    except Exception:
        log(traceback.format_exc())
    bpy.ops.wm.quit_blender()
    return None
bpy.app.timers.register(run, first_interval=3.0)
