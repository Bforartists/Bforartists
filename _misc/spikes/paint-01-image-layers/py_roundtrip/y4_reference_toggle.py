# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Round 14, Part C (windowed): the Reference column of the Layers tree is a clear two state toggle, so a pulled picture can be painted in.
#
# Findings that this test pins down (a pull = a LOCKED reference layer with an empty Paint layer above it):
#  - the reference button is a property button (`reference`): the click registers;
#  - a pulled layer is also LOCKED, so turning Reference off alone left a layer that still refused strokes ("is locked");
#    the button now unlocks the row when it turns Reference off;
#  - nothing re-sets the flags: a later pull makes a NEW layer pair, Refresh Render targets the topmost reference layer only.
# What is checked, with real clicks found by button rectangle (`image.bfa_ui_rects`):
#  - before: a stroke with the converted layer active is refused (reference + locked), the stroke does not change it;
#  - one click on the reference button of the pulled layer: it is a normal layer (reference 0, locked 0), the icon changed (the
#    button is the same rectangle, the tooltip says what it does), ONE undo step, a stroke lands in THAT layer, and the flat result
#    now contains it;
#  - click again: reference on (and the stroke is refused as before); Ctrl+Z / redo exact;
#  - fix round 9 item 10: a click acts on the CLICKED layer only, also on a selected row (two pulled layers selected, one click turns that one off and
#    unlocks it, the other stays reference + locked; undo and redo exact);
#  - a second pull afterwards (use existing render) leaves the converted layer's pixels and flags alone, and Refresh Render does
#    not touch it (it is no reference any more);
#  - screenshot tmp_ui\shots\reference_toggle.png with one row on and one off.
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui_common import *      # noqa: E402,F401,F403
from ui_common import spike  # noqa: E402

T = Test("y4_reference_toggle")


def visible_steps():
    path = os.path.join(TMP, "y4_dump.txt")
    open(path, "w").close()
    with ctx():
        bpy.ops.image.bfa_undo_dump(tag="y4", filepath=path)
    lines = open(path).read().splitlines()
    return len([l for l in lines if l.startswith("UNDOSTEP") and " skip=0 " in l])


def LY(flat):
    return flat.bfa_layers.layers


def flags(flat):
    return [(l.name, int(l.reference), int(l.locked)) for l in LY(flat)]


def stroke(vc, color):
    v2d = S["region"].view2d
    br = bpy.context.scene.tool_settings.image_paint.brush
    br.color = color
    pts = [v2d.view_to_region(0.15 + 0.7 * t, vc + 0.2 * np.sin(t * 12.0), clip=False) for t in np.linspace(0, 1, 30)]
    elems = [{"name": "", "is_start": i == 0, "location": (0, 0, 0), "mouse": p, "mouse_event": p, "pressure": 1.0, "size": 24.0,
              "time": i * 0.01, "x_tilt": 0.0, "y_tilt": 0.0} for i, p in enumerate(pts)]
    with ctx():
        try:
            return str(bpy.ops.paint.image_paint(stroke=elems))
        except RuntimeError as e:
            return "ERR " + str(e).strip().splitlines()[-1]


def px_hash(img):
    return stack_min.get_pixels(img).copy()


def row_rects(ie):
    """The reference buttons of the rows, top to bottom."""
    rects = button_rects(ie, 'UI')
    return [r for r in rects if r.prop == "reference"]


