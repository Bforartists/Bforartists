# SPDX-License-Identifier: GPL-2.0-or-later
"""A6 / A7 / menus (live): the five-part character built by dropping parts (round 4's flow), then every way to the adjust mode: the Object menu, the sidebar Rig tab, the tool shelf Rig tab; Adjust Rig
shows the handles of all parts; the shared shoulder socket and a knee are dragged with the mouse; Apply (header click) rebuilds only the parts that changed; then Edit Mode on the kit rig shows the
header block and Adjust Rig works from there.  -- <backend> <tag>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
from mathutils import Vector
from bfa_rigging import drop, adjust as A, adjust_ui
from m2_common import validate
from tcommon import tear_probe

APPLY_BTN = (880, 707)
EDIT_ADJUST_RIG = (85, 629)          # #7382: the tool shelf's Rig tab; the header no longer has a standing button
EDIT_APPLY = (880, 707)          # #7382: the tool settings bar
MODE = L.ARGS[2] if len(L.ARGS) > 2 else "build"
POS = dict(menu_object=(406, 733), sidebar_rig_tab=(1069, 463), tool_rig_tab=(14, 518), sidebar_adjust_rig=(970, 629))


def click(p, dt=0.7):
    L.send('MOUSEMOVE', 'NOTHING', *p)
    yield L.sleep(0.3)
    L.send('LEFTMOUSE', 'PRESS', *p)
    yield L.sleep(0.1)
    L.send('LEFTMOUSE', 'RELEASE', *p)
    yield L.sleep(dt)


def drag_handle(pi, name, delta_px, steps=6):
    part = A.ADJ["parts"][pi]
    p0 = L.view_to_window(part["pos"][name])
    L.send('MOUSEMOVE', 'NOTHING', p0[0] + 2, p0[1] + 2); yield L.sleep(0.3)
    L.send('MOUSEMOVE', 'NOTHING', *p0); yield L.sleep(0.3)
    L.check("handle %s highlights" % name, A.ADJ.get("hot") is not None, hot=A.ADJ.get("hot"))
    L.send('LEFTMOUSE', 'PRESS', *p0); yield L.sleep(0.2)
    for k in range(1, steps + 1):
        L.send('MOUSEMOVE', 'NOTHING', p0[0] + delta_px[0] * k / steps, p0[1] + delta_px[1] * k / steps); yield L.sleep(0.07)
    L.send('LEFTMOUSE', 'RELEASE', p0[0] + delta_px[0], p0[1] + delta_px[1]); yield L.sleep(0.5)


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    body = bpy.data.objects["BIPED Light"]
    ref = json.load(open(os.path.join(L.W, "blend", "ref_light.json")))
    J = {s: {k: body.matrix_world @ Vector(v) for k, v in ref[s].items() if v} for s in "LR"}
    if MODE == "build":
        L.set_selected([body])
        yield from L.frame_on([body], 'FRONT', height_px=430)
        chest = (J["L"]["shoulder"] + J["R"]["shoulder"]) / 2 - Vector((0, 0, 0.18))
        yield from L.drag_part("spine", L.view_to_window(chest))
        yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
        yield L.sleep(0.4)
        L.check("spine found under the cursor", L.state().get("kind") == "ok", reason=L.state().get("reason"))
        yield from L.release_and_wait()
        yield L.sleep(0.5)
        rig = bpy.data.objects.get(body.name + " Rig")
        L.check("spine built", rig is not None)
        A.clear_offer()
        socks = {s["bone"]: s for s in drop.find_sockets(bpy.context.scene, "limb_root,leg_root,head_root")}
        for part, fmt in (("arm", "SOCK-shoulder.%s"), ("leg", "SOCK-hip.%s")):
            for side in "LR":
                s = socks[fmt % side]
                yield from L.drag_part(part, L.view_to_window(s["pos"]))
                yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
                yield L.sleep(0.4)
                yield from L.release_and_wait()
                A.clear_offer()
        v = validate(rig)
        L.check("five parts built", sorted(v["parts"]) == ["Arm.L", "Arm.R", "Leg.L", "Leg.R", "Spine"], parts=v["parts"])
        L.check("every part stored its anchors and the armature is tagged as a kit rig", rig.data.get("bfa_rigging_kit") == 1 and len([c for c in rig.data.collections_all if "bfa_rigging_anchors" in c]) == 5)

        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(L.W, "blend", "five_parts_light.blend"), copy=True)
    else:
        rig = bpy.data.objects[body.name + " Rig"]
        L.set_selected([rig])
        yield from L.frame_on([body], 'FRONT', height_px=430)
    # the rig is selected; Object Mode. A keyed pose on the left forearm
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
    pb["ik_hand.L"]["ik"] = 0.0
    pb["fk_forearm.L"].rotation_mode = 'XYZ'
    pb["fk_forearm.L"].rotation_euler = (0.4, 0, 0); pb["fk_forearm.L"].keyframe_insert("rotation_euler", frame=1)
    pb["fk_forearm.L"].rotation_euler = (0.9, 0, 0); pb["fk_forearm.L"].keyframe_insert("rotation_euler", frame=20)
    bpy.ops.object.mode_set(mode='OBJECT')
    own = {}
    for c in rig.data.collections_all:
        if "bfa_rigging_bones" in c:
            for bn in json.loads(c["bfa_rigging_bones"]):
                own[bn] = c.name
    bones0 = {b.name: (tuple(round(x, 6) for x in b.head_local), b.get("bfa_rig_id")) for b in rig.data.bones}
    yield L.sleep(0.6)
    L.screenshot("00_five_parts")
    # ---------------------------------------------------------------- the three places of the operators (Object Mode)
    yield from click(POS["menu_object"])
    L.screenshot("01_menu_object")
    L.send('ESC', 'PRESS', 600, 400); yield L.sleep(0.1); L.send('ESC', 'RELEASE', 600, 400); yield L.sleep(0.4)
    yield from click(POS["sidebar_rig_tab"])
    L.screenshot("02_sidebar_rig_tab")
    yield from click(POS["tool_rig_tab"])
    L.screenshot("03_toolshelf_rig_tab")
    yield L.sleep(0.2)
    # ---------------------------------------------------------------- Adjust Rig from the sidebar button
    yield from click(POS["sidebar_adjust_rig"], dt=1.0)
    L.check("Adjust Rig (sidebar button) opened the adjust mode with every part", A.active() and A.ADJ["kind"] == "rig" and len(A.ADJ["parts"]) == 5, kind=A.ADJ.get("kind"), parts=[p["label"] for p in A.ADJ.get("parts", [])], anchors=len(A.ADJ.get("flat", [])), links=len(A.ADJ.get("links", [])))
    L.screenshot("04_adjust_rig")
    by = {p["label"]: i for i, p in enumerate(A.ADJ["parts"])}
    # the shared shoulder socket (the spine's socket and the arm's shoulder are one point): drag it 30 px up
    sp_i, ar_i = by["Spine"], by["Arm.L"]
    p_before = {k: v.copy() for k, v in A.ADJ["parts"][ar_i]["pos"].items()}
    yield from drag_handle(sp_i, "sock_shoulder_L", (0, 30))
    moved = {p["label"]: sorted(p["moved"]) for p in A.ADJ["parts"] if p["moved"]}
    L.OUT["after_shared_drag"] = moved
    L.check("dragging the shared shoulder socket moved the spine's socket and the arm's shoulder", "sock_shoulder_L" in moved.get("Spine", []) and "shoulder" in moved.get("Arm.L", []), moved=moved)
    # a knee: 14 px to the character's left
    kp = A.ADJ["parts"][by["Leg.L"]]["pos"]["knee"]
    yield from drag_handle(by["Leg.L"], "knee", (10, 0))
    moved = {p["label"]: sorted(p["moved"]) for p in A.ADJ["parts"] if p["moved"]}
    L.OUT["after_knee_drag"] = moved
    L.check("the knee handle was dragged", "knee" in moved.get("Leg.L", []), moved=moved)
    L.screenshot("05_shoulder_and_knee_moved")
    changed = sorted(p["label"] for p in A.ADJ["parts"] if A.moved_anchors(p))
    L.OUT["changed_parts"] = changed
    # Apply (header)
    yield from click(APPLY_BTN, dt=2.0)
    L.check("Apply ended the adjust mode", not A.active(), adjusting=A.active())
    bones1 = {b.name: (tuple(round(x, 6) for x in b.head_local), b.get("bfa_rig_id")) for b in rig.data.bones}
    moved_b = sorted(n for n in bones0 if bones0[n][0] != bones1[n][0])
    by_part = {}
    for n in moved_b:
        by_part[own.get(n, "shared")] = by_part.get(own.get(n, "shared"), 0) + 1
    L.OUT["bones_moved_by_part"] = by_part
    L.check("only the changed parts were rebuilt (Arm.R and Leg.R untouched), same bone names and ids", sorted(by_part) == ["Arm.L", "Leg.L", "Spine"] and sorted(bones0) == sorted(bones1) and all(bones0[n][1] == bones1[n][1] for n in bones0),
            by_part=by_part, changed=changed)
    act = rig.animation_data.action
    fcs = L.fcurves_of(act)
    bpy.context.scene.frame_set(10)
    v10 = rig.pose.bones["fk_forearm.L"].rotation_euler[0]
    bpy.context.scene.frame_set(1)
    L.check("the keyed pose still resolves and plays", len(fcs) == 3 and all(rig.path_resolve(fc.data_path, False) is not None for fc in fcs) and 0.4 < v10 < 0.9, fcurves=len(fcs), frame10=round(v10, 3))
    L.screenshot("06_applied")
    # ---------------------------------------------------------------- the Pose menu
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    yield L.sleep(0.6)
    yield from click((357, 733))
    L.screenshot("06b_menu_pose")
    L.send('ESC', 'PRESS', 600, 400); yield L.sleep(0.1); L.send('ESC', 'RELEASE', 600, 400); yield L.sleep(0.4)
    bpy.ops.object.mode_set(mode='OBJECT')
    # ---------------------------------------------------------------- Edit Mode on the kit rig
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    yield L.sleep(0.8)
    L.screenshot("07_edit_mode_header")
    yield from click((401, 733))
    L.screenshot("07b_menu_armature_edit")
    L.send('ESC', 'PRESS', 600, 400); yield L.sleep(0.1); L.send('ESC', 'RELEASE', 600, 400); yield L.sleep(0.4)
    L.check("Edit Mode on a kit rig: the header block offers Adjust Rig (adjust is not forced)", bpy.context.mode == 'EDIT_ARMATURE' and adjust_ui.edit_kit(bpy.context) and not A.active(), mode=bpy.context.mode)
    yield from click(EDIT_ADJUST_RIG, dt=1.0)
    L.check("Adjust Rig from the Edit Mode header opened the adjust mode (still in Armature Edit Mode)", A.active() and A.ADJ["kind"] == "rig" and bpy.context.mode == 'EDIT_ARMATURE', kind=A.ADJ.get("kind"), mode=bpy.context.mode)
    L.screenshot("08_edit_mode_adjust_open")
    by = {p["label"]: i for i, p in enumerate(A.ADJ["parts"])}
    bones_e0 = {b.name: tuple(round(x, 6) for x in b.head_local) for b in rig.data.bones}
    yield from drag_handle(by["Arm.R"], "elbow", (-10, 0))
    L.check("an anchor was dragged in Edit Mode", "elbow" in A.ADJ["parts"][by["Arm.R"]]["moved"], moved=sorted(A.ADJ["parts"][by["Arm.R"]]["moved"]))
    L.screenshot("09_edit_mode_dragged")
    yield from click(EDIT_APPLY, dt=2.0)
    bones_e1 = {b.name: tuple(round(x, 6) for x in b.head_local) for b in rig.data.bones}
    nm = sorted(n for n in bones_e0 if bones_e0[n] != bones_e1[n])
    L.OUT["edit_mode_bones_moved"] = nm
    L.check("Apply from Edit Mode rebuilt Arm.R in place and Edit Mode is still on", not A.active() and bpy.context.mode == 'EDIT_ARMATURE' and nm and all(n.endswith(".R") for n in nm), mode=bpy.context.mode, moved=nm)
    L.screenshot("10_edit_mode_applied")
    bpy.ops.object.mode_set(mode='OBJECT')


L.run(test, limit=175.0)

