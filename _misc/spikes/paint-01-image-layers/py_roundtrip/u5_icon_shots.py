# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike: screenshots of the layer icons in place (windowed, UI scale 1.0, window 2560 x 1009).
"""Header with the Layer menu open, the Image menu (Convert to Layered Image / Flatten to Image / New Layered), the tool shelf tab
Layer, the sidebar Layers panel, the Paint Over popover and the 3D View header. Pictures go to
D:\\bfa_wt\\paint-spike\\tmp_icons\\shots\\. The checks only assert that the pictures were made and that no icon enum error was
printed (the console log is grepped by the runner for "not found" and Traceback).

    bforartists.exe --factory-startup --enable-event-simulate --python u5_icon_shots.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui_common                                          # noqa: E402
ui_common.SHOTS = r"D:\bfa_wt\paint-spike\tmp_icons\shots"
os.makedirs(ui_common.SHOTS, exist_ok=True)
from ui_common import *      # noqa: E402,F401,F403
from ui_common import spike  # noqa: E402

T = Test("u5_icon_shots")
OUTS = []


def top(ie):
    return ie.y + ie.height


def snap(name, **kw):
    path, a = ui_common.shot(name, **kw)
    OUTS.append(path)
    T.log("shot", path, tuple(a.shape))
    T.check("picture %s was made (not empty)" % name, a.size > 0 and float(a[..., :3].std()) > 0.01)


def gen():
    win, ie, v3 = yield from setup_ui_window()
    build_scene()
    sd = S["space"]
    sp3 = v3.spaces.active
    sp3.region_3d.view_perspective = 'CAMERA'
    with ctx():
        bpy.ops.render.render()
    yield 0.5
    hy = top(ie) - 15
    T.check("UI scale 1.0", bpy.context.preferences.view.ui_scale == 1.0)
    sd.image = None
    over(bpy.ops.bfa_paint.paint_over_render, source='COMBINED')
    flat = sd.image
    a = np.zeros((270, 480, 4), np.float32)
    a[60:140, 60:220] = (0.2, 0.0, 0.8, 1.0)
    tl.paint_layer(flat, 1, a)
    sd.mode = 'VIEW'
    yield 0.8
    # header + Layer menu
    snap("01_header.png", box=(ie.x, hy - 15, ie.x + ie.width, top(ie)))
    yield from click(ie.x + 276, hy)     # "Layer" in the header (the 2560 x 1009 window of this run: measured on 09_window.png)
    yield 0.5
    snap("02_layer_menu_open.png", box=(ie.x, ie.y, ie.x + 900, top(ie)))
    yield from key('ESC')
    yield 0.4
    # Image menu of the layered image (New Layered, Import / Export, Flatten to Image)
    yield from click(ie.x + 232, hy)
    yield 0.5
    snap("03_image_menu_layered.png", box=(ie.x, ie.y, ie.x + 900, top(ie)))
    yield from key('ESC')
    yield 0.4
    # Image menu of a plain image (Convert to Layered Image)
    plain = bpy.data.images.new("plain_icon_shot", 256, 256)
    sd.image = plain
    yield 0.5
    yield from click(ie.x + 232, hy)
    yield 0.5
    snap("04_image_menu_plain.png", box=(ie.x, ie.y, ie.x + 900, top(ie)))
    yield from key('ESC')
    yield 0.4
    sd.image = bpy.data.images[flat.name]
    yield 0.5
    # tool shelf tab Layer
    yield from click(ie.x + 11, top(ie) - 134)
    yield 0.6
    snap("05_tool_shelf_layer_tab.png", box=(ie.x, ie.y, ie.x + 500, top(ie)))
    # sidebar Layers panel
    yield from click(ie.x + ie.width - 12, top(ie) - 259)      # sidebar tab "Layers" (the right edge of the editor)
    yield 0.6
    T.log("area", ie.x, ie.y, ie.width, ie.height, "window", win.width, win.height)
    snap("06_sidebar_layers.png", box=(max(ie.x + ie.width - 330, 0), ie.y, ie.x + ie.width, top(ie)))
    # Paint Over popover (top right of the header; a header narrower than 2200 px hides these icons in its overflow)
    if win.width >= 2200:
        yield from click(ie.x + 1185, hy)      # the Paint Over popover arrow (third icon pair of the header, as in u1_interface.py)
        yield 0.6
        snap("07_paint_over_popover.png", box=(ie.x + 700, top(ie) - 420, ie.x + ie.width, top(ie)))
        yield from key('ESC')
        yield 0.4
    else:
        T.log("window %d px wide: the Paint Over header icons are hidden by the narrow header, no popover shot" % win.width)
    # the 3D View header (Paint Over button)
    snap("08_3d_view_header.png", box=(v3.x, top(v3) - 30, v3.x + v3.width, top(v3)))
    snap("09_window.png")
    T.log("SHOTS", OUTS)


run_gen(T, gen)