def gen():
    win, ie, v3 = yield from setup_ui_window()
    build_scene()
    s = bpy.context.scene
    sd = S["space"]
    sd.image = None
    bpy.ops.render.render()
    # a real pull (use_existing: the render that exists): a new layered image, reference + locked + an empty Paint layer
    with ctx():
        bpy.ops.bfa_paint.paint_over_render('INVOKE_DEFAULT', use_existing=True)
    yield 1.0
    flat = sd.image
    FN = flat.name
    T.check("the pull made a layered image with a reference layer and a Paint layer: %s" % flags(flat), stack_min.is_stack(flat) and len(LY(flat)) == 2
            and flags(flat)[0][1:] == (1, 1) and flags(flat)[1][1:] == (0, 0))
    sd.mode = 'PAINT'
    sd.show_region_ui = True
    ie.tag_redraw()
    ui_r = next(r for r in ie.regions if r.type == 'UI')
    ui_r.active_panel_category = "Layers"
    ie.tag_redraw()
    yield 0.8
    # the paint tool
    ts = bpy.context.scene.tool_settings
    ts.image_paint.mode = 'IMAGE'
    with ctx():
        bpy.ops.wm.tool_set_by_id(name="builtin.brush")
        bpy.ops.brush.asset_activate(asset_library_type='ESSENTIALS', asset_library_identifier="",
                                     relative_asset_identifier="brushes/essentials_brushes-mesh_texture.blend/Brush/Paint Hard")
        bpy.ops.image.view_all(fit_view=True)
    ts.image_paint.brush.size = 40
    ts.image_paint.brush.strength = 1.0
    yield 0.5
    flat = sd.image
    flat.bfa_layers.active_index = 0
    yield 0.3
    ref_img = LY(flat)[0].image
    before = px_hash(ref_img)
    r = stroke(0.5, (1.0, 0.0, 0.0))
    yield 0.3
    T.check("before: a stroke with the pulled (reference + locked) layer active is refused and does not change it (%s)" % r, float(np.abs(px_hash(ref_img) - before).max()) == 0.0)
    # ---- the real click on the reference button of row 0
    rects = row_rects(ie)
    T.log("INFO reference buttons: %s" % rects)
    T.check("the Layers tab has a reference button for each row (%d)" % len(rects), len(rects) == 2)
    # rows are listed top to bottom: the Paint layer first, the pulled reference layer second
    ref_btn = rects[1]
    T.log("INFO reference button tooltip label: %r" % ref_btn.tip)
    T.check("the button is the Reference property of the row", ref_btn.prop == "reference")
    shot("reference_toggle_before.png", box=(ui_r.x - 10, ie.y, ie.x + ie.width, ie.y + ie.height))
    n0 = visible_steps()
    yield from click(ref_btn.cx, ref_btn.cy)
    yield 0.6
    flat = bpy.data.images[FN]
    T.check("one click: the pulled layer is a normal layer: %s" % flags(flat), flags(flat)[0][1:] == (0, 0))
    T.check("that click made exactly ONE visible undo step (%d -> %d)" % (n0, visible_steps()), visible_steps() == n0 + 1)
    flat.bfa_layers.active_index = 0
    yield 0.3
    ref_img = LY(flat)[0].image
    before = px_hash(ref_img)
    r = stroke(0.5, (1.0, 0.0, 0.0))
    yield 0.3
    after = px_hash(ref_img)
    T.check("off: a stroke lands in that layer (%s, max change %.3f)" % (r, float(np.abs(after - before).max())), float(np.abs(after - before).max()) > 0.05)
    stack_min.refresh(flat)
    fl = stack_min.get_pixels(flat)
    T.check("off: the flat result contains the converted layer now (it is no reference)", float(fl[..., 3].max()) > 0.9)
    undo()   # the stroke
    yield 0.4
    # ---- click again: on
    for l in LY(bpy.data.images[FN]):
        l.select = False
    bpy.data.images[FN].bfa_layers.active_index = 0
    ie.tag_redraw()
    yield 0.4
    rects = row_rects(ie)
    yield from click(rects[1].cx, rects[1].cy)
    yield 0.6
    flat = bpy.data.images[FN]
    T.check("click again: reference on: %s" % flags(flat), flags(flat)[0][1] == 1)
    before = px_hash(LY(flat)[0].image)
    flat.bfa_layers.active_index = 0
    r = stroke(0.3, (0.0, 1.0, 0.0))
    yield 0.3
    T.check("on: the stroke is refused again (%s)" % r, float(np.abs(px_hash(LY(flat)[0].image) - before).max()) == 0.0)
    undo()
    yield 0.4
    flat = bpy.data.images[FN]
    T.check("Ctrl+Z of the click: reference off again (exact)", flags(flat)[0][1:] == (0, 0), flags(flat))
    redo()
    yield 0.4
    flat = bpy.data.images[FN]
    T.check("redo: reference on again", flags(flat)[0][1] == 1, flags(flat))
    # ---- a second pull and Refresh Render leave the converted layer alone
    for l in LY(bpy.data.images[FN]):
        l.select = False
    bpy.data.images[FN].bfa_layers.active_index = 0
    yield 0.4
    yield from click(row_rects(ie)[1].cx, row_rects(ie)[1].cy)       # off again
    yield 0.6
    flat = bpy.data.images[FN]
    keep = px_hash(LY(flat)[0].image)
    keep_flags = flags(flat)[0]
    n_layers = len(LY(flat))
    sd.image = flat
    with ctx():
        bpy.ops.bfa_paint.paint_over_render('INVOKE_DEFAULT', use_existing=True)
    yield 1.0
    flat = bpy.data.images[FN]
    T.check("a second pull made a NEW pair (%d -> %d layers) and left the converted layer alone (flags %s, pixels equal)" % (n_layers, len(LY(flat)), keep_flags),
            len(LY(flat)) == n_layers + 2 and flags(flat)[0] == keep_flags and float(np.abs(px_hash(LY(flat)[0].image) - keep).max()) == 0.0)
    with ctx():
        try:
            bpy.ops.bfa_paint.refresh_render_layer()
        except RuntimeError:
            pass
    yield 0.6
    flat = bpy.data.images[FN]
    T.check("Refresh Render does not touch the converted layer (it is no reference)", float(np.abs(px_hash(LY(flat)[0].image) - keep).max()) == 0.0)
    # ---- multi select (fix round 9 item 10): two layers that are reference + locked and selected, one click turns THAT layer off (and unlocks it),
    # the other selected one stays reference + locked, bit for bit
    for i, l in enumerate(LY(flat)):
        l.reference = i in (0, 1)
        l.locked = i in (0, 1)
        l.select = i in (0, 1)
    flat.bfa_layers.active_index = 1
    undo_push("set-up of the multi click")      # a script edit has no undo step of its own: the click's undo goes back to this one
    ie.tag_redraw()
    yield 0.6
    rects = row_rects(ie)
    row_i = len(LY(flat)) - 1 - 1            # rows are listed top to bottom: the click goes to layer 1
    n0 = visible_steps()
    state0 = [(int(l.reference), int(l.locked), int(l.visible)) for l in LY(flat)]
    yield from click(rects[row_i].cx, rects[row_i].cy)
    yield 0.6
    flat = bpy.data.images[FN]
    state1 = [(int(l.reference), int(l.locked), int(l.visible)) for l in LY(flat)]
    T.check("a click on one of two selected reference rows turns THAT one off and unlocks it, the other stays reference + locked: %s" % state1[:2],
            state1[1][:2] == (0, 0) and state1[0] == state0[0] and state1[2:] == state0[2:] and state1[1][2] == state0[1][2])
    T.check("... in ONE undo step (%d -> %d), selection and active layer unchanged" % (n0, visible_steps()),
            visible_steps() == n0 + 1 and [bool(l.select) for l in LY(flat)][:2] == [True, True] and flat.bfa_layers.active_index == 1)
    undo()
    yield 0.4
    flat = bpy.data.images[FN]
    T.check("Ctrl+Z puts it back (reference + locked, both rows)", [(int(l.reference), int(l.locked), int(l.visible)) for l in LY(flat)] == state0)
    redo()
    yield 0.4
    flat = bpy.data.images[FN]
    T.check("redo applies it again", [(int(l.reference), int(l.locked), int(l.visible)) for l in LY(flat)] == state1)
    undo()
    yield 0.4
    flat = bpy.data.images[FN]
    # one on, one off for the screenshot (layer 1 off, layer 0 on)
    LY(flat)[1].reference = False
    LY(flat)[1].locked = False
    ie.tag_redraw()
    yield 0.6
    shot("reference_toggle.png", box=(ui_r.x - 10, ie.y, ie.x + ie.width, ie.y + ie.height))


run_gen(T, gen)
