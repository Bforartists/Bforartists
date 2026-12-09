"""Retarget (KBS-DEV) scenario. args: src_key tgt_key src_preset trg_preset [label]"""
import bpy, sys, time, os, json, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rt_common import *
a = sys.argv[sys.argv.index('--') + 1:]
src_key, tgt_key, sp, tp = a[:4]
variant = a[4] if len(a) > 4 else ""
tag = f"retarget__{src_key}__{tgt_key}" + (("__" + variant) if variant else "")
EXTRA = dict(align_rest_pose=True, match_transform="World", math_look_at=True) if variant == "tuned" else {}
res = dict(tool='retarget', src=src_key, tgt=tgt_key, src_preset=sp, trg_preset=tp, variant=variant, extra_options=None)
try:
    open_target_file(tgt_key)
    tgt, tfam = load_target(tgt_key)
    src, sfam = load_source(src_key)
    import addon_utils
    ok = addon_utils.enable('bl_ext.user_default.retarget', default_set=True, persistent=False)
    res['addon_enabled'] = bool(ok)
    act = action_of(src)
    f0, f1 = frame_range_of(act)
    res['frames'] = [f0, f1]
    ssz = rest_size(src, sfam); tsz = rest_size(tgt, tfam)
    sb = heading_basis(src, sfam); tb = heading_basis(tgt, tfam)
    spos = sample(src, sfam, f0, f1); srest = rest_pos(src, sfam); trest = rest_pos(tgt, tfam)
    before = snapshot_data()
    bpy.context.scene.frame_set(f0)
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = f0, f1
    # select both, pose mode
    for o in bpy.data.objects: o.select_set(False)
    # NOTE: in this add-on the ACTIVE armature is the animation donor, the other selected one receives ("Bind to Active")
    src.select_set(True); tgt.select_set(True)
    bpy.context.view_layer.objects.active = src
    bpy.ops.object.mode_set(mode='POSE')
    from bl_ext.user_default.retarget import operators as RO
    # operators store state in invoke(); with exec-only headless calls it is None -> set class attrs ourselves
    from bl_ext.user_default.retarget import preset_handler as PH
    res['autodetect_presets'] = dict(source=PH.findPreset(src), target=PH.findPreset(tgt))
    t = time.perf_counter()
    RO.ConstrainToArmature.current_m = 'POSE'   # invoke() is not reached headless; see FIRST_REPORT
    r = bpy.ops.armature.retarget_constrain_to_armature(src_preset=res['autodetect_presets']['target'], trg_preset=res['autodetect_presets']['source'], **EXTRA)
    res['extra_options'] = EXTRA
    res['bind_seconds'] = time.perf_counter() - t
    res['bind_result'] = list(r)
    res['constraints_after_bind'] = sum(len(pb.constraints) for pb in tgt.pose.bones)
    res['bound_bones'] = sum(1 for pb in tgt.pose.bones if any(getattr(c, 'target', None) is not None for c in pb.constraints)) - 0
    res['receiver_constraints_pointing_to_active'] = sum(1 for pb in tgt.pose.bones for c in pb.constraints if getattr(c, 'target', None) == src)
    # bake: operate on the receiver only
    for o in bpy.data.objects: o.select_set(False)
    tgt.select_set(True); bpy.context.view_layer.objects.active = tgt
    t = time.perf_counter()
    r = bpy.ops.armature.retarget_bake_constrained_actions(do_bake=True)
    res['bake_seconds'] = time.perf_counter() - t
    res['bake_result'] = list(r)
    bpy.ops.object.mode_set(mode='OBJECT')
    tact = action_of(tgt)
    res['result_action_range'] = list(tact.frame_range) if tact else None
    res['scene_fps'] = bpy.context.scene.render.fps
    res['result_action'] = tact.name if tact else None
    res['constraints_after_bake'] = sum(len(pb.constraints) for pb in tgt.pose.bones)
    res['constraints_pointing_to_source'] = sum(1 for pb in tgt.pose.bones for c in pb.constraints if getattr(c, 'target', None) == src)
    # kill source so what we measure is the baked data only
    srcname = src.name
    tpos_live = None
    for o in list(bpy.data.objects):
        if o != tgt and o.type != 'MESH': bpy.data.objects.remove(o, do_unlink=True)
    f1e = int(min(f1, round(tact.frame_range[1]))) if tact else f1
    res['frames_compared'] = [f0, f1e]
    spos = {k: v[:f1e - f0 + 1] for k, v in spos.items()}
    tpos = sample(tgt, tfam, f0, f1e)
    res['metrics'] = metrics(spos, ssz, sb, tpos, tsz, tb, srest, trest)
    res['tracks'] = dict(src=spos, tgt=tpos)
    res['leftovers'] = leftovers(tgt, before)
    out = os.path.join(ROOT, 'work', tag + '.blend')
    bpy.ops.wm.save_as_mainfile(filepath=out)
    res['tracks_saved_session'] = tpos
    res['saved'] = out; res['tgt_fam'] = tfam
except Exception as e:
    res['error'] = repr(e); res['trace'] = traceback.format_exc()
dump(os.path.join(ROOT, 'results', tag + '.json'), res)
print("RESULT", tag, res.get('error'), json.dumps(res.get('metrics', {}).get('limb_direction_error', {}))[:300])
