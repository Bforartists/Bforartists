# Weights Test (issue #7356): the window test, run inside the started window by launch.py (try.ps1 -Drive).
# Takes screenshots of the tool in use and closes that window. Must never: save a file.
import os
import tempfile
import sys
import time
import traceback

import bpy

from weights_test import common as C, compare

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(os.environ.get("SKIN_WORK") or os.path.join(tempfile.gettempdir(), "skin_weights_7356"), "shots")
os.makedirs(SHOTS, exist_ok=True)


def say(*a):
    print("DRIVE", *a, flush=True)


def view3d():
    window = bpy.context.window_manager.windows[0]
    area = max((a for a in window.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)
    return window, area, {r.type: r for r in area.regions}


def over():
    window, area, regions = view3d()
    return bpy.context.temp_override(window=window, area=area, region=regions['WINDOW'])


def shot(name):
    window, area, regions = view3d()
    path = os.path.join(SHOTS, name + ".png")
    with over():
        bpy.ops.screen.screenshot(filepath=path)
    image = bpy.data.images.load(path)
    w, h = image.size
    if w > 1200:
        image.scale(1200, int(h * 1200 / w))
        image.save()
    bpy.data.images.remove(image)
    say("shot", name, "window %dx%d sidebar %d" % (w, h, regions['UI'].width))


def event(kind, value, x, y, **mods):
    view3d()[0].event_simulate(type=kind, value=value, x=x, y=y, **mods)


def in_view():
    r = view3d()[2]['WINDOW']
    return r.x + r.width // 3, r.y + r.height // 2


def key(kind, **mods):
    x, y = in_view()
    event('MOUSEMOVE', 'NOTHING', x, y)
    event(kind, 'PRESS', x, y, **mods)
    event(kind, 'RELEASE', x, y, **mods)


def scroll(down, steps):
    r = view3d()[2]['UI']
    x, y = r.x + r.width // 2, r.y + r.height // 2
    event('MOUSEMOVE', 'NOTHING', x, y)
    for _ in range(steps):
        event('WHEELDOWNMOUSE' if down else 'WHEELUPMOUSE', 'PRESS', x, y)


def frame_all(side=False):
    """Front view, or turned 35 degrees so that forward bends can be seen."""
    with over():
        bpy.ops.view3d.view_axis(type='FRONT')
        if side:
            bpy.ops.view3d.view_orbit(angle=0.6, type='ORBITLEFT')
            bpy.ops.view3d.view_orbit(angle=0.6, type='ORBITUP')
        bpy.ops.view3d.view_all()


def park_mouse():
    """Off the buttons, so no tooltip covers the screenshot."""
    x, y = in_view()
    event('MOUSEMOVE', 'NOTHING', x, y)


def pick(active_name="body"):
    """Select the test character; returns (body, armature) fresh, as undo replaces objects."""
    body, arm = bpy.data.objects["body"], bpy.data.objects["Test Rig"]
    with over():
        C.select_only(bpy.context, [body, arm], bpy.data.objects[active_name])
    return body, arm


def wait_for(key_name, limit=400):
    start = time.time()
    while not C.last.get(key_name):
        yield 1.0
        if time.time() - start > limit:
            raise RuntimeError(key_name + " did not finish")
    say(key_name, C.last[key_name], "after %.0f s" % (time.time() - start))


def steps():
    yield 1.5
    say("tab", view3d()[2]['UI'].active_panel_category, "mode", bpy.context.mode)
    shot("01_object_mode")

    pick("Test Rig")
    with over():
        bpy.ops.object.mode_set(mode='POSE')
        bpy.ops.wtest.pose('EXEC_DEFAULT', True, pose="Elbow 90")
    frame_all(side=True)
    yield 1.0
    say("mode", bpy.context.mode)
    shot("02_pose_mode_elbow")
    with over():
        bpy.ops.wtest.pose_reset('EXEC_DEFAULT', True)
        bpy.ops.object.mode_set(mode='OBJECT')
    pick()
    yield 0.5

    # Compare, started the way the button does it (modal, one method per step).
    with over():
        say("compare", bpy.ops.wtest.compare('INVOKE_DEFAULT', True, ask=False))
    yield 0.1
    shot("00_busy_status")
    yield from wait_for("compare")
    say(len(compare.copies()), "copies")
    with over():
        bpy.ops.wtest.pose('EXEC_DEFAULT', True, pose="Elbow 90")
    pick()
    frame_all(side=True)
    yield 2.0
    shot("03_compare_elbow")
    with over():
        say("difference", bpy.ops.wtest.difference('EXEC_DEFAULT', True), C.last.get("difference"))
    yield 2.0
    shot("04_difference")
    with over():
        say("repaint", bpy.ops.wtest.repaint('EXEC_DEFAULT', True), C.last.get("repaint"))
    yield 2.0
    shot("05_repaint")
    scroll(True, 8)
    park_mouse()
    yield 1.5
    shot("06_sidebar_lower")
    scroll(False, 25)

    # Remove, then the real Ctrl+Z on the real undo stack brings the copies back.
    with over():
        bpy.ops.wtest.compare_remove('EXEC_DEFAULT', True)
    yield 1.0
    say("after remove", len(compare.copies()), "copies", len(bpy.data.fonts), "fonts")
    key('Z', ctrl=True)
    yield 1.5
    say("after Ctrl+Z", len(compare.copies()), "copies")
    key('Z', ctrl=True, shift=True)
    yield 1.5
    say("after redo", len(compare.copies()), "copies")
    with over():
        bpy.ops.wtest.compare_remove('EXEC_DEFAULT', True)
        bpy.ops.wtest.pose_reset('EXEC_DEFAULT', True)

    # Weigh through the modal path, then Ctrl+Z gives the old weights back.
    bpy.context.scene.wtest_method = C.reference()["name"]
    body, _ = pick()
    with over():
        bpy.ops.ed.undo_push(message="selected")
        C.last.pop("result", None)
        say("groups before weigh", len(body.vertex_groups))
        say("weigh", bpy.ops.wtest.weigh('INVOKE_DEFAULT', True, ask=False))
    yield from wait_for("result")
    say("groups after weigh", len(bpy.data.objects["body"].vertex_groups))
    key('Z', ctrl=True)
    yield 1.5
    say("after Ctrl+Z groups", len(bpy.data.objects["body"].vertex_groups))
    key('Z', ctrl=True, shift=True)
    yield 1.5
    say("after redo groups", len(bpy.data.objects["body"].vertex_groups))

    body, _ = pick()
    with over():
        bpy.ops.object.mode_set(mode='WEIGHT_PAINT')
    body.vertex_groups.active_index = body.vertex_groups.find("DEF-upper_arm.L")
    yield 1.5
    say("mode", bpy.context.mode)
    shot("07_weight_paint")
    with over():
        bpy.ops.object.mode_set(mode='OBJECT')

    # Light biped: ring controls, envelope display, re-solve.
    bpy.context.scene.wtest_method = "Volume: Controls"
    with over():
        bpy.ops.wtest.case('EXEC_DEFAULT', True, case="biped_light")
        C.last.pop("result", None)
        say("ring weigh", bpy.ops.wtest.weigh('INVOKE_DEFAULT', True, ask=False))
    yield from wait_for("result")
    _, arm = pick("Test Rig")
    with over():
        bpy.ops.wtest.rings_show('EXEC_DEFAULT', True)
        bpy.ops.object.mode_set(mode='POSE')
        for p in arm.pose.bones:
            p.select = p.name == "DEF-forearm.L"
        bpy.ops.wtest.rings_scale('EXEC_DEFAULT', True)
        say("resolve", bpy.ops.wtest.resolve('EXEC_DEFAULT', True), C.last.get("result"))
    pick("Test Rig")
    frame_all()
    yield 1.0
    scroll(True, 7)
    park_mouse()
    yield 1.5
    shot("08_rings_pose_mode")
    with over():
        bpy.ops.object.mode_set(mode='EDIT')
    yield 1.5
    shot("09_rings_edit_mode")
    with over():
        bpy.ops.object.mode_set(mode='OBJECT')
        bpy.ops.wtest.rings_show('EXEC_DEFAULT', True)
    scroll(False, 25)

    # The warning before a long run (detailed body), dismissed with Esc.
    with over():
        bpy.ops.wtest.case('EXEC_DEFAULT', True, case="body_male_realistic")
        bpy.ops.ed.undo_push(message="body")
    yield 2.0
    x, y = in_view()
    event('MOUSEMOVE', 'NOTHING', x, y)
    yield 0.3
    with over():
        say("confirm", bpy.ops.wtest.weigh('INVOKE_DEFAULT', True))
    yield 1.5
    shot("10_confirm_long_run")
    key('ESC')
    yield 1.5
    say("groups after Esc", len(bpy.data.objects["body"].vertex_groups))
    say("END")


_run = steps()


def tick():
    try:
        return next(_run)
    except StopIteration:
        pass
    except Exception:
        traceback.print_exc()
        sys.stdout.flush()
    bpy.ops.wm.quit_blender()
    return None


bpy.app.timers.register(tick, first_interval=1.0)
