# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Round 8: the Paint Over popover shot (07_paint_over_popover.png) for a layered image, and for a plain image (the pulls live
# there now). The popover is opened with wm.call_panel at the header, so the width of the window does not matter.
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui_common import *      # noqa: E402,F401,F403
import ui_common            # noqa: E402

T = Test("v6_popover_shot")
OUT = r"D:\bfa_wt\paint-spike\tmp_icons\shots"


def popover(name, box_w=420, box_h=520):
    win = S["win"]
    ie = S["area"]
    hdr = next(r for r in ie.regions if r.type == 'HEADER')
    x, y = ie.x + 600, ie.y + ie.height - 12
    win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
    return x, y, hdr


def gen():
    win, ie, v3 = yield from setup_ui_window()
    build_scene()
    sd = S["space"]
    src = bpy.data.images.new("lay_demo", 480, 270)
    sd.image = src
    with ctx():
        bpy.ops.image.bfa_make_layered(image=src.name)
    yield 0.5
    for label, img in (("layered", src), ("plain", bpy.data.images.new("plain_demo", 256, 256)), ("none", None)):
        sd.image = img
        yield 0.4
        x, y, hdr = popover(label)
        yield 0.3
        with ctx_region(ie, 'HEADER'):
            bpy.ops.wm.call_panel('INVOKE_DEFAULT', name="IMAGE_EDITOR_PT_bfa_paint_over_popover", keep_open=True)
        yield 0.8
        path, a = ui_common.shot("v6_popover_%s.png" % label)
        T.check("popover shot %s made" % label, a.size > 0 and float(a[..., :3].std()) > 0.01, path)
        if label == "layered":
            import shutil
            save_png(a[max(ie.y + ie.height - 560, 0):ie.y + ie.height, ie.x + 300:ie.x + 760], "07_paint_over_popover.png")
        win.event_simulate(type='ESC', value='PRESS', x=x, y=y)
        win.event_simulate(type='ESC', value='RELEASE', x=x, y=y)
        yield 0.4


run_gen(T, gen)
