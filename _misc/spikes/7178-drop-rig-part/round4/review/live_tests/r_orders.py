# SPDX-License-Identifier: GPL-2.0-or-later
"""Review R-ORDERS on the bare light biped: the parts in orders the builder did not try, and the paths around them.
  mode "arms_first": Arm L, Arm R (no spine yet), Spine, Spine again, Leg L / Leg R on the hip rings; then: does turning the chest carry the arms?
  mode "leg_first":  Leg L from the thigh with no spine, then Spine, then Leg R on its hip ring.
  mode "undo":       Spine, Arm L, Arm R, Leg L with real Ctrl+Z after the last two and Ctrl+Shift+Z back; Remove Last Built Part twice; a drop in Pose Mode.
-- <backend> <tag> <mode>"""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import rv_boot as RV
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
from mathutils import Vector
from bfa_rigging import drop

MODE = L.ARGS[2] if len(L.ARGS) > 2 else "arms_first"
BODY = "BIPED Light"
perf = time.perf_counter


def rig_info():
    rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    out = []
    for r in rigs:
        parts = sorted(c.name for c in r.data.collections_all if "bfa_rig_kind" in c)
        out.append(dict(name=r.name, bones=len(r.data.bones), parts=parts))
    return out


def drop_part(part, p, label, expect_ok=True):
    yield from L.drag_part(part, p)
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
    yield L.sleep(0.5)
    st = L.state(); t = st.get("tube") or {}
    rec = dict(label=label, kind=st.get("kind"), reason=st.get("reason"), attach=st.get("attach"),
               socket=(st["sockets"][st["socket_index"]]["label"] if st.get("socket_index") is not None else None), length=round(t.get("length", 0.0), 2))
    L.screenshot("%s_mid" % label)
    yield from L.release_and_wait()
    rec["after"] = rig_info()
    rec["report"] = dict(armature=drop.LAST_BUILT.get("armature"), collection=drop.LAST_BUILT.get("collection"))
    L.OUT.setdefault("drops", []).append(rec)
    L.log("DROP", json.dumps(rec, default=str))
    L.screenshot("%s_after" % label)
    return rec


def sockets():
    return {s["bone"]: s for s in drop.find_sockets(bpy.context.scene, "limb_root,leg_root,head_root")}


def key(k, ctrl=False, shift=False):
    L.send(k, 'PRESS', *L.CUR[0], ctrl=ctrl, shift=shift); yield L.sleep(0.1)
    L.send(k, 'RELEASE', *L.CUR[0], ctrl=ctrl, shift=shift); yield L.sleep(0.8)


def parent_chain(rig, bone):
    out = []
    b = rig.data.bones.get(bone)
    while b is not None:
        out.append(b.name); b = b.parent
    return out


def chest_carries_arms(rig, body):
    """turn the chest (spine_chest, else spine_2) 0.4 rad about X; how far the left hand's vertices move (mm)"""
    import numpy as np
    pb = rig.pose.bones
    name = "spine_chest" if "spine_chest" in pb else ("spine_2" if "spine_2" in pb else None)
    if name is None:
        return None
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    hand = body.matrix_world @ Vector((0.85, 0.0, 1.41))
    c0 = np.array([tuple(v) for v in L.mesh_coords(body)])
    near_hand = np.linalg.norm(c0 - np.array(tuple(hand)), axis=1) < 0.08
    pb[name].rotation_mode = 'XYZ'; pb[name].rotation_euler = (0.4, 0.0, 0.0)
    bpy.context.view_layer.update()
    c1 = np.array([tuple(v) for v in L.mesh_coords(body)])
    mv = np.linalg.norm(c1 - c0, axis=1)[near_hand] * 1000
    hand_bone = [b for b in pb if b.name.startswith("ik_hand.L")] or [b for b in pb if b.name.startswith("DEF-hand.L")]
    res = dict(bone=name, hand_vertices=int(near_hand.sum()), hand_moved_mm_median=round(float(np.median(mv)), 1) if len(mv) else None)
    return res, name


