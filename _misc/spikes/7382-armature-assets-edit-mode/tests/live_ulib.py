# SPDX-License-Identifier: GPL-2.0-or-later
"""A (live, #7382 fix round): an armature asset in an ordinary user asset library (a folder that is not the add-on's). The library is registered in the private settings of this
window only. The Armature Edit Mode shelf lists the asset with the library selector on All and on that library, and the smart drop from it builds and fits.
-- <backend> <tag> <library folder> <click positions as name:x:y ...>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import live_e as E
import bpy
from mathutils import Vector

LIB = L.ARGS[2]
POS = {a.split(":")[0]: (int(a.split(":")[1]), int(a.split(":")[2])) for a in L.ARGS[3:]}


def test():
    L.log("ARGS", L.ARGS)
    yield L.sleep(1.5)
    yield from E.escape_splash()
    libs = bpy.context.preferences.filepaths.asset_libraries
    for i in range(len(libs) - 1, -1, -1):
        if libs[i].name == "My Assets":
            libs.remove(libs[i])
    lib = libs.new(name="My Assets", directory=LIB)
    L.check("an ordinary library is registered, not the add-on's folder", "bfa_rigging" not in lib.path, libraries=[l.name for l in libs])
    body = bpy.data.objects["BIPED Light"]
    ref = json.load(open(os.path.join(L.W, "blend", "ref_light.json")))
    J = {k: body.matrix_world @ Vector(v) for k, v in ref["L"].items() if v}
    yield from L.frame_on([body], 'FRONT', height_px=430)
    yield from E.add_armature_assets()
    yield L.sleep(1.5)
    L.screenshot("0_shelf_all")
    if "lib_menu" not in POS:
        return
    target = L.view_to_window((J["elbow"] + J["wrist"]) / 2)

    def built():
        return {b.name for b in bpy.context.object.data.edit_bones}

    def drop_tile(index, tag, label):
        """drag the tile at `index` onto the arm, release, measure the joints of the new deform bones against the mesh's marked joints, undo"""
        before = built()
        p0 = L.shelf_item_pos(index)
        from bfa_rigging import drop
        n0 = len(drop.INVOKES)
        yield from L.drag_to(p0, target)
        yield L.until(lambda: L.state().get("kind") == "ok", 4.0)
        yield L.sleep(0.5)
        st = dict(L.state())
        L.screenshot(tag + "_preview")
        yield from L.release_at(target)
        yield L.sleep(1.5)
        rig = bpy.context.object
        new = [b for b in rig.data.edit_bones if b.name not in before]
        ends = [rig.matrix_world @ v for b in new if b.use_deform for v in (b.head, b.tail)]
        miss = {k: round(1000 * min((e - J[k]).length for e in ends), 1) for k in ("shoulder", "elbow", "wrist") if k in J and ends}
        L.check("%s: the drop builds" % label, st.get("kind") == "ok" and len(new) > 3 and len(miss) == 3, preview=st.get("kind"), drags_started=len(drop.INVOKES) - n0, new_bones=len(new), joint_miss_mm=miss, names=sorted(b.name for b in new)[:6])
        L.screenshot(tag + "_built")
        yield from E.key('Z', 600, 400, ctrl=True)
        L.send('LEFT_CTRL', 'RELEASE', 600, 400)          # a simulated Ctrl+Z leaves Ctrl down for the next events
        yield L.sleep(1.0)
        L.check("%s: undo takes it out again" % label, built() == before, mode=bpy.context.mode, bones=len(built()))

    yield from drop_tile(0, "a_shipped", "add-on's own library, shipped Arm (library All)")
    yield from drop_tile(3, "b_user_all", "User Arm with the library selector on All")
    yield from E.click(POS["lib_menu"], settle=1.0)
    yield from E.click(POS["lib_drop"], settle=1.0)
    yield from E.click(POS["my_lib"], settle=1.5)
    for p in ((400, 300), (600, 400), (700, 450)):          # leave the popover far behind: it closes
        L.send('MOUSEMOVE', 'NOTHING', *p)
        yield L.sleep(0.4)
    yield from E.key('ESC', 700, 450)
    yield L.sleep(1.0)
    L.screenshot("3_shelf_my_library")
    yield from drop_tile(0, "c_user_lib", "User Arm with the library selector on My Assets")


L.run(test, limit=150)
