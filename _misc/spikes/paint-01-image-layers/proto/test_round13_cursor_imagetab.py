# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Round 13: the 2D cursor of a layered image is drawn and can be placed in Paint mode as in View mode (screenshots with the
cursor on the picture and parked, overlays on and off), and what the Image tab's own Color Space does to a layered image now
that the tab is no longer greyed (image_buttons.cc hunk): layer pixels must survive, the result is reported."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv8 import *
import numpy as np

T = Test("round13_cursor_imagetab")


def shot(tag):
    path = os.path.join(OUT, "r13_%s.png" % tag)
    with ctx():
        bpy.ops.screen.screenshot_area(filepath=path)
    im = bpy.data.images.load(path)
    a = np.array(im.pixels[:], dtype=np.float32).reshape(im.size[1], im.size[0], 4)
    bpy.data.images.remove(im)
    return a


def gen():
    sp = setup_editor('VIEW')
    yield 0.5
    fresh(3)
    with ctx():
        bpy.ops.image.view_all()
    yield 0.5
    for mode in ('VIEW', 'PAINT'):
        sp.mode = mode
        sp.overlay.show_overlays = True
        sp.cursor_location = (-5000.0, -5000.0)
        yield 0.6
        parked = shot(mode + "_parked")
        sp.cursor_location = (0.5, 0.5)
        yield 0.6
        on = shot(mode + "_cursor")
        d = int((np.abs(on - parked).max(axis=2) > 0.1).sum())
        T.check("%s mode: the cursor at the picture centre is drawn (%d pixels differ from the parked shot)" % (mode, d), d > 30)
        sp.overlay.show_overlays = False
        yield 0.6
        off = shot(mode + "_overlays_off")
        sp.cursor_location = (-5000.0, -5000.0)
        yield 0.6
        off_parked = shot(mode + "_overlays_off_parked")
        d2 = int((np.abs(off - off_parked).max(axis=2) > 0.1).sum())
        T.check("%s mode: Overlays off hides the cursor (%d pixels differ)" % (mode, d2), d2 == 0)
        sp.overlay.show_overlays = True
        with ctx():
            T.check("%s mode: image.bfa_cursor_set can run" % mode, bpy.ops.image.bfa_cursor_set.poll())
    # plain image: no cursor in View / Paint mode, as upstream
    plain = make_img("plain", W, H)
    set_pix(plain, gradient(W, H))
    sp.image = plain
    for mode in ('VIEW', 'PAINT'):
        sp.mode = mode
        sp.cursor_location = (-5000.0, -5000.0)
        yield 0.6
        a = shot("plain_%s_parked" % mode)
        sp.cursor_location = (0.5, 0.5)
        yield 0.6
        b = shot("plain_%s_cursor" % mode)
        d = int((np.abs(a - b).max(axis=2) > 0.1).sum())
        T.check("plain image, %s mode: no cursor drawn (%d pixels differ)" % (mode, d), d == 0)
        with ctx():
            T.check("plain image, %s mode: image.bfa_cursor_set refused" % mode, not bpy.ops.image.bfa_cursor_set.poll())
    # Image tab colour space on the flat alone
    sp.mode = 'VIEW'
    sp.image = fl()
    sp.cursor_location = (-5000.0, -5000.0)
    yield 0.5
    before = {l.name: hsh(l.image) for l in LS()}
    flat_before = hsh(fl())
    cs_before = colstate()
    fl().colorspace_settings.name = 'Linear Rec.709'      # what the Image tab's Color Space field does
    yield 1.0
    refresh()
    yield 0.5
    after = {l.name: hsh(l.image) for l in LS()}
    T.check("Image.colorspace_settings set on the flat by script: layer pixels unchanged", before == after, (before, after))
    T.log("flat hash before/after:", flat_before, hsh(fl()), "has_data", fl().has_data, "size", tuple(fl().size))
    T.log("colour state before:", cs_before)
    T.log("colour state after: ", colstate())
    cs = colstate()
    # Known limit, by script only: Image.colorspace_settings on the flat changes the flat alone. The Image tab no longer offers
    # that field for a layered image, it shows image.bfa_layers.colorspace (image_buttons.cc), checked by the screenshot below.
    T.log("script-set colour space of the flat alone leaves the layers as they were:", len({v[0] for v in cs.values()}) != 1)
    T.check("flat still has its pixels", fl().has_data and tuple(fl().size) == (W, H))
    fl().bfa_layers.colorspace = 'sRGB'
    yield 0.5
    cs = colstate()
    T.check("Color section puts all of them back to sRGB", {v[0] for v in cs.values()} == {'sRGB'}, cs)
    # the Image tab of a layered image: screenshot for the eye (no Save / Discard row, Color Space and View as Render of the painting)
    sp.show_region_ui = True
    yield 1.0
    try:
        next(r for r in S["area"].regions if r.type == 'UI').active_panel_category = 'Image'
    except Exception as e:
        T.log("could not switch the sidebar to the Image tab:", e)
    S["area"].tag_redraw()
    yield 1.0
    shot("image_tab")
    T.done()


run_gen(T, gen)
