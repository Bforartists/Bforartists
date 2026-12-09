"""Rebuild protocol on the Mixamo control rig (add-on enabled). Scenarios:
  ops        : operators on the finished rig (Create Control Rig again, Reconnect Rig, Zero Out, Fix FK foot, Update)
  rb_<keyed|set>_<same|edit> : strip control rig to the plain skeleton, run Create Control Rig again (mr.make_rig, bake_anim False)
  bake_<same|edit>           : Blender visual bake of the animation onto the deform bones, strip, Create Control Rig with Apply Animation (bake_anim True)
  time3      : three runs of Create Control Rig on the stripped skeleton
"""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mxlib import *
from mxlib import _fcurves
args = sys.argv[sys.argv.index("--")+1:]
scenario, out = args[0], args[1]
FILE = "<rigs>/mixamo__biped_light.blend"
CFG = json.load(open("<work>/engines/mixamo/configs/mixamo__biped_light.json"))
WORK = "<work>/engines/mixamo/work"
enable_addon()
R = {"scenario": scenario}
def load():
    bpy.ops.wm.open_mainfile(filepath=FILE)
    enable_addon()
    return get_rig()
rig = get_rig(); activate(rig)
DEF = deform_names(rig)

if scenario == "ops":
    act = make_action(rig, CFG, True)
    base = record(rig, DEF)
    R["before"] = rig_summary(rig) | action_state(rig)
    res = {}
    for op in ("make_rig", "reconnect_rig", "fix_fk_foot_setup", "update", "zero_out"):
        activate(rig)
        try:
            poll = getattr(bpy.ops.mr, op).poll()
        except Exception as e: poll = "poll error " + str(e)
        e = None
        if poll is True:
            try: r = getattr(bpy.ops.mr, op)('EXEC_DEFAULT'); 
            except Exception as ex: r = "ERR " + str(ex)[:200]
        else: r = "not run"
        rr = rig_summary(rig)
        after = record(rig, DEF) if rig.animation_data and rig.animation_data.action else None
        res[op] = {"poll": poll, "result": str(r), "after": rr, "state": action_state(rig), "deform_diff_vs_before": diff(base, after) if after else "no action assigned"}
        if rig.animation_data is None or rig.animation_data.action is None: assign_action(rig, act)
    R["ops"] = res
