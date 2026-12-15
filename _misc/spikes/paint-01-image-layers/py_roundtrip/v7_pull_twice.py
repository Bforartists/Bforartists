# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Fix round 8, item 9 (from the reviewer's s7): Pull Render / Pull Composite pressed twice before the first render ran.
The second press must be REFUSED and must not touch the one pending-pull slot, so the first render is pulled. Pull pressed, then F12:
one painting. Painting deleted while a pull waits: no error, slot emptied. File load while a pull waits: slot emptied by the load
handler (checked in a persistent load_post handler, the test timer does not survive a load). Windowed (real render)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gui_common
gui_common.TMP = os.environ.get("BFA_TEST_OUT", r"D:\bfa_wt\paint-spike\tmp_fix8\out")
from ui_common import *      # noqa
from ui_common import spike  # noqa

T = Test("v7_pull_twice")


def invoke(**kw):
    with ctx():
        return bpy.ops.bfa_paint.paint_over_render('INVOKE_DEFAULT', **kw)


def gen():
    win, ie, v3 = yield from setup_ui_window()
    build_scene()
    sd = S["space"]
    sd.image = None
    n0 = len(stack_min.all_stacks())
    r1 = invoke()
    pend1 = dict(spike._pending_pull)
    try:
        r2 = invoke()
    except RuntimeError as e:
        r2 = "ERR " + str(e).strip().splitlines()[-1]
    pend2 = dict(spike._pending_pull)
    T.log("first invoke", r1, "pending", bool(pend1), "| second invoke", r2, "pending", bool(pend2))
    T.check("the second press is refused (CANCELLED) and leaves the first pull pending untouched",
            "CANCELLED" in str(r2) and bool(pend1) and pend1 == pend2, (r2, pend1, pend2))
    t = yield from sleep_until(lambda: len(stack_min.all_stacks()) > n0, timeout=60.0, step=0.2)
    yield 1.0
    T.check("two quick presses: the render that ran was pulled (one painting made)", len(stack_min.all_stacks()) == n0 + 1,
            "stacks %d -> %d after %.1fs, pending now %s" % (n0, len(stack_min.all_stacks()), t, spike._pending_pull))
    T.check("the slot is empty after the pull", not spike._pending_pull, spike._pending_pull)
    rc = [h for h in bpy.app.handlers.render_complete if getattr(h, "__name__", "") == "_render_complete_pull"]
    T.check("render_complete handler registered exactly once", len(rc) == 1, len(rc))
    # a stale slot (no render job behind it) never blocks a new press
    spike._pending_pull.update(source="COMBINED", scene="nonexistent", window=0, area=0)
    yield 0.2
    n1 = len(stack_min.all_stacks())
    sd.image = None
    r5 = invoke()
    T.check("a stale slot with no render job is replaced by the new press", "FINISHED" in str(r5), r5)
    t = yield from sleep_until(lambda: len(stack_min.all_stacks()) > n1, timeout=60.0, step=0.2)
    yield 1.0
    T.check("... and that press pulled its render", len(stack_min.all_stacks()) == n1 + 1, "%d -> %d" % (n1, len(stack_min.all_stacks())))
    # Pull pressed, then a plain F12 from the user: one painting
    n2 = len(stack_min.all_stacks())
    sd.image = None
    r3 = invoke()
    with ctx():
        try:
            r4 = bpy.ops.render.render('INVOKE_DEFAULT')
        except RuntimeError as e:
            r4 = "ERR " + str(e)
    T.log("pull then F12:", r3, r4, "pending", bool(spike._pending_pull))
    t = yield from sleep_until(lambda: len(stack_min.all_stacks()) > n2, timeout=60.0, step=0.2)
    yield 1.0
    T.check("pull then F12: one painting made", len(stack_min.all_stacks()) == n2 + 1, "%d -> %d" % (n2, len(stack_min.all_stacks())))
    # the painting shown is deleted while the pull waits
    shown = next(iter(stack_min.all_stacks()), None)
    n3 = len(stack_min.all_stacks())
    painting = bpy.data.images.get(shown) if isinstance(shown, str) else shown
    if painting is not None:
        sd.image = painting
    r6 = invoke()
    # Wait until the render job has built its scene copy. Deleting any data while the job thread is still copying the scene trips
    # an assert in plain Blender too (BKE_view_layer_copy_data, "View Layer Object Base out of sync": the delete tags the view
    # layers from the main thread). That hazard is upstream's and not what this step checks; without the wait it failed 4 runs in 6.
    yield 0.5
    if painting is not None:
        sd.image = None
        bpy.data.images.remove(painting)
    t = yield from sleep_until(lambda: not spike._pending_pull and not bpy.app.is_job_running('RENDER'), timeout=60.0, step=0.2)
    yield 1.5
    T.check("painting deleted while a pull waits: the slot is empty, no job runs, Blender still answers", not spike._pending_pull and not bpy.app.is_job_running('RENDER'), (r6, spike._pending_pull))
    # file load while a pull waits: a persistent handler checks the slot after the load, then ends the run
    path = os.path.join(gui_common.TMP, "v7_load.blend")
    with ctx():
        bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
    from bpy.app.handlers import persistent

    @persistent
    def after_load(*a):
        bpy.app.handlers.load_post.remove(after_load)
        T.check("file load while a pull waits: the slot is empty after the load", not spike._pending_pull, spike._pending_pull)
        T.done()
        bpy.ops.wm.quit_blender()

    bpy.app.handlers.load_post.append(after_load)
    sd.image = None
    invoke()
    T.check("a pull is pending right before the load", bool(spike._pending_pull), spike._pending_pull)
    with ctx():
        bpy.ops.wm.open_mainfile(filepath=path)
    yield 5.0


run_gen(T, gen)
