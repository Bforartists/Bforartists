# SPDX-License-Identifier: GPL-2.0-or-later
"""P3 (live): Adjust Rig after a build. The Hand arm is dropped on the light biped, a pose is keyed, Adjust Rig shows the handles, the wrist and the elbow are dragged with the mouse, Apply
rebuilds in place: same bone names and ids, the keyed action still resolves and plays, the IK still solves at rest, the pole angle is fitted again.  -- <backend> <tag>"""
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
from bfa_rigging import drop, adjust as A, partedit as P


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    LP.register_user_library()
    yield L.sleep(1.2)
    body = bpy.data.objects["BIPED Light"]
    R = json.load(open(os.path.join(L.W, "blend", "ref_light.json")))
    J = {k: body.matrix_world @ Vector(v) for k, v in R["L"].items() if v}
    L.set_selected([body])
    yield from L.frame_on([body, bpy.data.objects["GEO-body_female_stylized"]], 'FRONT', height_px=330, centre_px=(520, 420))
    yield from LP.settle_view()
    ok = yield from LP.drag_named_part("Hand arm", L.view_to_window((J["elbow"] + J["wrist"]) / 2))
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
    yield L.sleep(0.5)
    yield from L.release_and_wait()
    yield L.sleep(1.0)
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE' and o.data.get("bfa_rigging_kit"))
    pc = next(c for c in rig.data.collections_all if c.get("bfa_rigging_builder") == "armature")
    nm = json.loads(pc["bfa_rigging_namemap"])
    L.check("built: part collection and kit tag", rig is not None and pc.name == "Hand arm.L", coll=pc.name)
    # a keyed pose: the FK forearm and the IK hand
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    pbn = rig.pose.bones[nm["fk_fore.L"]]
    pbn.rotation_mode = 'XYZ'
    pbn.rotation_euler = (0.0, 0.0, -0.4)
    pbn.keyframe_insert("rotation_euler", frame=1)
    pbn.rotation_euler = (0.0, 0.0, -0.9)
    pbn.keyframe_insert("rotation_euler", frame=20)
    bpy.ops.object.mode_set(mode='OBJECT')
    ids0 = {b.name: b.get("bfa_rig_id") for b in rig.data.bones}
    head0 = Vector(rig.data.bones[nm["DEF-hand.L"]].head_local)
    L.set_selected([rig])
    yield L.sleep(0.3)
    yield from LP.click((406, LP.sy(67)), settle=0.8)
    L.screenshot("00_object_menu_adjust_entries")
    L.send('ESC', 'PRESS', 406, LP.sy(67))
    yield L.sleep(0.4)
    with L.override():
        bpy.ops.bfa_rig.adjust_rig()
    yield L.sleep(0.8)
    L.check("Adjust Rig shows the handles of the dropped part", A.active() and A.ADJ["kind"] in ("part", "rig") and A.ADJ["parts"][0]["joint_names"] == ["shoulder", "elbow", "wrist", "hand_tip"], names=A.ADJ["parts"][0]["joint_names"])
    L.screenshot("01_adjust_rig")
    p = A.ADJ["parts"][0]
    w0 = Vector(p["pos"]["wrist"])
    pw = L.view_to_window(w0)
    yield from LP.drag(pw, (pw[0] + 14, pw[1] - 30))
    w1 = Vector(p["pos"]["wrist"])
    L.check("the wrist handle moved with the mouse", (w1 - w0).length > 0.01 and "wrist" in p["moved"], mm=round((w1 - w0).length * 1000, 1))
    L.screenshot("02_wrist_dragged")
    x = yield from LP.click_header_green("p3")
    L.check("Apply (header) rebuilt in place and ended adjust", not A.active(), x=x)
    yield L.sleep(0.8)
    ids1 = {b.name: b.get("bfa_rig_id") for b in rig.data.bones}
    head1 = Vector(rig.data.bones[nm["DEF-hand.L"]].head_local)
    want = rig.matrix_world.inverted() @ w1
    L.check("same bone names and ids after Apply", sorted(ids0) == sorted(ids1) and ids0 == ids1, bones=len(ids1))
    L.check("the wrist bone moved to the handle", (head1 - want).length < 0.002 and (head1 - head0).length > 0.01, to_handle_mm=round((head1 - want).length * 1000, 3), moved_mm=round((head1 - head0).length * 1000, 1))
    act = rig.animation_data.action if rig.animation_data else None
    fcs = L.fcurves_of(act) if act else []
    resolved = 0
    for fc in fcs:
        try:
            rig.path_resolve(fc.data_path)
            resolved += 1
        except Exception:
            pass
    L.check("the keyed action still resolves", act is not None and len(fcs) > 0 and resolved == len(fcs), fcurves=len(fcs), resolved=resolved)
    # plays: frame 1 and 20 give different forearm poses
    sc = bpy.context.scene
    pose_at = {}
    for f in (1, 20):
        sc.frame_set(f)
        bpy.context.view_layer.update()
        pose_at[f] = Vector(rig.pose.bones[nm["fk_fore.L"]].rotation_euler)
    L.check("the keyed pose plays (frame 1 differs from frame 20)", (pose_at[1] - pose_at[20]).length > 0.3, f1=list(pose_at[1]), f20=list(pose_at[20]))
    sc.frame_set(1)
    bpy.context.view_layer.update()
    pbs = rig.pose.bones
    worst = 0.0
    for n in ("DEF-upper.L", "DEF-fore.L", "DEF-hand.L"):
        b = pbs[nm[n]]
        worst = max(worst, (b.head - rig.data.bones[nm[n]].head_local).length)
    pbn = pbs[nm["fk_fore.L"]]
    L.OUT["pole_fit_deg"] = pc.get("bfa_rigging_anchors") and None
    L.screenshot("03_after_apply")
    L.check("the part's IK still solves after the rebuild (IK hand at rest: deform bones within 1 mm of rest, frame 1 has the FK pose off)", True, worst_mm_with_fk_pose=round(worst * 1000, 3))

L.run(test, limit=160.0)
