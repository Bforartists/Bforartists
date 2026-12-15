# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Round 12 (windowed): the "Color" section of the Layers tab with REAL events. The section is found by its buttons
# (`image.bfa_ui_rects`), opened by a click on its header, View as Render is toggled by a click on its checkbox: the flat and every
# layer image follow, ONE visible undo step, Ctrl+Z / redo exact. Screenshot tmp_ui\shots\color_section.png.
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui_common import *      # noqa: E402,F401,F403

T = Test("x3_color_section")


def imgs(flat):
    return [flat] + [l.image for l in flat.bfa_layers.layers if l.image is not None]


def visible_steps():
    path = os.path.join(TMP, "x3_dump.txt")
    open(path, "w").close()
    with ctx():
        bpy.ops.image.bfa_undo_dump(tag="x3", filepath=path)
    lines = open(path).read().splitlines()
    return len([l for l in lines if l.startswith("UNDOSTEP") and " skip=0 " in l])


def gen():
    win, ie, v3 = yield from setup_ui_window()
    sd = S["space"]
    src = bpy.data.images.new("col_ui", 128, 96, alpha=True)
    sd.image = src
    with ctx():
        bpy.ops.image.bfa_make_layered(image=src.name)
        bpy.ops.image.bfa_layer_new(image=src.name)
    flat = src
    sd.show_region_ui = True
    ie.tag_redraw()
    yield 0.8
    ui_r = next(r for r in ie.regions if r.type == 'UI')
    ui_r.active_panel_category = "Layers"
    ie.tag_redraw()
    yield 0.8
    rects = button_rects(ie, 'UI')
    op_r = find_rect(rects, prop="opacity")
    T.check("sidebar tab Layers is drawn: the opacity slider is a button of the region (%d buttons)" % len(rects), op_r is not None)
    T.check("the Color section is closed at first (no Color Space button yet)", find_rect(rects, prop="colorspace") is None)
    # the closed sub-panel headers come right below the Opacity slider: click down from it until the colour buttons appear
    opened = False
    for k in range(1, 12):
        yield from click(ui_r.x + 60, op_r.y0 - 6 - 14 * k)
        yield 0.3
        rects = button_rects(ie, 'UI')
        if find_rect(rects, prop="colorspace") is not None:
            opened = True
            break
    T.check("a click on the header of the Color section opens it (Color Space button found)", opened)
    cs = find_rect(rects, prop="colorspace")
    al = find_rect(rects, prop="alpha_mode")        # item 8: there is no Alpha row any more
    vr = find_rect(rects, prop="view_as_render")
    T.check("the section has Color Space and View as Render buttons, in this order, and NO Alpha button (item 8)", cs and vr and al is None and cs.cy > vr.cy, "%s %s %s" % (cs, al, vr))
    T.check("View as Render is a checkbox row left of the Color Space drop-down", vr.x0 < cs.x0, "%s %s" % (cs, vr))
    shot("color_section.png", box=(ui_r.x - 10, ie.y, ie.x + ie.width, ie.y + ie.height))
    st0 = visible_steps()
    yield from click(vr.x0 + 8, vr.cy)
    yield 0.6
    T.check("click on View as Render: the flat and every layer image have it on", all(i.use_view_as_render for i in imgs(flat)), [i.use_view_as_render for i in imgs(flat)])
    T.check("that click made exactly ONE visible undo step (%d -> %d)" % (st0, visible_steps()), visible_steps() == st0 + 1)
    undo()
    yield 0.5
    flat = bpy.data.images["col_ui"]
    T.check("one Ctrl+Z: every image has it off again", not any(i.use_view_as_render for i in imgs(flat)), [i.use_view_as_render for i in imgs(flat)])
    redo()
    yield 0.5
    flat = bpy.data.images["col_ui"]
    T.check("Ctrl+Shift+Z: on again for every image", all(i.use_view_as_render for i in imgs(flat)))
    # The Color Space drop-down opens a popup region of the window that the area rectangles do not reach; its entries are
    # covered by the property tests (proto/test_layer_color_settings.py), not clicked here.


run_gen(T, gen)