def test():
    wm = bpy.context.window_manager
    wm.bfa_rig_kit = True
    body = bpy.data.objects[BODY]
    L.deselect_all()
    yield L.sleep(1.0)
    yield from L.frame_on([body], 'FRONT', height_px=430, centre_px=(500, 410))
    P = lambda x, z: L.view_to_window(body.matrix_world @ Vector((x, 0.0, z)))
    chest, armL, armR, thighL, thighR = P(0.0, 1.15), P(0.55, 1.41), P(-0.55, 1.41), P(0.1, 0.7), P(-0.1, 0.7)
    if MODE == "arms_first":
        yield from drop_part("arm", armL, "01_armL")
        yield from drop_part("arm", armR, "02_armR")
        yield from drop_part("spine", chest, "03_spine")
        yield from drop_part("spine", chest, "04_spine_again")
        S = sockets()
        L.OUT["sockets_after_spine"] = sorted(S)
        for side in "LR":
            if "SOCK-hip." + side in S:
                yield from drop_part("leg", L.view_to_window(S["SOCK-hip." + side]["pos"]), "05_leg" + side)
        rig = bpy.data.objects.get(BODY + " Rig")
        if rig is not None:
            L.OUT["arm_parents"] = {b: parent_chain(rig, b) for b in ("ik_upper_arm.L", "fk_upper_arm.L", "DEF-upper_arm.L", "ik_upper_arm.R")}
            L.OUT["leg_parents"] = {b: parent_chain(rig, b) for b in ("DEF-thigh.L", "fk_thigh.L") if b in rig.data.bones}
            r = chest_carries_arms(rig, body)
            if r:
                L.OUT["chest_turn"] = r[0]
                yield L.sleep(0.6)
                yield from L.frame_on([body], 'RIGHT', height_px=430, centre_px=(500, 410))
                L.screenshot("06_chest_turned_side")
                rig.pose.bones[r[1]].rotation_euler = (0, 0, 0)
                bpy.ops.object.mode_set(mode='OBJECT')
            from m2_common_rv import validate_rv
            L.OUT["validate"] = validate_rv(rig)
    elif MODE == "leg_first":
        yield from drop_part("leg", thighL, "01_legL_thigh_no_spine")
        yield from drop_part("spine", chest, "02_spine")
        S = sockets()
        if "SOCK-hip.R" in S:
            yield from drop_part("leg", L.view_to_window(S["SOCK-hip.R"]["pos"]), "03_legR_socket")
        rig = bpy.data.objects.get(BODY + " Rig")
        if rig is not None:
            L.OUT["leg_parents"] = {b: parent_chain(rig, b) for b in ("DEF-thigh.L", "DEF-thigh.R") if b in rig.data.bones}
    elif MODE == "undo":
        yield from drop_part("spine", chest, "01_spine")
        S = sockets()
        yield from drop_part("arm", L.view_to_window(S["SOCK-shoulder.L"]["pos"]), "02_armL")
        yield from drop_part("arm", L.view_to_window(S["SOCK-shoulder.R"]["pos"]), "03_armR")
        yield from drop_part("leg", L.view_to_window(S["SOCK-hip.L"]["pos"]), "04_legL")
        L.CUR[0] = (500, 300)
        L.send('MOUSEMOVE', 'NOTHING', 500, 300); yield L.sleep(0.3)
        hist = [("built 4 parts", rig_info(), len(bpy.data.objects[BODY].vertex_groups))]
        for k in range(2):
            yield from key('Z', ctrl=True)
            hist.append(("ctrl+z #%d" % (k + 1), rig_info(), len(bpy.data.objects[BODY].vertex_groups)))
        for k in range(2):
            yield from key('Z', ctrl=True, shift=True)
            hist.append(("ctrl+shift+z #%d" % (k + 1), rig_info(), len(bpy.data.objects[BODY].vertex_groups)))
        L.OUT["undo_history"] = hist
        for h in hist:
            L.log("UNDO", json.dumps(h, default=str))
        L.screenshot("05_after_redo")
        # Remove Last Built Part, twice (the button's poll says whether it can)
        rem = []
        for k in range(2):
            ok = bpy.ops.bfa_rig.remove_last.poll()
            if ok:
                with L.override():
                    bpy.ops.bfa_rig.remove_last()
            rem.append(dict(poll=ok, after=rig_info()))
        L.OUT["remove_last"] = rem
        L.log("REMOVE", json.dumps(rem, default=str))
        # Ctrl+Z after a remove: is the removal one undo step?
        yield from key('Z', ctrl=True)
        L.OUT["undo_after_remove"] = rig_info()
        L.log("UNDO_AFTER_REMOVE", json.dumps(L.OUT["undo_after_remove"]))
        # a drop in Pose Mode on the multi-part rig: remove the right leg first if it is there, then drop it again in Pose Mode
        rig = bpy.data.objects.get(BODY + " Rig")
        L.deselect_all()
        rig.select_set(True); bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode='POSE')
        yield L.sleep(0.5)
        S = sockets()
        L.screenshot("06_pose_mode_ready")
        rec = yield from drop_part("leg", L.view_to_window(S["SOCK-hip.R"]["pos"]), "07_legR_in_pose_mode")
        L.OUT["pose_mode_drop"] = dict(mode_after=bpy.context.mode, rec=rec)
        L.log("POSEDROP", bpy.context.mode)
    L.check("no draw handler left", not drop._session_handles)
    L.OUT["final"] = rig_info()
    out = os.path.join(os.path.dirname(L.W), "tmp", "r_orders_%s_%s.blend" % (MODE, L.BACKEND))
    try:
        if bpy.context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        bpy.ops.wm.save_as_mainfile(filepath=out, compress=True, copy=True)
    except Exception as ex:
        L.log("save failed", ex)


L.run(test, limit=185.0)
