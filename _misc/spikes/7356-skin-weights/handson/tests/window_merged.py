# Weights Test (issue #7356): window test of the merged entries, run through try.ps1 -Drive: weigh, compare
# with Today at a bent elbow, rings, a dragged ring and re-solve. Closes its own window. Must never: save a file.
import os
import runpy

import bpy

from weights_test import common as C, compare

base = runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "window_drive.py"),
                      run_name="helpers")          # also registers its own timer, removed below
bpy.app.timers.unregister(base["tick"])
say, shot, over, pick = base["say"], base["shot"], base["over"], base["pick"]
frame_all, park_mouse, scroll, wait_for = base["frame_all"], base["park_mouse"], base["scroll"], base["wait_for"]

METHOD = "Volume Weights (merged)"


def steps():
    yield 1.5
    bpy.context.scene.wtest_method = METHOD
    body, _ = pick()
    with over():
        C.last.pop("result", None)
        say("weigh", bpy.ops.wtest.weigh('INVOKE_DEFAULT', True, ask=False))
    yield from wait_for("result")
    for t in bpy.context.scene.wtest_ticks:
        t.use = C.method(t.name)["short"] in ("Today", "Volume merged")
    pick()
    with over():
        say("compare", bpy.ops.wtest.compare('INVOKE_DEFAULT', True, ask=False))
    yield from wait_for("compare")
    with over():
        bpy.ops.wtest.pose('EXEC_DEFAULT', True, pose="Elbow 90")
    pick()
    with over():                      # from above: the forward bend of the elbows is in this plane
        bpy.ops.view3d.view_axis(type='TOP')
        bpy.ops.view3d.view_all()
    park_mouse()
    yield 2.0
    shot("12_merged_compare_elbow")
    with over():
        bpy.ops.wtest.compare_remove('EXEC_DEFAULT', True)
        bpy.ops.wtest.pose_reset('EXEC_DEFAULT', True)

    # Compare drops the kept solver, so weigh again: the Re-solve below must then be the quick one.
    pick()
    with over():
        C.last.pop("result", None)
        say("weigh again", bpy.ops.wtest.weigh('INVOKE_DEFAULT', True, ask=False))
    yield from wait_for("result")
    _, arm = pick("Test Rig")
    with over():
        bpy.ops.wtest.rings_show('EXEC_DEFAULT', True)
        bpy.ops.object.mode_set(mode='POSE')
        for p in arm.pose.bones:
            p.select = p.name == "DEF-forearm.L"
    frame_all()
    yield 1.0
    scroll(True, 7)
    park_mouse()
    yield 1.5
    shot("13_merged_rings")
    with over():
        say("radius before", "%.4f" % arm.data.bones["DEF-forearm.L"].head_radius)
        bpy.ops.wtest.rings_scale('EXEC_DEFAULT', True)
        say("radius after", "%.4f" % bpy.data.objects["Test Rig"].data.bones["DEF-forearm.L"].head_radius)
        say("resolve", bpy.ops.wtest.resolve('EXEC_DEFAULT', True), C.last.get("result"))
    yield 2.0
    shot("14_merged_ring_dragged")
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
