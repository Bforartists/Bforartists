"""REVIEW v6.0 item 2: NLA robustness, plain biped, Layer. -- <out> <case>
cases: pushdown (the animator pushes the action down after a contact, then poses), switch (another active action), tweak (NLA tweak mode on a strip, then a pose),
reload (save + reload: layer action users / fake user, then a pose), axisangle (the left leg chain in axis-angle), locked (rotation of the left shin locked), second (a second armature with its own action)"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv, json, time, numpy as np, bpy
A = sys.argv[sys.argv.index("--") + 1:]; OUT, CASE = A[0], A[1]
if CASE == "second":   # a second armature (a copy of the first, moved aside) with its own action, before the tool starts
    src = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; cp = src.copy(); cp.data = src.data.copy(); cp.name = "Second rig"; bpy.context.scene.collection.objects.link(cp); cp.location.x += 2.0
    cp.animation_data_create(); a2 = bpy.data.actions.new("Second action"); cp.animation_data.action = a2; cp.pose.bones[0].keyframe_insert("location", frame=1); cp.pose.bones[0].location.x = 0.3; cp.pose.bones[0].keyframe_insert("location", frame=20)
G = rv.init("plain", OUT); C, R, S, E, V60, LAY = G["C"], G["R"], G["S"], G["E"], G["V60"], G["LAY"]
RES = dict(case=CASE, code=rv.CODE); sc = rv.sc(); sc.frame_start = 1; sc.frame_end = 24; H = R.height_world; fwd = np.array(R.fwd, float)
nm = lambda s: next(n for n in S.names if n.endswith(s)); foot = nm("LeftFoot"); hips = nm("Hips")
if CASE == "axisangle":
    for b in ("mixamorig:LeftUpLeg", "mixamorig:LeftLeg", "mixamorig:LeftFoot"):
        if b in R.pb: R.pb[b].rotation_mode = 'AXIS_ANGLE'
    C.R.rebind()
if CASE == "locked" and "mixamorig:LeftLeg" in R.pb: R.pb["mixamorig:LeftLeg"].lock_rotation = (True, True, True); R.pb["mixamorig:LeftLeg"].lock_rotation_w = True
for f in (1, 24): rv.at(f); rv.key_all(f)
rv.autokey(True); rv.at(1); rv.drag(hips, -fwd * 0.03 * H); rv.at(5); rv.toggle(foot); rv.at(9); rv.drag(hips, fwd * 0.05 * H); rv.at(12); rv.toggle(foot)
c = [x for x in E.holding() if x["jn"] == foot][0]; RES["hold_before"] = rv.joint_hold(c, rv.held_frames(c)); RES["layer_before"] = rv.layer_state()
if CASE == "second":
    o2 = bpy.data.objects["Second rig"]; RES["second_rig"] = dict(action=o2.animation_data.action.name if o2.animation_data and o2.animation_data.action else None, tracks=[t.name for t in o2.animation_data.nla_tracks], blend=o2.animation_data.action_blend_type)
if CASE == "axisangle":
    RES["layer_curves_axis_angle"] = sum(1 for fc in (LAY.cb_of(C).fcurves if LAY.cb_of(C) else []) if "rotation_axis_angle" in fc.data_path)
    RES["chain_rotation_modes"] = {b: R.pb[b].rotation_mode for b in ("mixamorig:LeftUpLeg", "mixamorig:LeftLeg", "mixamorig:LeftFoot")}
if CASE == "locked":
    ly = rv.ldump(); RES["layer_keys_on_locked_rotation"] = sum(len(v) for (dp, i), v in ly.items() if dp == 'pose.bones["mixamorig:LeftLeg"].rotation_quaternion')
    rv.at(8); q = R.pb["mixamorig:LeftLeg"].rotation_quaternion; tr = LAY.layer_parts(C)[0]; tr.mute = True; R.vl.update(); rv.at(8); q0 = R.pb["mixamorig:LeftLeg"].rotation_quaternion.copy(); tr.mute = False; rv.at(8)
    RES["locked_bone_turned_by_layer_deg"] = round(float(np.degrees(R.pb["mixamorig:LeftLeg"].rotation_quaternion.rotation_difference(q0).angle)), 2)
ad = rv.arm().animation_data
try:
    if CASE == "pushdown":
        act = ad.action; tr = ad.nla_tracks.new(); st = tr.strips.new(act.name, int(act.frame_range[0]), act); st.blend_type = ad.action_blend_type; ad.action = None   # what NLA > Push Down does
        RES["after_pushdown"] = rv.layer_state(); RES["contacts_seen"] = len(E.read())
        V = rv.series(range(1, 25)); RES["hold_after_pushdown"] = rv.joint_hold(c, rv.held_frames(c))
    elif CASE == "switch":
        other = bpy.data.actions.new("Other action"); sl = other.slots.new(id_type='OBJECT', name=rv.arm().name); ad.action = other
        RES["after_switch"] = rv.layer_state(); RES["contacts_seen"] = len(E.read())
    elif CASE == "tweak":
        tr = LAY.layer_parts(C)[0]; tr.lock = False; tr.strips[0].select = True; ad.use_tweak_mode = True; RES["tweak"] = ad.use_tweak_mode
    elif CASE == "reload":
        sp = os.path.join(os.environ["TEMP"], "reload.blend"); bpy.ops.wm.save_as_mainfile(filepath=sp)
        bpy.ops.wm.open_mainfile(filepath=sp); RES["after_reload_actions"] = [(a.name, a.users, a.use_fake_user) for a in bpy.data.actions]
        G2 = rv.init("plain", OUT); C, R, S, E, V60, LAY = G2["C"], G2["R"], G2["S"], G2["E"], G2["V60"], G2["LAY"]; rv.autokey(True)
        c = [x for x in E.holding() if x["jn"] == foot][0]; RES["hold_after_reload"] = rv.joint_hold(c, rv.held_frames(c)); RES["layer_after_reload"] = rv.layer_state()
    # then a pose inside the contact (a puppet action)
    rv.at(8); C.contact_report = None; t = time.perf_counter(); res, dt = rv.drag(nm("Spine2"), fwd * 0.03 * H); RES["pose_s"] = round(time.perf_counter() - t, 2)
    RES["msg"] = C.msg; RES["report_methods"] = list(((C.contact_report or {}).get("methods") or {}).keys()); RES["layer_after_pose"] = rv.layer_state()
    cs = [x for x in E.holding() if x["jn"] == foot]; RES["hold_after_pose"] = rv.joint_hold(cs[0], rv.held_frames(cs[0])) if cs else None; RES["counts_after_pose"] = rv.count_types()
    if CASE == "second":
        o2 = bpy.data.objects["Second rig"]; RES["second_rig_after"] = dict(action=o2.animation_data.action.name if o2.animation_data.action else None, tracks=[t.name for t in o2.animation_data.nla_tracks], blend=o2.animation_data.action_blend_type)
except Exception as e:
    import traceback; traceback.print_exc(); RES["error"] = repr(e)
rv.dumpj("nla2_%s.json" % CASE, RES); rv.log("NLA2", json.dumps(RES, default=str)[:2500])
