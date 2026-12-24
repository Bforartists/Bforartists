# SPDX-License-Identifier: GPL-2.0-or-later
"""P9 (live), two windows. Phase a: the hand-built arm is made a part and the sidebar's Save to Library button is clicked (the folder is set; a second save asks before it overwrites).
Phase b (a different file, a fresh window): the library folder is registered the way the add-on preference does at start-up, the part is in the shelf, and it is dropped on the light biped.
-- <backend> <tag> a|b"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import live_p as LP
import bpy
from mathutils import Vector
from bfa_rigging import drop, adjust as A, partedit as P, contract as C

FOLDER = os.path.join(L.W, "library", "p9")
WHICH = L.ARGS[2] if len(L.ARGS) > 2 else "a"


def phase_a():
    wm = bpy.context.window_manager
    import shutil
    shutil.rmtree(FOLDER, ignore_errors=True)
    os.makedirs(FOLDER)
    rig = bpy.data.objects["Arm FKIK"]
    for k in ("bfa_rigging_part", "bfa_rigging_part_version"):
        del rig[k]
    L.set_selected([rig])
    pts = [rig.matrix_world @ b.head_local for b in rig.data.bones] + [rig.matrix_world @ b.tail_local for b in rig.data.bones]
    yield from LP.frame_points(pts, 430, (470, 430))
    yield from LP.click((1068, LP.sy(337)), settle=0.5)
    P.begin(bpy.context, rig)
    P.PE["c"]["name"], P.PE["c"]["label"] = "Saved arm", "Saved arm"
    ok, msgs = P.mark_as_part(bpy.context)
    P.end_session()
    yield L.sleep(0.8)
    L.check("P9a: the arm is a part", ok and rig.asset_data is not None, msgs=msgs)
    wm.bfa_rig_library_folder = FOLDER
    yield L.sleep(0.5)
    L.screenshot("a_00_marked")
    L.set_selected([rig])
    yield L.sleep(0.4)
    yield from LP.click((970, LP.sy(299)), settle=1.2)          # Save to Library (sidebar, Rig tab)
    path = os.path.join(FOLDER, "saved_arm.blend")
    L.check("P9a: the click on Save to Library wrote <folder>/<name>.blend", os.path.exists(path), path=os.path.basename(path), size=os.path.getsize(path) if os.path.exists(path) else 0)
    L.screenshot("a_01_saved")
    t0 = os.path.getmtime(path) if os.path.exists(path) else 0
    yield from LP.click((970, LP.sy(299)), settle=1.2)          # a second save: the confirm dialog asks, nothing is written
    L.screenshot("a_02_overwrite_dialog")
    L.check("P9a: a second save opened a question and wrote nothing", os.path.getmtime(path) == t0, mtime_same=os.path.getmtime(path) == t0)
    L.send('ESC', 'PRESS', 600, 400)
    yield L.sleep(0.6)
    L.check("P9a: the library folder is an asset library of this session", any(l.name == "Rig Kit User Assets" and os.path.normcase(os.path.abspath(l.path)) == os.path.normcase(os.path.abspath(FOLDER)) for l in bpy.context.preferences.filepaths.asset_libraries))


def phase_b():
    wm = bpy.context.window_manager
    P.register_library(bpy.context, FOLDER)
    yield L.sleep(1.2)
    body = bpy.data.objects["BIPED Light"]
    R = json.load(open(os.path.join(L.W, "blend", "ref_light.json")))
    J = {k: body.matrix_world @ Vector(v) for k, v in R["L"].items() if v}
    L.set_selected([body])
    yield from L.frame_on([body], 'FRONT', height_px=430, centre_px=(500, 400))
    yield from LP.settle_view()
    L.screenshot("b_00_shelf")
    ok = yield from LP.drag_named_part("Saved arm", L.view_to_window((J["elbow"] + J["wrist"]) / 2))
    L.check("P9b: in a new file the saved part is in the shelf and can be dragged (tile %s)" % L.OUT.get("tile_index"), ok)
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
    yield L.sleep(0.5)
    yield from L.release_and_wait()
    yield L.sleep(1.0)
    how = yield from LP.build_released("p9b")
    rig = next((o for o in bpy.data.objects if o.type == 'ARMATURE' and o.data.get("bfa_rigging_kit")), None)
    L.check("P9b: built from the library file", rig is not None and any(c.name.startswith("Saved arm") for c in rig.data.collections_all), how=how, colls=[c.name for c in rig.data.collections_all][:8] if rig else None)
    L.screenshot("b_01_built")


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(0.8)
    yield from (phase_a() if WHICH == "a" else phase_b())

L.run(test, limit=140.0)
