"""EMP scenario 2: dense baked Rigify rig (Bulletproof result), rotation + location paths, cost, edit accuracy."""
import bpy, sys, os, json, time, traceback, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rt_common import *
import mathutils
res = dict(scenario='emp_s2_dense')
try:
    bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, 'work', 'bulletproof__mixamo_walk__rigify__FK.blend'), load_ui=False)
    import addon_utils, importlib
    addon_utils.enable('bl_ext.user_default.editable_motion_paths', default_set=True, persistent=False)
    api = importlib.import_module('bl_ext.user_default.editable_motion_paths.api')
    ob = bpy.data.objects['TGT_rigify']; sc = bpy.context.scene
    act = ob.animation_data.action
    keyed = sorted({k[0].split('"')[1] for k in fc_dump(act) if k[0].startswith('pose.bones')})
    res['keyed_bones'] = len(keyed); res['keyed_sample'] = keyed[:12]
    f0, f1 = int(act.frame_range[0]), int(act.frame_range[1]); res['frames'] = [f0, f1]
    sc.frame_start, sc.frame_end = f0, f1
    frames = list(range(f0, f1 + 1))
    def tip(f, bone='hand_fk.L'):
        sc.frame_set(f); pb = ob.pose.bones[bone]; return ob.matrix_world @ pb.tail
    def head(f, bone):
        sc.frame_set(f); return ob.matrix_world @ ob.pose.bones[bone].head
    res['controls_sample'] = {k: len(v) if hasattr(v, '__len__') else v for k, v in list(api.controls('TGT_rigify').items())[:5]} if isinstance(api.controls('TGT_rigify'), dict) else str(api.controls('TGT_rigify'))[:300]
    before_fc = fc_dump(act)
    pre_tip = [tip(f) for f in frames]
    pre_def = [head(f, 'DEF-forearm.L') for f in frames]
    # cost model: time for 1,3,6 paths
    t = time.perf_counter(); api.add_paths('TGT_rigify', ['hand_fk.L'], mode='ROTATION'); res['t_add_1_rotation_path_s'] = time.perf_counter() - t
    t = time.perf_counter(); api.add_paths('TGT_rigify', ['foot_fk.L', 'foot_fk.R', 'hand_fk.R', 'torso', 'head'], mode='LOCATION'); res['t_add_5_more_paths_s'] = time.perf_counter() - t
    res['paths'] = [str(k) for k in api.list_paths()] if not isinstance(api.list_paths(), dict) else list(map(str, api.list_paths().keys()))
    res['scenes_during'] = [s.name for s in bpy.data.scenes]
    # edit: rotation path of hand_fk.L at frame 20 : tip moves by +0.10 z
    want = mathutils.Vector(pre_tip[20 - f0]) + mathutils.Vector((0, 0, 0.1))
    t = time.perf_counter(); r = api.move_key('TGT_rigify', 'hand_fk.L', frame=20, target=tuple(want), mode='ROTATION'); res['t_move_key_rot_s'] = time.perf_counter() - t
    post_tip = tip(20)
    res['edit_rot'] = dict(wanted=list(want), got=list(post_tip), error_mm=1000 * (post_tip - want).length,
        tip_delta_other_frames_max_mm=1000 * max((mathutils.Vector(tip(f)) - mathutils.Vector(pre_tip[f - f0])).length for f in (f0, 10, 30, f1)),
        tip_delta_neighbours_mm={f: round(1000 * (mathutils.Vector(tip(f)) - mathutils.Vector(pre_tip[f - f0])).length, 1) for f in (17, 18, 19, 21, 22, 23)},
        forearm_def_delta_f20_mm=1000 * (mathutils.Vector(head(20, 'DEF-forearm.L')) - mathutils.Vector(pre_def[20 - f0])).length,
        fcurve_diff_summary={k: (len(v) if isinstance(v, (list, dict)) else v) for k, v in fc_diff(before_fc, fc_dump(act)).items()},
        changed_curves=sorted(fc_diff(before_fc, fc_dump(act))['key_value_changed'].keys())[:6])
    # location path move on a control keyed with location (torso)
    pre_t = [head(f, 'torso') for f in frames]
    wantT = mathutils.Vector(pre_t[10 - f0]) + mathutils.Vector((0.05, 0, 0))
    res['torso_is_loc_keyed'] = any(k[0] == 'pose.bones["torso"].location' for k in before_fc)
    try:
        api.move_key('TGT_rigify', 'torso', frame=10, target=tuple(wantT), mode='LOCATION')
        got = head(10, 'torso'); res['edit_loc_torso'] = dict(error_mm=1000 * (got - wantT).length)
    except Exception as e: res['edit_loc_torso'] = repr(e)[:300]
    res['scenes_end'] = [s.name for s in bpy.data.scenes]
    # whole pose rig timing with long range
    sc.frame_end = f0 + 249
    t = time.perf_counter(); api.update(); res['t_update_250f_range_s'] = time.perf_counter() - t
    out = os.path.join(ROOT, 'work', 'emp_s2_dense.blend'); bpy.ops.wm.save_as_mainfile(filepath=out); res['saved'] = out
    sc.frame_end = f1
    res['verify_object'] = 'TGT_rigify'
    res['final_def_positions'] = [list(head(f, 'DEF-forearm.L')) for f in frames]
    res['final_tip_positions'] = [list(tip(f)) for f in frames]
except Exception as e:
    res['error'] = repr(e); res['trace'] = traceback.format_exc()
dump(os.path.join(ROOT, 'results', 'emp_s2_dense.json'), res)
print("RESULT emp_s2", res.get('error'))