elif scenario.startswith("rb_") or scenario == "time3":
    keyed = scenario.startswith("rb_keyed")
    edit = scenario.endswith("_edit")
    if scenario == "time3":
        times = []
        for i in range(3):
            rig = load(); strip_control_rig(rig); r, ms = make_rig(rig); times.append(round(ms, 1))
        R["make_rig_ms_3_presses"] = times
        R["note"] = "rough: other programs ran at the same time; includes custom-shape append"
    else:
        act = make_action(rig, CFG, keyed); act_name = act.name
        base = record(rig, DEF); R["baseline_summary"] = rig_summary(rig); R["baseline_state"] = action_state(rig)
        geom0 = bone_geometry(rig); w0 = weights_hash(rig)
        zero_pose(rig); rig.animation_data.action = None if False else rig.animation_data.action
        rest0 = None
        # rest mesh with no action
        a_keep = rig.animation_data.action; rig.animation_data.action = None; zero_pose(rig)
        rest0 = mesh_rest_coords(rig); rest_def0 = record(rig, DEF, frames=(1,))
        rig.animation_data.action = a_keep
        mp0 = {}
        for fr in (11, 21):
            bpy.context.scene.frame_set(fr); mp0[fr] = mesh_rest_coords(rig)
        # (the switch values at frame 21 for the 'set' case: 1.0)
        strip_control_rig(rig)
        R["stripped_summary"] = rig_summary(rig)
        if edit:
            moved, dl = lengthen(rig, "mixamorig:LeftUpLeg", 1.1)
            R["edit"] = {"bone": "mixamorig:LeftUpLeg", "factor": 1.1, "delta_m": round(dl, 4), "moved_children": moved}
            rig.animation_data.action = None; zero_pose(rig)
            R["edit"]["mesh_rest_shift_mm_after_edit_before_rebuild"] = mesh_diff(rest0, mesh_rest_coords(rig))
            rig.animation_data.action = a_keep
        r, ms = make_rig(rig)
        R["make_rig"] = {"result": str(r), "ms_rough": round(ms, 1)}
        R["after_summary"] = rig_summary(rig); R["after_state"] = action_state(rig)
        R["same_object"] = rig.name == "MX RIG BIPED Light"
        geom1 = bone_geometry(rig)
        R["geometry_vs_baseline"] = geom_diff(geom0, geom1)
        if not edit: R["geometry_vs_baseline_deform_only"] = geom_diff(geom0, geom1, only=DEF)
        R["weights_vs_baseline"] = weights_diff(w0, weights_hash(rig))
        # copy saved right after the press (nothing re-assigned): is the action in the file?
        p = WORK + "/rb_probe_copy_%s.blend" % scenario; bpy.ops.wm.save_as_mainfile(filepath=p, copy=True)
        # re-assign the action in the session, compare
        act2 = bpy.data.actions.get(act_name)
        R["action_datablock_still_in_session"] = act2 is not None
        if act2 is not None:
            R["reassigned"] = assign_action(rig, act2)
            R["fcurves_resolve_ok_bad"] = resolves(rig, act2)
            R["switch_values_after_rebuild_before_frame_eval"] = rig_summary(rig)["switch"]
            after = record(rig, DEF)
            R["deform_diff_vs_baseline_after_reassign"] = diff(base, after)
            R["action_state_after_reassign"] = action_state(rig)
            mp1 = {}
            for fr in (11, 21):
                bpy.context.scene.frame_set(fr); mp1[fr] = mesh_rest_coords(rig)
            R["posed_mesh_vs_baseline_mm_frame11_frame21"] = [mesh_diff(mp0[11], mp1[11]), mesh_diff(mp0[21], mp1[21])]
        a_cur = rig.animation_data.action if rig.animation_data else None
        if rig.animation_data: rig.animation_data.action = None
        zero_pose(rig)
        R["mesh_rest_shift_mm_vs_original_rest"] = mesh_diff(rest0, mesh_rest_coords(rig))
        R["deform_rest_shift_mm_vs_original"] = diff(rest_def0, record(rig, DEF, frames=(1,)))
        bpy.ops.wm.open_mainfile(filepath=p); enable_addon(); r2 = get_rig()
        R["after_save_reload_state"] = action_state(r2); R["action_in_file_after_reload"] = act_name in bpy.data.actions
        os.remove(p)
