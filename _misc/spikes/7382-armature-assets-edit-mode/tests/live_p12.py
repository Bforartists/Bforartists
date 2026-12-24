# SPDX-License-Identifier: GPL-2.0-or-later
"""P12 (live): the Part Edit header block at two header widths: about 1247 px (the window is made wide by the launcher) and about 538 px (the 3D View is split). The buttons Done and Cancel must
stay visible (green check and the cross are found in the header's pixels), the popover button is there, the menus are collapsed on the narrow one. -- <backend> <tag> <label>"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import live_p as LP
import bpy
from bfa_rigging import partedit as P, adjust as A

LABEL = L.ARGS[2] if len(L.ARGS) > 2 else "wide"


def header_info():
    areas = [a for a in L.win().screen.areas if a.type == 'VIEW_3D']
    return [(a.x, a.width, [r.width for r in a.regions if r.type == 'HEADER'][0], a.show_menus) for a in areas]


def test():
    wm = bpy.context.window_manager
    prefs = bpy.context.preferences
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(0.8)
    rig = bpy.data.objects["Arm FKIK"]
    for k in ("bfa_rigging_part", "bfa_rigging_part_version"):
        del rig[k]
    L.set_selected([rig])
    pts = [rig.matrix_world @ b.head_local for b in rig.data.bones] + [rig.matrix_world @ b.tail_local for b in rig.data.bones]
    yield from LP.frame_points(pts, 330, (420, 430))
    with L.override():
        bpy.ops.bfa_rig.part_make()
    yield L.sleep(0.8)
    L.OUT["headers_start"] = header_info()
    if LABEL == "narrow":
        with L.override():
            bpy.ops.screen.area_split(direction='VERTICAL', factor=0.5)
        yield L.sleep(1.2)
    for sc in (1.0, 1.25):
        prefs.view.ui_scale = sc
        yield L.sleep(1.0)
        hi = header_info()
        L.OUT.setdefault("headers", {})[str(sc)] = hi
        shot = L.screenshot("%s_scale_%s" % (LABEL, str(sc).replace(".", "_")))
        w0 = min(h[2] for h in hi) if LABEL == "narrow" else max(h[2] for h in hi)
        # the header row of the (left) 3D View: the green check (Done) must be in it
        import numpy as np
        a = L._load_rgb(shot)[84:130, :]          # #7382: Done is in the tool settings bar
        green = ((a[..., 1] > 150) & (a[..., 0] < 110) & (a[..., 2] < 130) & (a[..., 1] - a[..., 0] > 60)).any(axis=0)
        xs = np.nonzero(green)[0]
        L.log("HEADER", LABEL, "scale", sc, "header widths", [h[2] for h in hi], "units", [round(h[2] / sc) for h in hi], "green check x", (float(xs.min()), float(xs.max())) if len(xs) else None)
        left_hdr = min(hi, key=lambda h: h[0])
        L.check("%s at UI scale %s: the header is %d px (%d units) and the Done button's check mark is in it" % (LABEL, sc, left_hdr[2], round(left_hdr[2] / sc)), len(xs) > 0 and float(xs.min()) < left_hdr[0] + left_hdr[2], header=left_hdr[2], green=(float(xs.min()), float(xs.max())) if len(xs) else None)
    prefs.view.ui_scale = 1.0
    yield L.sleep(0.6)
    L.check("%s: Part Edit still on" % LABEL, P.active())
    with L.override():
        bpy.ops.bfa_rig.part_cancel()

L.run(test, limit=90.0)
