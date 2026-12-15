# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Round 14 (measurement, windowed): which header items of the Image Editor take the width, for a layered image in Paint mode. The area is made
# as wide as asked (env HFACTOR: part of the window, 0.5 = half, 0.98 = the full 1920 px editor), UI scale from env UISCALE. Every button of the header
# is listed with its width; the header is laid out wider than it shows, so at a full width editor every item is visible and the sum is the width
# the header NEEDS. Then the editor is made narrower step by step (the header scrolls) is not done: only the needed width and the items count.
# Output lines "HDRITEM ..." and "HDRNEED ..."; prints PASS when the measurement ran (it asserts nothing about the layout).
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui_common import *      # noqa: E402,F401,F403
from ui_common import spike  # noqa: E402

SC = float(os.environ.get("UISCALE", "1.5"))
HF = float(os.environ.get("HFACTOR", "0.98"))
T = Test("y6_header_width_%s_%s" % (os.environ.get("UISCALE", "1.5"), os.environ.get("HFACTOR", "0.98")))


def gen():
    bpy.context.preferences.view.ui_scale = SC
    win, ie, v3 = yield from setup_ui_window(factor=HF)
    build_scene()
    sd = S["space"]
    lay = bpy.data.images.new("lay_w", 96, 64, alpha=True)
    with ctx():
        bpy.ops.image.bfa_make_layered(image=lay.name)
    sd.image = lay
    sd.mode = 'PAINT'
    ie.tag_redraw()
    yield 1.0
    hdr = next(r for r in ie.regions if r.type == 'HEADER')
    rects = [r for r in button_rects(ie, 'HEADER')]
    rects.sort(key=lambda r: r.x0)
    T.log("INFO ui scale %.2f, editor %d px wide, header %d px wide, %d buttons" % (SC, ie.width, hdr.width, len(rects)))
    prev = hdr.x
    for r in rects:
        T.log("HDRITEM x %4d - %4d  w %3d  gap %3d  label %-14r tip %r prop %r" % (r.x0 - hdr.x, r.x1 - hdr.x, r.x1 - r.x0, r.x0 - prev, r.label, r.tip, r.prop))
        prev = r.x1
    last = max((r.x1 for r in rects), default=0) - hdr.x
    T.log("HDRNEED the header content ends at x = %d of %d (%s)" % (last, hdr.width, "fits" if last <= hdr.width else "OVERFLOWS by %d px" % (last - hdr.width)))
    shot("header_width_%s_%s.png" % (os.environ.get("UISCALE", "1.5"), os.environ.get("HFACTOR", "0.98")), box=(ie.x, ie.y + ie.height - hdr.height - 4, ie.x + ie.width, ie.y + ie.height))
    T.check("the header was measured (%d buttons)" % len(rects), len(rects) > 5)


run_gen(T, gen)