elif scenario.startswith("bake"):
    edit = scenario.endswith("_edit")
    act = make_action(rig, CFG, True, only=0 if scenario.startswith("bakeik") else None)
    base = record(rig, DEF); w0 = weights_hash(rig); R["baseline_summary"] = rig_summary(rig)
    # visual bake onto the deform bones (Blender's nla.bake operator is cancelled in background mode, so the same thing is done by hand:
    # evaluated pose matrix of every deform bone, converted to the bone's local channels, keyed on every frame into a new action)
    activate(rig)
    bpy.ops.object.mode_set(mode='POSE')
    sc = bpy.context.scene; mats = {}
    for fr in range(1, 22):
        sc.frame_set(fr); bpy.context.view_layer.update()
        mats[fr] = {n: rig.convert_space(pose_bone=rig.pose.bones[n], matrix=rig.pose.bones[n].matrix.copy(), from_space='POSE', to_space='LOCAL') for n in DEF}
    old_action = rig.animation_data.action
    rig.animation_data.action = None
    for fr in range(1, 22):
        for n in DEF:
            pb = rig.pose.bones[n]; pb.rotation_mode = 'QUATERNION'
            loc, rot, scl = mats[fr][n].decompose()
            pb.location = loc; pb.rotation_quaternion = rot; pb.scale = scl
            pb.keyframe_insert("location", frame=fr, group=n); pb.keyframe_insert("rotation_quaternion", frame=fr, group=n); pb.keyframe_insert("scale", frame=fr, group=n)
    bpy.ops.object.mode_set(mode='OBJECT')
    R["nla_bake"] = "manual visual bake of %d deform bones, frames 1-21" % len(DEF)
    R["after_bake_state"] = action_state(rig)
    baked = rig.animation_data.action
    R["baked_action"] = baked.name if baked else None
    R["baked_fcurve_bones"] = sorted({fc.data_path.split('"')[1] for fc in _fcurves(baked) if 'pose.bones["' in fc.data_path})[:60] if baked else None
    R["baked_fcurve_count"] = len(_fcurves(baked)) if baked else 0
    # does the baked action alone reproduce the deform pose on the plain skeleton?
    R["baked_action_fcurves"] = len(_fcurves(baked)) if baked else 0
    # strip the control rig, keep the baked action
    strip_control_rig(rig)
    if edit:
        moved, dl = lengthen(rig, "mixamorig:LeftUpLeg", 1.1); R["edit"] = {"bone": "mixamorig:LeftUpLeg", "factor": 1.1, "delta_m": round(dl, 4)}
    rig.animation_data.action = baked if rig.animation_data else None
    plain = record(rig, DEF); R["plain_skeleton_with_baked_action_vs_control_pose"] = diff(base, plain)
    r, ms = make_rig(rig, bake_anim=True)
    R["make_rig_apply_animation"] = {"result": str(r), "ms_rough": round(ms, 1)}
    R["after_summary"] = rig_summary(rig); R["after_state"] = action_state(rig)
    ad = rig.animation_data
    a2 = ad.action if ad else None
    if a2:
        R["new_action_curve_bones"] = sorted({fc.data_path.split('"')[1] for fc in _fcurves(a2) if 'pose.bones["' in fc.data_path})
        R["new_action_switch_curves"] = sorted({fc.data_path for fc in _fcurves(a2) if "ik_fk_switch" in fc.data_path})
        R["fcurves_resolve_ok_bad"] = resolves(rig, a2)
        after = record(rig, DEF)
        R["deform_diff_vs_original_control_pose"] = diff(base, after)
        R["per_frame_worst_bones"] = {fr: sorted(((n, round((Matrix(after[fr][n]).translation - Matrix(base[fr][n]).translation).length*1000, 1)) for n in DEF), key=lambda x: -x[1])[:4] for fr in base}
        R["per_frame_diff"] = {fr: diff({fr: base[fr]}, {fr: after[fr]}) for fr in base}
        if edit:
            # lengthened leg: compare hips and feet positions and the angles of the left upper leg to the original
            R["left_foot_world_frame21_orig_vs_new_mm"] = [round(x*1000,1) for x in (Matrix(after[21]["mixamorig:LeftFoot"]).translation - Matrix(base[21]["mixamorig:LeftFoot"]).translation)]
            R["right_foot_world_frame21_orig_vs_new_mm"] = [round(x*1000,1) for x in (Matrix(after[21]["mixamorig:RightFoot"]).translation - Matrix(base[21]["mixamorig:RightFoot"]).translation)]
            R["hips_frame21_shift_mm"] = [round(x*1000,1) for x in (Matrix(after[21]["mixamorig:Hips"]).translation - Matrix(base[21]["mixamorig:Hips"]).translation)]
    R["weights_vs_baseline"] = weights_diff(w0, weights_hash(rig))
    R["constraints_on_deform_hips"] = [(c.type, c.name, getattr(c, "subtarget", None), c.influence) for c in rig.pose.bones["mixamorig:Hips"].constraints]
    R["non_shape_objects_after"] = sorted(o.name for o in bpy.data.objects if not o.name.startswith("cs_"))
    R["hips_curve_paths"] = sorted({fc.data_path + "[%d]" % fc.array_index for fc in _fcurves(a2) if "mixamorig:Hips" in fc.data_path}) if a2 else None
R["all_constraints"] = sorted("%s:%s:%s" % (pb.name, c.name, c.type) for pb in get_rig().pose.bones for c in pb.constraints) if scenario in ("bakeik_same", "rb_keyed_same") else None
json.dump(R, open(out, "w"), indent=1, default=str)
print("REBUILD PROBE DONE", scenario)
