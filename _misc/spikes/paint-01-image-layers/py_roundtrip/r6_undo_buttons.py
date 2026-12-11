# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike test: undo and redo of every Paint Over button, with real Ctrl+Z / Ctrl+Shift+Z operators.
"""Every Paint Over button: run it, undo it, redo it, and compare EVERYTHING it can touch (scene objects, data
blocks, camera backgrounds, compositor, layer stacks, every layer's pixels, plane depths) before / after.

    bforartists.exe --factory-startup --enable-event-simulate --python r6_undo_buttons.py

Uses the harness of the layer undo tests (proto/pcommon.py): windowed, steps run from a timer, ed.undo / ed.redo
with a context override of the Image Editor area, real brush strokes (paint.image_paint) and the native layer
operators. Buttons are called the way their UI entry calls them (the operator with the Image Editor as context):
the tool shelf buttons are bfa_paint.* operators, the header popover toggles are bfa_paint.toggle_target.

Rule of the test: after N undo steps the snapshot must equal the one from before the button, after N redo steps
the one from after the button, where N is the number of visible steps the button made. N is printed (``INFO``) and
limited per button: it is 1 for the Python operators and more for the ones that call several native layer operators
(each native operator is one undo step of its own).
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gui_common import *      # noqa: E402,F401,F403
import gui_common as G         # noqa: E402

T = Test("r6_undo_buttons")
INFO = []


def info(msg):
    T.log("INFO", msg)
    INFO.append(msg)


def case(label, action, prep=None, max_steps=1, changes=True, settle=0.45):
    """Generator: prep (not measured), action, then undo until the snapshot equals the one from before,
    redo the same number of times, undo again (so the next case starts from the same state)."""
    if prep is not None:
        prep()
        yield 0.3
    undo_push("before " + label)
    yield 0.1
    s0 = snapshot()
    n0 = undo_step_count()
    t0 = time.time()
    try:
        r = action()
    except RuntimeError as e:
        T.check(label + ": runs", False, str(e).strip().splitlines()[-1][:200])
        return
    ms = (time.time() - t0) * 1000
    yield settle
    errs = yield from G.lazy_flat_errors()       # no refresh call: only the native lazy refresh ran
    T.check(label + ": stored flat is current without a refresh call", not errs, "; ".join(errs[:2]))
    s1 = snapshot()
    n1 = undo_step_count()
    d = diff_snapshots(s1, s0)
    if changes:
        T.check(label + ": button changes something", bool(d), "%d differences, e.g. %s" % (len(d), d[:1]))
    k = 0
    leftovers = None
    while k < 12:
        undo()
        k += 1
        yield 0.15
        leftovers = diff_snapshots(snapshot(), s0)
        if not leftovers:
            break
    T.check(label + ": undo restores everything (%d Ctrl+Z)" % k, not leftovers, "; ".join(leftovers[:3]))
    T.check(label + ": needs at most %d undo step(s)" % max_steps, k <= max_steps, "needed %d" % k)
    info("%s: %d undo step(s) to undo, %d undo-stack entries pushed, ran %.0f ms" % (label, k, n1 - n0, ms))
    for _ in range(k):
        redo()
        yield 0.15
    d2 = diff_snapshots(snapshot(), s1)
    T.check(label + ": redo restores everything (%d Ctrl+Shift+Z)" % k, not d2, "; ".join(d2[:3]))
    for _ in range(k):
        undo()
        yield 0.1
    d3 = diff_snapshots(snapshot(), s0)
    T.check(label + ": back at the start for the next case", not d3, "; ".join(d3[:2]))


def current_flat():
    return S["space"].image


def toggle(target):
    return lambda: over(bpy.ops.bfa_paint.toggle_target, target=target, image_name=current_flat().name)


def gen():
    register_addons()
    win, ie, v3 = find_areas()
    yield 0.5
    with ctx3d():
        pass
    s = build_scene()
    s.render.filter_size = 0.01
    with ctx():
        bpy.ops.render.render()
    yield 0.5
    undo_push("setup done")
    yield 0.2
    setup_paint_brush(30)
    undo_push("brush set")
    yield 0.2

    # ---- the three buttons that make a painting; each is run, undone, redone
    yield from case("Paint Over Render", lambda: over(bpy.ops.bfa_paint.paint_over_render, source='COMBINED'), max_steps=1)
    T.check("Paint Over Render read the Combined pass (no silent fallback to the composited picture)",
            spike.render_pixels.last_source == 'COMBINED' and not spike.render_pixels.problem, spike.render_pixels.last_source)
    yield from case("Paint Over Composite", lambda: over(bpy.ops.bfa_paint.paint_over_render, source='COMPOSITE'), max_steps=1)
    yield from case("Paint Over Viewport (3D View header button)", _from_3d_header, max_steps=1)
    # a painting to work with: made for real, kept. The viewport snapshot above replaced Render Result by an OpenGL
    # render that has no view layer pass, so the scene is rendered again first.
    with ctx():
        bpy.ops.render.render()
    yield 0.5
    over(bpy.ops.bfa_paint.paint_over_render, source='COMBINED')
    T.check("the painting for the next cases was made from the Combined pass", spike.render_pixels.last_source == 'COMBINED',
            "%s %s" % (spike.render_pixels.last_source, spike.render_pixels.problem))
    flat = [i for i in stack_min.all_stacks()][-1]
    S["space"].image = flat
    yield 0.4
    with ctx():
        bpy.ops.image.view_all(fit_view=True)
    yield 0.3
    T.check("painting for the next cases exists", flat is not None and stack_min.layer_count(flat) == 2,
            "%s, %d layers" % (flat.name, stack_min.layer_count(flat)))
    T.check("the paint layer is named Paint, active, the reference layer is locked",
            stack_min.layer(flat, 1)["name"] == "Paint" and int(flat["bfa_paint"]["active"]) == 1
            and int(stack_min.layer(flat, 0)["locked"]) == 1 and int(stack_min.layer(flat, 0)["reference"]) == 1,
            "%s active %s" % (stack_min.layer(flat, 1)["name"], flat["bfa_paint"]["active"]))
    # a real brush stroke on the active layer (native stroke undo steps are mixed with Python-made data below)
    def do_stroke():
        r = stroke(0.5, (1.0, 0.5, 0.0))
        return r
    yield from case("Brush stroke", do_stroke, prep=lambda: S["space"].__setattr__("image", current_flat()))
    stroke(0.5, (1.0, 0.5, 0.0))
    yield 0.6
    undo_push("stroke kept")
    yield 0.2
    paint_px = _paint_pixels(current_flat())
    T.check("the stroke painted something into the Paint layer", paint_px > 0, "%d painted pixels" % paint_px)

    # ---- Back to 3D: each target on, then off (both directions are undone)
    for label, target in (("Camera", 'CAMERA'), ("Compositor", 'COMPOSITOR'), ("Planes (Geometry Nodes)", 'PLANES'),
                          ("Depth composite", 'DEPTH')):      # COMPOSITOR sends by depth (the default), DEPTH too
        yield from case("Send to %s" % label, toggle(target), max_steps=1)
        over(bpy.ops.bfa_paint.toggle_target, target=target, image_name=current_flat().name)    # on, kept
        yield 0.4
        undo_push("on " + label)
        yield 0.1
        # By Depth is a mode of the compositor entry: switching it again goes back to flat-over, taking the painting
        # out of the compositor is the Compositor checkbox
        off = 'COMPOSITOR' if target == 'DEPTH' else target
        yield from case("Remove from %s" % label, toggle(off), max_steps=1)
        over(bpy.ops.bfa_paint.toggle_target, target=off, image_name=current_flat().name)    # off again
        yield 0.4
        undo_push("off " + label)
        yield 0.1
    # drivers option of Layers to Planes (Adjust Last Operation)
    yield from case("Layers to Planes (Drivers option)",
                    lambda: over(bpy.ops.bfa_paint.layers_to_camera_planes, image_name=current_flat().name, method='DRIVERS'))

    # ---- Refresh Render: replaces the reference layer, the paint layer stays
    def prep_refresh():
        gs = bpy.data.objects["BrightCube"]
        gs.location.x = 0.4
        with ctx():
            bpy.ops.render.render()

    yield from case("Refresh Render", lambda: over(bpy.ops.bfa_paint.refresh_render_layer, image_name=current_flat().name),
                    prep=prep_refresh, max_steps=1)
    T.check("Refresh Render read the Combined pass", spike.render_pixels.last_source == 'COMBINED', spike.render_pixels.last_source)

    # ---- mixing with native layer operators while the painting is shown
    over(bpy.ops.bfa_paint.toggle_target, target='PLANES', image_name=current_flat().name)
    over(bpy.ops.bfa_paint.toggle_target, target='CAMERA', image_name=current_flat().name)
    yield 0.5
    undo_push("planes and camera on")
    yield 0.2
    fname = current_flat().name
    yield from case("Layers panel: new layer while planes are shown", lambda: over(bpy.ops.image.bfa_layer_new, image=fname))
    yield from case("Layers panel: delete layer while planes are shown", lambda: over(bpy.ops.image.bfa_layer_delete, image=fname, index=1),
                    prep=lambda: over(bpy.ops.image.bfa_layer_new, image=fname))
    yield from case("Layers panel: hide layer while planes are shown", lambda: over(bpy.ops.image.bfa_layer_set, image=fname, index=1, visible=False))
    yield from case("Layers panel: opacity while planes are shown", lambda: over(bpy.ops.image.bfa_layer_set, image=fname, index=1, opacity=0.4))
    yield from case("Layers panel: blend mode while planes are shown", lambda: over(bpy.ops.image.bfa_layer_set, image=fname, index=1, blend=3))
    yield from case("Layers panel: merge down while planes are shown", lambda: over(bpy.ops.image.bfa_layer_merge_down, image=fname, index=2),
                    prep=lambda: over(bpy.ops.image.bfa_layer_new, image=fname))

    def set_depth():
        bpy.ops.image.bfa_layer_set(image=fname, index=1, depth=4.0)      # what the depth row of the Layers panel does
        bpy.data.images[fname].update_tag()
    yield from case("Layers panel: depth row while planes are shown", set_depth)
    yield from case("Brush stroke while planes and camera are shown", lambda: stroke(0.3, (0.0, 0.5, 1.0)))



def _from_3d_header():
    with ctx3d():
        return bpy.ops.bfa_paint.paint_over_here()


def _paint_pixels(flat):
    px = stack_min.get_pixels(stack_min.layer(flat, 1)["image"])
    return int((px[..., 3] > 0).sum())


run_gen(T, gen)
