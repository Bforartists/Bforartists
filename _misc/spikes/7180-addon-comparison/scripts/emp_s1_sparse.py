"""EMP scenario 1: sparse bezier keys on a simple armature; edit through the add-on's scripting API (headless). Records numbers."""
import bpy, sys, os, json, time, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rt_common import *
res = dict(scenario='emp_s1_sparse')
try:
    import addon_utils
    addon_utils.enable('bl_ext.user_default.editable_motion_paths', default_set=True, persistent=False)
    import importlib
    emp_api = importlib.import_module('bl_ext.user_default.editable_motion_paths.api')
    reset()
    # build: root (rotated over time) -> arm bone b (location keys)
    arm = bpy.data.armatures.new('A'); ob = bpy.data.objects.new('RigS1', arm); bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    r = arm.edit_bones.new('root'); r.head = (0, 0, 0); r.tail = (0, 0, 1)
    b = arm.edit_bones.new('b'); b.head = (0, 0, 1); b.tail = (0, 0, 2); b.parent = r
    bpy.ops.object.mode_set(mode='POSE')
    pr, pb = ob.pose.bones['root'], ob.pose.bones['b']
    pr.rotation_mode = 'XYZ'; pb.rotation_mode = 'XYZ'
    sc = bpy.context.scene; sc.frame_start = 1; sc.frame_end = 40
    import math
    for f, (x, z, rz) in {1: (0, 0, 0), 10: (1, .5, .3), 20: (2, 1.5, .6), 30: (1, 1.0, .3), 40: (0, 0, 0)}.items():
        pb.location = (x, 0, z); pb.keyframe_insert('location', frame=f)
        pr.rotation_euler = (0, 0, rz); pr.keyframe_insert('rotation_euler', frame=f)
    bpy.ops.object.mode_set(mode='OBJECT')
    act = ob.animation_data.action
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, 'work', 'emp_s1_sparse_orig.blend'))
    def head_at(f):
        sc.frame_set(f); return list(ob.matrix_world @ ob.pose.bones['b'].head)
    frames = list(range(1, 41))
    before_pos = [head_at(f) for f in frames]
    before_fc = fc_dump(act)
    before_data = snapshot_data()
    scenes_before = [s.name for s in bpy.data.scenes]
    t = time.perf_counter(); keys = emp_api.add_paths('RigS1', ['b']); res['add_paths_s'] = time.perf_counter() - t
    res['path_keys'] = [str(k) for k in keys]
    p = emp_api.get_path('RigS1', 'b'); res['get_path_type'] = type(p).__name__
    try: res['get_path_summary'] = {k: (v if not isinstance(v, (list, tuple)) else ('list', len(v))) for k, v in p.items()}
    except Exception as e: res['get_path_summary'] = repr(p)[:400]
    res['scenes_after_add_paths'] = [s.name for s in bpy.data.scenes]
    # edit 1: move the key at frame 20 by +0.3 up (world z)
    t = time.perf_counter(); newpos = emp_api.move_key('RigS1', 'b', frame=20, offset=(0, 0, 0.3)); res['move_key_s'] = time.perf_counter() - t
    after_pos = [head_at(f) for f in frames]
    after_fc = fc_dump(act)
    import mathutils
    d20 = (mathutils.Vector(after_pos[19]) - mathutils.Vector(before_pos[19]))
    res['edit1'] = dict(requested_offset=[0, 0, .3], returned=list(newpos), actual_delta_at_f20=list(d20),
        error_mm=1000 * (d20 - mathutils.Vector((0, 0, .3))).length,
        max_delta_other_keyed_frames_mm=1000 * max((mathutils.Vector(after_pos[f - 1]) - mathutils.Vector(before_pos[f - 1])).length for f in (1, 10, 30, 40)),
        delta_by_frame_mm={f: round(1000 * (mathutils.Vector(after_pos[f - 1]) - mathutils.Vector(before_pos[f - 1])).length, 1) for f in (5, 10, 15, 19, 20, 21, 25, 30, 35)},
        fcurve_diff=fc_diff(before_fc, after_fc))
    # edit 2: move_key at a frame with no key (25) -> what happens
    before2 = fc_dump(act); pos_before2 = [head_at(f) for f in frames]
    newpos2 = emp_api.move_key('RigS1', 'b', frame=25, target=(1.7, 0.2, 1.6))
    pos_after2 = [head_at(f) for f in frames]
    res['edit2_nokey_frame25'] = dict(target=[1.7, .2, 1.6], got_head_f25=pos_after2[24], error_mm=1000 * (mathutils.Vector(pos_after2[24]) - mathutils.Vector((1.7, .2, 1.6))).length, fcurve_diff=fc_diff(before2, fc_dump(act)))
    # edit 3: rotation of parent still carried: moving child key at frame 10 where root rotates
    before3 = fc_dump(act)
    n3 = emp_api.move_key('RigS1', 'b', frame=10, target=(1.0, 0.5, 1.5))
    sc.frame_set(10)
    got = ob.matrix_world @ ob.pose.bones['b'].head
    res['edit3_parent_rotating_f10'] = dict(target=[1, .5, 1.5], got=list(got), error_mm=1000 * (got - mathutils.Vector((1, .5, 1.5))).length,
          local_location_keys_changed=fc_diff(before3, fc_dump(act)))
    # leftovers
    res['scenes_end'] = [s.name for s in bpy.data.scenes]
    res['leftovers'] = leftovers(ob, before_data)
    res['scene_custom_props'] = {k: str(v)[:80] for k, v in bpy.context.scene.items() if not k.startswith('_')}
    res['object_custom_props'] = {k: str(v)[:80] for k, v in ob.items() if not k.startswith('_')}
    res['scene_has_emp_settings'] = [a for a in dir(bpy.context.scene) if 'emp' in a.lower() or 'motion_path' in a.lower()][:10]
    out = os.path.join(ROOT, 'work', 'emp_s1_sparse.blend')
    bpy.ops.wm.save_as_mainfile(filepath=out)
    res['saved'] = out
    res['final_positions'] = [head_at(f) for f in frames]
    res['handlers'] = {n: len(getattr(bpy.app.handlers, n)) for n in dir(bpy.app.handlers) if not n.startswith('_') and isinstance(getattr(bpy.app.handlers, n), list) and len(getattr(bpy.app.handlers, n))}
except Exception as e:
    res['error'] = repr(e); res['trace'] = traceback.format_exc()
dump(os.path.join(ROOT, 'results', 'emp_s1_sparse.json'), res)
print("RESULT emp_s1", res.get('error'))
