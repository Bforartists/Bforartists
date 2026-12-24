# SPDX-License-Identifier: GPL-2.0-or-later
"""E3 + E4 + E5 (live, #7382): the object and pose shelves are the built-in ones and offer no armature asset; the mode dropdown enters and leaves Asset Edit Mode by mouse with the
right button text and the transform settings drawn in every mode; with the add-on off the interface script changes are invisible and raise nothing. -- <backend> <tag>"""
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
import bfa_rigging
from bfa_rigging import partedit as P, entry
import bl_ui.space_view3d as sv

# read off screenshot e4p_opengl_mode_menu (1300x800 window, window coordinates y up)
MODE_BUTTON = (63, 733)
ITEM = dict(OBJECT=(90, 700), EDIT=(84, 680), ASSET=(100, 660), POSE=(86, 640))
ITEM_POSE_ONLY_ARMATURE = ITEM


def label():
    out = None
    for h in sv.VIEW3D_MT_object_mode.label_hooks:
        with L.override():
            got = h(bpy.context)
        if got is not None:
            out = got[0]
    return out


def pick(which, shot=None):
    yield from E.click(MODE_BUTTON, settle=0.8)
    if shot:
        L.screenshot(shot)
    yield from E.click(ITEM[which], settle=1.0)


def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    body = bpy.data.objects["BIPED Light"]
    ref = json.load(open(os.path.join(L.W, "blend", "ref_light.json")))
    J = {k: body.matrix_world @ Vector(v) for k, v in ref["L"].items() if v}
    yield from L.frame_on([body], 'FRONT', height_px=430)
    yield from E.add_armature_assets()
    yield L.sleep(0.6)
    forearm = L.view_to_window((J["elbow"] + J["wrist"]) / 2)
    yield from L.drag_part("arm", forearm)
    yield L.until(lambda: L.state().get("kind") == "ok", 3.0)
    yield from L.release_at(forearm)
    yield L.sleep(1.0)
    rig = bpy.context.object
    L.check("setup: an arm is built in Edit Mode", bpy.context.mode == 'EDIT_ARMATURE' and len(rig.data.edit_bones) > 5)
    L.screenshot("00_edit_built")
    # --- E4
    yield from pick('ASSET', "01_menu")
    L.check("E4: the mode menu enters Asset Edit Mode", P.active(), mode=bpy.context.mode, label=label())
    L.check("E4: the button reads Asset Edit Mode", label() == "Asset Edit Mode", label=label())
    L.screenshot("02_asset_edit_mode")
    yield from pick('OBJECT', "03_menu_in_asset_mode")
    L.check("E4: choosing Object Mode ends it, draft kept on the armature", not P.active() and bpy.context.mode == 'OBJECT' and "bfa_rigging_part" in rig, active=P.active(), mode=bpy.context.mode, keys=[k for k in rig.keys()], label=label())
    L.screenshot("04_object_mode")
    yield from pick('POSE')
    L.check("E4: Pose Mode from the same list", bpy.context.mode == 'POSE', mode=bpy.context.mode)
    L.screenshot("05_pose_mode")
    L.check("E3: the pose shelf is not ours", L.active_shelf() != "VIEW3D_AST_bfa_rig_parts", shelf=L.active_shelf(), regions=L.regions_info().get("ASSET_SHELF"))
    yield from pick('ASSET')
    L.check("E4: Asset Edit Mode from Pose Mode", P.active(), mode=bpy.context.mode)
    L.screenshot("06_asset_from_pose")
    yield from pick('EDIT')
    L.check("E4: Edit Mode from Asset Edit Mode", not P.active() and bpy.context.mode == 'EDIT_ARMATURE' and label() is None, mode=bpy.context.mode, label=label())
    L.screenshot("07_edit_again")
    # --- E3: the object shelf
    yield from pick('OBJECT')
    L.check("E3: object mode: the built-in object shelf", L.active_shelf() == "VIEW3D_AST_object", shelf=L.active_shelf())
    yield from E.click((78, 800 - 664), settle=1.0)          # the All tab
    yield from E.click((975, 800 - 661), settle=0.5)          # the search field
    for ch in "Arm":
        L.send(ch.upper(), 'PRESS', 975, 139, unicode=ch)
        L.send(ch.upper(), 'RELEASE', 975, 139)
        yield L.sleep(0.1)
    yield from E.key('RET', 975, 139)
    yield L.sleep(2.0)
    L.screenshot("08_object_shelf_search_arm")
    sv.VIEW3D_AST_object.hidden_tags.discard("bfa_rig_part")
    for a in L.win().screen.areas:
        for r in a.regions:
            if r.type in ('ASSET_SHELF', 'ASSET_SHELF_HEADER'):
                r.tag_redraw()
    yield from E.click((140, 800 - 664), settle=0.8)          # another tab and back: the list is filtered again
    yield from E.click((78, 800 - 664), settle=2.0)
    L.screenshot("09_contrast_without_the_hidden_tag")
    sv.VIEW3D_AST_object.hidden_tags.add("bfa_rig_part")
    # --- E5: the add-on off
    bfa_rigging.unregister()
    yield L.sleep(1.0)
    L.check("E5: hooks empty with the add-on off", not sv.VIEW3D_MT_object_mode.draw_hooks and not sv.VIEW3D_MT_object_mode.label_hooks and not sv.VIEW3D_HT_header.overlay_hooks and not sv.VIEW3D_AST_object.hidden_tags)
    L.set_selected([rig])
    yield L.sleep(0.5)
    yield from E.click(MODE_BUTTON, settle=1.0)
    L.screenshot("10_addon_off_menu")
    yield from E.click(ITEM['EDIT'], settle=1.0)
    L.check("E5: the mode list still switches modes", bpy.context.mode == 'EDIT_ARMATURE', mode=bpy.context.mode)
    L.screenshot("11_addon_off_edit")
    yield from E.key('TAB', 700, 500, ctrl=True)
    yield L.sleep(0.8)
    L.screenshot("12_addon_off_mode_pie")
    yield from E.key('ESC', 700, 500)

L.run(test)
