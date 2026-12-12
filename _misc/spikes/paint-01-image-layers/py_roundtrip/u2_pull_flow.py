# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike test: the Paint Over pull / push flow of the interface round (windowed, real 3D View).
"""Pixel evidence for the two reported bugs and the redesigned pull.

1. Pull Viewport copies what the 3D View shows: its shading mode (Solid with Flat light and a single colour, Material
   Preview, Rendered), through the camera, no overlays. Reference = ``render.opengl(view_context=True)`` run inside the
   3D View itself (the exact thing the viewport would draw); the pulled layer must be pixel equal. Also: a 3D View
   that is not in camera view is looked through the camera and put back; with two 3D Views the one in camera view wins,
   else the largest.
2. After Layers to Planes (and Send to Compositor) the pulled Render / Composite / Viewport contains the pushed paint
   as seen: planes x Render (EEVEE), planes x Viewport in Solid / Material Preview / Rendered, compositor x Composite,
   By Depth x Composite. Solid used to draw the planes as a grey wall (Color: Material): the table is printed.
3. One set of pull operators: into a layered image they add ONE layer pair (locked reference layer + empty Paint layer
   on top, active) in one undo step; into a plain image or no image they create a layered image, one undo step.

    bforartists.exe --factory-startup --enable-event-simulate --python u2_pull_flow.py
Operators are called with the Image Editor as context, as the buttons do (the click path is u1_interface.py)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui_common import *      # noqa: E402,F401,F403
from ui_common import spike  # noqa: E402
from bfa_paint_roundtrip_spike import render_pixels as rp      # noqa: E402

T = Test("u2_pull_flow")
BLOCK = (slice(60, 140), slice(60, 220))
OUTSIDE = (slice(200, 260), slice(300, 460))
TABLE = []


def m(a, sl):
    return np.round(a[sl][..., :3].reshape(-1, 3).mean(0), 3)


def truth_from_view(v3, v3region):
    """What the 3D View itself would render through its camera (the reference of the viewport pull)."""
    with bpy.context.temp_override(window=S["win"], area=v3, region=v3region, space_data=v3.spaces.active):
        bpy.ops.render.opengl(write_still=False, view_context=True)
    # round 8: the pulled layer holds the picture as the scene shows it (display-referred), so the truth is baked the same way
    return rp.bake_display(bpy.context.scene, rp.composited_pixels(bpy.context.scene, "u2_truth"))


def pulled_pixels(flat):
    """Pixels of the topmost reference layer (the last pull)."""
    return stack_min.get_pixels(stack_min.layer(flat, stack_min.reference_layer_index(flat))["image"])


def render_here():
    with ctx():
        bpy.ops.render.render()


def fresh(name):
    """An undo step reloads the datablocks: take the image again by name."""
    return bpy.data.images[name]


def gen():
    win, ie, v3 = yield from setup_ui_window()
    build_scene()
    s = bpy.context.scene
    s.render.filter_size = 0.01
    sd = S["space"]
    sp3 = v3.spaces.active
    sp3.region_3d.view_perspective = 'CAMERA'
    with ctx():
        bpy.ops.render.render()
    yield 0.5

    # ---- 3: pull into no image / a plain image makes a layered image, one undo step
    sd.image = None
    k = yield from undo_case(T, "Pull Render with no image shown", lambda: over(bpy.ops.bfa_paint.paint_over_render, source='COMBINED'),
                             expect_steps=1)
    render_here()       # an undo step drops the passes of the Render Result: render again
    yield 0.4
    plain = bpy.data.images.new("plain_pic", 480, 270)
    sd.image = plain
    n0 = len(stack_min.all_stacks())
    over(bpy.ops.bfa_paint.paint_over_viewport)
    yield 0.4
    T.check("Pull Viewport with a plain image shown: a new layered image is made and shown (the plain image is untouched)",
            len(stack_min.all_stacks()) == n0 + 1 and stack_min.is_stack(sd.image) and sd.image != plain and not stack_min.is_stack(plain),
            "shown %s" % (sd.image.name if sd.image else None))
    flat = sd.image
    fname = flat.name
    yield 0.3
    undo_push("start")

    # ---- 3: pull into a layered image: reference layer + Paint layer, one undo step, Paint is active
    n_layers = stack_min.layer_count(flat)
    sd.image = flat

    def pull_render():
        over(bpy.ops.bfa_paint.paint_over_render, source='COMBINED')
    k = yield from undo_case(T, "Pull Render into a layered image", pull_render, expect_steps=1)
    flat = fresh(fname)
    sd.image = flat
    render_here()
    yield 0.4
    pull_render()
    yield 0.4
    T.check("Pull Render into a layered image: two layers added (reference + Paint), no new image",
            stack_min.layer_count(flat) == n_layers + 2 and len(stack_min.all_stacks()) == n0 + 1)
    act = flat.bfa_layers.active
    T.check("the active layer is the new empty Paint layer above the reference layer",
            act is not None and act.name.startswith("Paint") and not act.reference and act.index == stack_min.layer_count(flat) - 1,
            "%s idx %s" % (act.name if act else None, act.index if act else None))
    ref = stack_min.layer(flat, stack_min.reference_layer_index(flat))
    T.check("the pulled layer is a locked reference layer", int(ref["reference"]) and int(ref["locked"]))
    sd.image = flat

    # ---- 1: Pull Viewport equals what the 3D View shows
    def set_shading(mode):
        sp3.shading.type = mode
        if mode == 'SOLID':
            sp3.shading.light = 'FLAT'
            sp3.shading.color_type = 'SINGLE'
            sp3.shading.single_color = (1, 0, 0)
    for mode in ('SOLID', 'MATERIAL', 'RENDERED'):
        set_shading(mode)
        v3.tag_redraw()
        yield 1.2
        truth = truth_from_view(v3, S["v3region"])
        over(bpy.ops.bfa_paint.paint_over_viewport)
        got = pulled_pixels(flat)
        d = float(np.abs(got[..., :3] - truth[..., :3]).max())
        T.check("Pull Viewport in %s shading equals the 3D View's own render (max diff %.5f)" % (mode, d), d < 5e-4,
                "view source %s" % rp.last_view_source)
        T.check("Pull Viewport in %s: mean colour is not the default grey of the scene settings: %s" % (mode, m(got, (slice(None), slice(None)))),
                rp.last_view_source == 'VIEW3D')
        sd.image = flat
    # the three modes must differ from each other (the old code gave one picture for all)
    set_shading('SOLID'); yield 1.0
    over(bpy.ops.bfa_paint.paint_over_viewport); a_solid = pulled_pixels(flat).copy()
    set_shading('MATERIAL'); yield 1.0
    over(bpy.ops.bfa_paint.paint_over_viewport); a_mat = pulled_pixels(flat).copy()
    T.check("Solid and Material Preview pulls differ (they were identical before the fix)", float(np.abs(a_solid - a_mat).max()) > 0.3)
    # a 3D View that is not in camera view: looked through the camera, view put back
    sp3.region_3d.view_perspective = 'PERSP'
    yield 0.6
    over(bpy.ops.bfa_paint.paint_over_viewport)
    got = pulled_pixels(flat)
    sp3.region_3d.view_perspective = 'CAMERA'
    yield 0.6
    truth = truth_from_view(v3, S["v3region"])
    d = float(np.abs(got[..., :3] - truth[..., :3]).max())
    sp3.region_3d.view_perspective = 'PERSP'
    over(bpy.ops.bfa_paint.paint_over_viewport)
    T.check("3D View in perspective: the pull is taken through the camera (equals the camera view render, max diff %.5f)" % d, d < 5e-4)
    T.check("... and the view is back in perspective afterwards", sp3.region_3d.view_perspective == 'PERSP')
    # two 3D Views: the one in camera view wins even when it is smaller
    before = set(a.as_pointer() for a in win.screen.areas)
    with bpy.context.temp_override(window=win, area=v3, region=S["v3region"]):
        bpy.ops.screen.area_split(direction='HORIZONTAL', factor=0.8)
    yield 0.5
    other = [a for a in win.screen.areas if a.as_pointer() not in before][0]
    big, small = (v3, other) if v3.width * v3.height >= other.width * other.height else (other, v3)
    big.spaces.active.shading.type = 'SOLID'
    big.spaces.active.shading.color_type = 'MATERIAL'
    big.spaces.active.region_3d.view_perspective = 'PERSP'
    small.spaces.active.shading.type = 'RENDERED'
    small.spaces.active.region_3d.view_perspective = 'CAMERA'
    yield 1.5
    picked = rp.pick_view3d(bpy.context)
    T.check("two 3D Views: the one in camera view is used, not the largest", picked is not None and picked[1] == small)
    small.spaces.active.region_3d.view_perspective = 'PERSP'
    yield 0.5
    picked = rp.pick_view3d(bpy.context)
    T.check("two 3D Views, none in camera view: the largest is used", picked is not None and picked[1] == big)
    # leave one view again
    with bpy.context.temp_override(window=win, area=small, region=next(r for r in small.regions if r.type == 'WINDOW')):
        bpy.ops.screen.area_close()
    yield 0.5
    v3 = big if big.type == 'VIEW_3D' else v3
    S["v3"] = v3
    S["v3region"] = next(r for r in v3.regions if r.type == 'WINDOW')
    sp3 = v3.spaces.active
    sp3.region_3d.view_perspective = 'CAMERA'

    # ---- 2: pushed paint is in what is pulled back
    paint_idx = flat.bfa_layers.active_index
    a = np.zeros((270, 480, 4), np.float32)
    a[BLOCK] = (0.2, 0.0, 0.8, 1.0)
    tl.paint_layer(flat, paint_idx, a)
    undo_push("painted")
    yield 0.4
    base = {}
    for mode in ('SOLID', 'MATERIAL', 'RENDERED'):
        sp3.shading.type = mode
        sp3.shading.color_type = 'MATERIAL'
        yield 1.0
        with ctx():
            base[mode] = rp.viewport_pixels(bpy.context)
    sp3.shading.type = 'SOLID'
    sp3.shading.color_type = 'MATERIAL'
    over(bpy.ops.bfa_paint.layers_to_camera_planes, image_name=flat.name, near=1.5, far=5.5, method='NODES')
    yield 1.0
    T.check("sending planes switched the Solid view from Color: Material to Texture (the old colour is remembered on the painting)",
            sp3.shading.color_type == 'TEXTURE' and bool(spike._solid_prev), "%s %s" % (sp3.shading.color_type, spike._solid_prev))
    blue = np.array([0.2, 0.0, 0.8])
    for mode in ('SOLID', 'MATERIAL', 'RENDERED'):
        sp3.shading.type = mode
        yield 1.0
        sd.image = flat
        over(bpy.ops.bfa_paint.paint_over_viewport)
        got = pulled_pixels(flat)
        blk, out = m(got, BLOCK), m(got, OUTSIDE)
        # SOLID shades the painted colour (Flat light and no colour management of a texture in workbench): judge "blue
        # dominates in the block" and "the scene outside the paint is untouched".
        bluish = blk[2] > blk[0] and blk[2] > blk[1] + 0.1
        outdiff = float(np.abs(got[OUTSIDE][..., :3] - base[mode][OUTSIDE][..., :3]).max())
        ok = bluish and outdiff < 0.02
        TABLE.append(("planes x Viewport (%s)" % mode, "works" if ok else "BROKEN", "block %s outside diff %.3f" % (blk, outdiff)))
        T.check("planes x Viewport in %s: the painted block is in the pulled picture and the rest of the scene is not covered" % mode, ok,
                "block %s, outside max diff vs no planes %.3f" % (blk, outdiff))
    with ctx():
        bpy.ops.render.render()
    yield 0.5
    sd.image = flat
    over(bpy.ops.bfa_paint.paint_over_render, source='COMBINED')
    got = pulled_pixels(flat)
    blk = m(got, BLOCK)
    ok = float(np.abs(blk - blue).max()) < 0.06
    TABLE.append(("planes x Render (EEVEE F12)", "works" if ok else "BROKEN", "block %s" % blk))
    T.check("planes x Render: the pulled render contains the painted block (%s ~ %s)" % (blk, blue), ok)
    over(bpy.ops.bfa_paint.camera_planes_remove, image_name=flat.name)
    yield 0.5
    T.check("removing the planes gives the Solid view its Color: Material back", sp3.shading.color_type == 'MATERIAL' and not spike._solid_prev,
            sp3.shading.color_type)
    # compositor flat and by depth
    for label, kw in (("compositor flat", dict(by_depth=False, method='SPLICE')), ("compositor By Depth", dict(by_depth=True))):
        over(bpy.ops.bfa_paint.composite_over_render, image_name=flat.name, **kw)
        yield 0.5
        with ctx():
            bpy.ops.render.render()
        yield 0.5
        sd.image = flat
        over(bpy.ops.bfa_paint.paint_over_render, source='COMPOSITE')
        got = pulled_pixels(flat)
        blk = m(got, BLOCK)
        ok = float(np.abs(blk - blue).max()) < 0.1 if label == "compositor flat" else (blk[2] > blk[0] and blk[2] > blk[1] + 0.05)
        TABLE.append(("%s x Composite" % label, "works" if ok else "BROKEN", "block %s" % blk))
        T.check("%s x Composite: the pulled composite contains the painted block (%s)" % (label, blk), ok)
        sd.image = flat
        over(bpy.ops.bfa_paint.paint_over_render, source='COMBINED')
        got = pulled_pixels(flat)
        blk = m(got, BLOCK)
        no_paint = float(np.abs(blk - blue).max()) > 0.2
        TABLE.append(("%s x Render (Combined pass)" % label, "works (render has no compositor)" if no_paint else "BROKEN", "block %s" % blk))
        T.check("%s x Render: the Combined pass is before the compositor, so no paint in it (%s)" % (label, blk), no_paint)
        over(bpy.ops.bfa_paint.composite_remove)
        yield 0.4
    for row in TABLE:
        print("TABLE | %-34s | %-32s | %s" % row)
    T.log("INFO combination table printed above (lines starting with TABLE)")


run_gen(T, gen)
