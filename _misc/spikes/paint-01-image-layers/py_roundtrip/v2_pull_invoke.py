# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Round 8 point 2 (windowed): the button path. Pull Render is INVOKEd: the normal modal render runs (progress), the pull
# happens when it completes; Esc cancels and pulls nothing; use_existing pulls the old Render Result.
#     bforartists.exe --factory-startup --enable-event-simulate --python v2_pull_invoke.py
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui_common import *      # noqa: E402,F401,F403
from ui_common import spike  # noqa: E402
from bfa_paint_roundtrip_spike import render_pixels as rp      # noqa: E402

T = Test("v2_pull_invoke")


def invoke(**kw):
    with ctx():
        return bpy.ops.bfa_paint.paint_over_render('INVOKE_DEFAULT', **kw)


def gen():
    win, ie, v3 = yield from setup_ui_window()
    build_scene()
    s = bpy.context.scene
    sd = S["space"]
    sd.image = None
    s.view_settings.view_transform = 'AgX'
    s.view_settings.exposure = 1.0
    T.check("never rendered: no Render Result with data", not (bpy.data.images.get("Render Result") and bpy.data.images["Render Result"].has_data))
    stacks0 = len(stack_min.all_stacks())
    u0 = undo_step_count()
    r = invoke()
    T.check("INVOKE returns without blocking", 'FINISHED' in r or 'RUNNING_MODAL' in r, str(r))
    t = yield from sleep_until(lambda: len(stack_min.all_stacks()) > stacks0, timeout=60.0, step=0.2)
    yield 0.5
    T.check("the pull ran after the render (a layered image was made, %.1fs)" % t, len(stack_min.all_stacks()) == stacks0 + 1)
    T.check("the editor shows the new painting", stack_min.is_stack(sd.image), str(sd.image))
    T.check("one undo step for the whole pull", undo_step_count() - u0 <= 2, "steps %d -> %d" % (u0, undo_step_count()))
    flat = sd.image
    T.check("Render Result exists with data (the render really ran)", bpy.data.images["Render Result"].has_data)

    # changed scene
    ball = bpy.data.objects["Ball"]
    n_layers = stack_min.layer_count(flat)
    old = stack_min.get_pixels(stack_min.layer(flat, stack_min.reference_layer_index(flat))["image"]).copy()
    ball.location.x = 3.0
    bpy.context.view_layer.update()
    invoke()
    yield from sleep_until(lambda: stack_min.layer_count(bpy.data.images[flat.name]) > n_layers, timeout=60.0, step=0.2)
    yield 0.5
    flat = bpy.data.images[flat.name]
    T.check("changed scene: two layers added by the second pull", stack_min.layer_count(flat) == n_layers + 2)
    new = stack_min.get_pixels(stack_min.layer(flat, stack_min.reference_layer_index(flat))["image"])
    T.check("changed scene: the pulled pixels show the change (max diff %.3f)" % float(np.abs(new - old).max()), float(np.abs(new - old).max()) > 0.1)

    # use_existing: no render
    ball.location.x = -3.0
    bpy.context.view_layer.update()
    n_layers = stack_min.layer_count(flat)
    with ctx():
        bpy.ops.bfa_paint.paint_over_render('INVOKE_DEFAULT', use_existing=True)
    yield 0.6
    flat = bpy.data.images[flat.name]
    ex = stack_min.get_pixels(stack_min.layer(flat, stack_min.reference_layer_index(flat))["image"])
    T.check("use_existing: layers added at once", stack_min.layer_count(flat) == n_layers + 2)
    T.check("use_existing: same picture as the last render (no re-render, ball not moved)", float(np.abs(ex - new).max()) < 1e-4, "%.5f" % float(np.abs(ex - new).max()))

    # cancel. Event simulation cannot deliver Esc while EEVEE renders (it holds the main loop, the synthetic Esc is
    # processed after the render ended), so the cancel handler Blender calls on Esc (G.is_break -> render_cancel) is
    # run by hand right after the start: nothing may be pulled, nothing left pending, no undo step.
    n_layers = stack_min.layer_count(flat)
    stacks = len(stack_min.all_stacks())
    u0 = undo_step_count()
    invoke()
    T.check("render started, pull pending", bool(spike._pending_pull))
    for h in list(bpy.app.handlers.render_cancel):
        h(s)
    yield 6.0
    flat = bpy.data.images[flat.name]
    T.check("cancel: nothing pulled (layer count %d -> %d)" % (n_layers, stack_min.layer_count(flat)), stack_min.layer_count(flat) == n_layers)
    T.check("cancel: no new image, no pending pull, no undo step", len(stack_min.all_stacks()) == stacks and not spike._pending_pull and undo_step_count() == u0,
            "pending %s steps %d -> %d" % (spike._pending_pull, u0, undo_step_count()))
    # a failed pull (no camera): nothing pending
    s.camera = None
    try:
        r = invoke()
    except RuntimeError as e:
        r = "refused: " + str(e).strip().splitlines()[-1]
    T.check("no camera: refused with an error, no pending pull", not spike._pending_pull and "FINISHED" not in str(r), str(r))


run_gen(T, gen)
