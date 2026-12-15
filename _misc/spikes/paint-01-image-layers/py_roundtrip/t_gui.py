# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Windowed run (not headless): viewport snapshot, GPU offscreen, Render Result pixels, camera background in the 3D view
import os, sys, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
LOG = os.path.join(TMP, "gui.log")
def log(*a):
    with open(LOG, "a") as f: f.write(" ".join(str(x) for x in a) + "\n")
open(LOG, "w").close()

def run():
    try:
        s = make_scene() if False else None
        bpy.ops.wm.read_factory_settings(use_empty=False)
        spike.register()
        for o in list(bpy.data.objects): bpy.data.objects.remove(o)
        win = bpy.context.window_manager.windows[0]
        area = next(a for a in win.screen.areas if a.type == 'VIEW_3D')
        region = next(r for r in area.regions if r.type == 'WINDOW')
        with bpy.context.temp_override(window=win, area=area, region=region):
            s = make_scene()
        log("version", bpy.app.version_string, "windows", len(bpy.context.window_manager.windows))
        bpy.ops.render.render()
        ri = bpy.data.images["Render Result"]
        log("GUI-mode Render Result size", tuple(ri.size), "pixels len", len(ri.pixels), "has_data", ri.has_data)
        a = render_pixels.render_pixels(s)
        log("save_render route shape", None if a is None else a.shape)
        # viewport
        with bpy.context.temp_override(window=win, area=area, region=region):
            log("image_from_view poll in 3D view:", bpy.ops.paint.image_from_view.poll())
            try:
                r = bpy.ops.render.opengl(write_still=False, view_context=True)
                log("render.opengl view_context=True ->", r)
                v = render_pixels.render_pixels(s)
                log("   snapshot shape", None if v is None else v.shape, "mean", None if v is None else v.mean((0, 1)))
                log("   vs full render mean abs diff", None if v is None else float(np.abs(v - a).mean()))
            except Exception as e:
                log("opengl view_context=True failed", repr(e))
            try:
                r = bpy.ops.bfa_paint.paint_over_viewport()
                log("paint_over_viewport ->", r, [i.name for i in bpy.data.images if stack_min.is_stack(i)])
            except Exception as e:
                log("paint_over_viewport failed", repr(e))
        try:
            r = bpy.ops.render.opengl(write_still=False, view_context=False)
            log("render.opengl view_context=False ->", r)
        except Exception as e:
            log("opengl view_context=False failed", repr(e))
        import gpu
        try:
            off = gpu.types.GPUOffScreen(64, 64); log("GPUOffScreen OK", off.width)
        except Exception as e:
            log("GPUOffScreen failed", repr(e))
    except Exception:
        log(traceback.format_exc())
    bpy.ops.wm.quit_blender()
    return None
bpy.app.timers.register(run, first_interval=3.0)
