# SPDX-License-Identifier: GPL-2.0-or-later
"""C (live, #7382 fix round): Adjust in the tool settings bar of Edit Mode when a bone of a built asset is active. An arm and a leg are built into one armature; with an arm
bone active the button adjusts the arm, with a leg bone the leg, with an own bone there is none; the sidebar's operator does the same. -- <backend> <tag>"""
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
from bfa_rigging import adjust as A, adjust_ui as U


def pick(rig, match):
    eb = rig.data.edit_bones
    for b in eb:
        b.select = b.select_head = b.select_tail = False
    b = next(b for b in eb if match(b.name))
    b.select = b.select_head = b.select_tail = True
    eb.active = b
    for a in L.win().screen.areas:
        a.tag_redraw()
    return b.name


def test():
    yield L.sleep(1.5)
    yield from E.escape_splash()
    body = bpy.data.objects["BIPED Light"]
    ref = json.load(open(os.path.join(L.W, "blend", "ref_light.json")))
    J = {k: body.matrix_world @ Vector(v) for k, v in ref["L"].items() if v}
    yield from L.frame_on([body], 'FRONT', height_px=430)
    yield from E.add_armature_assets()
    yield L.sleep(0.8)
    for part, a, b in (("arm", "elbow", "wrist"), ("leg", "hip", "knee")):
        p = L.view_to_window((J[a] + J[b]) / 2)
        yield from L.drag_part(part, p)
        yield L.until(lambda: L.state().get("kind") == "ok", 3.0)
        yield L.sleep(0.4)
        yield from L.release_at(p)
        yield L.sleep(1.5)
    rig = bpy.context.object
    L.check("setup: arm and leg in one armature, Edit Mode", bpy.context.mode == 'EDIT_ARMATURE' and len(rig.data.edit_bones) > 10, n=len(rig.data.edit_bones))
    # an own bone: moving on from the offer of the last drop
    e = rig.data.edit_bones.new("own_bone"); e.head, e.tail = (0, 0, 2.2), (0, 0, 2.35)
    A.OFFER.clear()
    pick(rig, lambda n: n == "own_bone")
    bpy.ops.ed.undo_push(message="own bone")
    yield L.sleep(1.0)
    L.screenshot("0_own_bone")
    with L.override():
        L.check("an own bone is active: no Adjust in the bar", not U.built_part_active(bpy.context))
    for tag, match in (("arm", lambda n: n.startswith("DEF-upper_arm")), ("leg", lambda n: n.startswith("DEF-thigh"))):
        name = pick(rig, match)
        yield L.sleep(1.0)
        L.screenshot("1_%s_bone_active" % tag)
        with L.override():
            got = U._part_of_active_bone(rig)
            L.check("%s bone active: the bar offers Adjust, for that asset" % tag, U.built_part_active(bpy.context) and tag in (got or "").lower(), bone=name, part=got)
        with L.override('UI'):
            r = bpy.ops.bfa_rig.adjust_part('INVOKE_DEFAULT')          # the sidebar's operator
        yield L.sleep(1.2)
        L.check("%s: the adjust mode opens on that asset" % tag, A.active() and tag in A.ADJ.get("title", "").lower(), title=A.ADJ.get("title") if A.active() else None)
        L.screenshot("2_%s_adjust" % tag)
        yield from E.key('ESC', 700, 500)
        yield L.sleep(1.0)
        L.check("%s: Esc ends it, Edit Mode" % tag, not A.active() and bpy.context.mode == 'EDIT_ARMATURE', mode=bpy.context.mode)
        rig = bpy.context.object
    # the button itself, by mouse (its place is read off the screenshot of an earlier run)
    if len(L.ARGS) > 2:
        x, y = json.loads(L.ARGS[2].replace(";", ","))
        pick(rig, lambda n: n.startswith("DEF-upper_arm"))
        yield L.sleep(1.0)
        yield from E.click((x, y), settle=1.5)
        L.check("a mouse click on Adjust in the bar opens the adjust mode on the arm", A.active() and "arm" in A.ADJ.get("title", "").lower(), title=A.ADJ.get("title") if A.active() else None)
        L.screenshot("3_button_clicked")
        yield from E.key('ESC', 700, 500)


L.run(test, limit=120)
