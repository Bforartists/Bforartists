# Weights Test (issue #7356): window test of the "rings marked" entry, run through try.ps1 -Drive: weigh, bend the
# elbow, drag its ring to 2x, re-solve, one close picture before and after. Closes its own window.
# Must never: save a file.
import os
import runpy

import bpy
import numpy as np

from weights_test import common as C, view

here = os.path.dirname(os.path.abspath(__file__))
base = runpy.run_path(os.path.join(here, "window_drive.py"), run_name="helpers")   # registers its timer, removed below
bpy.app.timers.unregister(base["tick"])
say, over, pick, view3d = base["say"], base["over"], base["pick"], base["view3d"]
park_mouse, scroll, wait_for, SHOTS = base["park_mouse"], base["scroll"], base["wait_for"], base["SHOTS"]

METHOD = "Volume Weights (merged, rings marked)"
BONE = "DEF-forearm.L"


def close_shot(name):
    """The 3D View with its sidebar at full pixel size, so that the fold stays readable."""
    window, area, regions = view3d()
    path = os.path.join(SHOTS, name + ".png")
    with over():
        bpy.ops.screen.screenshot(filepath=path)
    image = bpy.data.images.load(path)
    w, h = image.size
    pixels = np.empty(w * h * 4, np.float32)
    image.pixels.foreach_get(pixels)
    part = pixels.reshape(h, w, 4)[area.y:area.y + area.height, area.x:area.x + area.width]
    out = bpy.data.images.new("crop", part.shape[1], part.shape[0], alpha=True)
    out.pixels.foreach_set(part.ravel())
    out.filepath_raw, out.file_format = path, 'PNG'
    out.save()
    bpy.data.images.remove(out)
    bpy.data.images.remove(image)
    say("shot", name, "%dx%d" % (part.shape[1], part.shape[0]))


def look_at_elbow():
    """From above (the elbow bends forward), close on the joint, mesh edges shown, bones out of the way."""
    bpy.context.preferences.view.smooth_view = 0
    arm = bpy.data.objects["Test Rig"]
    space = view3d()[1].spaces.active
    with over():
        bpy.ops.view3d.view_axis(type='TOP')
    space.overlay.show_wireframes = True
    space.overlay.wireframe_opacity = 1.0
    space.overlay.show_bones = False
    space.shading.show_xray = False
    region = space.region_3d
    region.view_perspective = 'ORTHO'
    bone = arm.pose.bones[BONE]
    region.view_location = arm.matrix_world @ bone.head
    region.view_distance = bone.length * 2.6


def steps():
    yield 1.5
    bpy.context.scene.wtest_method = METHOD
    body, _ = pick()
    with over():
        C.last.pop("result", None)
        say("weigh", bpy.ops.wtest.weigh('INVOKE_DEFAULT', True, ask=False))
    yield from wait_for("result")
    body, arm = pick("Test Rig")
    before = view.dense(body, C.deform_names(arm))
    with over():
        bpy.ops.wtest.pose('EXEC_DEFAULT', True, pose="Elbow 90")
        bpy.ops.object.mode_set(mode='POSE')
        for p in arm.pose.bones:
            p.select = p.name == BONE
    look_at_elbow()
    scroll(True, 7)
    park_mouse()
    yield 2.0
    close_shot("15_marked_elbow_before")
    with over():
        C.last.pop("result", None)
        say("scale", bpy.ops.wtest.rings_scale('EXEC_DEFAULT', True))
        say("resolve", bpy.ops.wtest.resolve('EXEC_DEFAULT', True), C.last.get("result"), C.last.get("error"))
    body, arm = bpy.data.objects["body"], bpy.data.objects["Test Rig"]
    change = np.abs(view.dense(body, C.deform_names(arm)) - before).max(1)
    say("volume_ring", arm.data.bones[BONE].get("volume_ring"), "points changed over 0.01:", int((change > 0.01).sum()),
        "largest %.3f" % change.max(), "mode", bpy.context.mode)
    for area in bpy.context.window_manager.windows[0].screen.areas:
        area.tag_redraw()
    park_mouse()
    yield 2.0
    close_shot("16_marked_elbow_ring2")
    say("END")


_run = steps()


def tick():
    try:
        return next(_run)
    except StopIteration:
        pass
    except Exception:
        import sys, traceback
        traceback.print_exc()
        sys.stdout.flush()
    bpy.ops.wm.quit_blender()
    return None


bpy.app.timers.register(tick, first_interval=1.0)
