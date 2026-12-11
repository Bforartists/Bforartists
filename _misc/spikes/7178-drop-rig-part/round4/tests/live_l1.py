# SPDX-License-Identifier: GPL-2.0-or-later
"""L1: with the kit switch on, the active shelf of the 3D View is ours; with it off the built-in object shelf is back."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)      # a broken import must not leave the window open
import live_lib as L
import bpy


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    yield L.sleep(0.5)
    L.check("start: object shelf active", L.active_shelf() == "VIEW3D_AST_object", shelf=L.active_shelf())
    p_off = L.screenshot("00_kit_off")
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    for a in wm.windows[0].screen.areas:
        a.tag_redraw()
    yield L.sleep(1.0)
    L.check("kit on: our shelf active", L.active_shelf() == "VIEW3D_AST_bfa_rig_parts", shelf=L.active_shelf())
    L.OUT["regions"] = L.regions_info()
    p_on = L.screenshot("01_kit_on")
    box = (0, 673, 200, 748)       # the first tiles of the shelf region (image coordinates, top left origin)
    # the part's preview image (made by tools/make_parts.py) has a yellow, a blue and a green dot: all three must be in the tile
    dots = [(255, 210, 50), (120, 200, 255), (120, 255, 160)]
    on = [L.colour_count(p_on, c, box) for c in dots]
    off = [L.colour_count(p_off, c, box) for c in dots]
    L.check("our part tile is drawn in the shelf (the preview's three dot colours)", min(on) > 8 and min(off) == 0, dots_kit_on=on, dots_kit_off=off)
    wm.bfa_rig_kit = False
    yield L.sleep(1.0)
    L.check("kit off again: object shelf back", L.active_shelf() == "VIEW3D_AST_object", shelf=L.active_shelf())
    L.screenshot("02_kit_off_again")


L.run(test)
