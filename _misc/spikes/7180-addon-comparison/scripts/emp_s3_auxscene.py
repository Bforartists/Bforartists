"""Does Editable Motion Paths use its hidden bake scene in this headless run? Wrap core.aux_scene / drop_aux / Scene.frame_set counters."""
import bpy, sys, os, json, time, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rt_common import *
res = dict(scenario='emp_s3_auxscene')
try:
    bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, 'work', 'bulletproof__mixamo_walk__rigify__FK.blend'), load_ui=False)
    import addon_utils, importlib
    addon_utils.enable('bl_ext.user_default.editable_motion_paths', default_set=True, persistent=False)
    core = importlib.import_module('bl_ext.user_default.editable_motion_paths.core')
    api = importlib.import_module('bl_ext.user_default.editable_motion_paths.api')
    calls = dict(aux_scene=0, drop_aux=0, aux_names=[], scenes_seen=set())
    o_aux, o_drop = core.aux_scene, core.drop_aux
    def aux(*a, **k):
        r = o_aux(*a, **k); calls['aux_scene'] += 1; calls['aux_names'].append(r.name if r else None)
        calls['scenes_seen'] |= {s.name for s in bpy.data.scenes}; return r
    def drop(*a, **k):
        calls['scenes_seen'] |= {s.name for s in bpy.data.scenes}; calls['drop_aux'] += 1; return o_drop(*a, **k)
    core.aux_scene = aux; core.drop_aux = drop
    sc = bpy.context.scene
    f_before = sc.frame_current
    ob = bpy.data.objects['TGT_rigify']
    api.add_paths('TGT_rigify', ['hand_fk.L', 'foot_fk.L'], mode='LOCATION')
    res['calls'] = dict(aux_scene=calls['aux_scene'], drop_aux=calls['drop_aux'], aux_names=calls['aux_names'][:3], scenes_seen=sorted(calls['scenes_seen']))
    res['playhead_before_after'] = [f_before, sc.frame_current]
    res['scenes_after'] = [s.name for s in bpy.data.scenes]
    # which path stepped? check a unkeyed pose survives: set an unkeyed value, add path, see if value kept
    pb = ob.pose.bones['hand_fk.L']; sc.frame_set(10)
    pb.location = (0.0, 0.0, 0.123)
    api.update()
    res['unkeyed_value_kept_after_update'] = abs(pb.location.z - 0.123) < 1e-6
    res['playhead_after_update'] = sc.frame_current
except Exception as e:
    res['error'] = repr(e); res['trace'] = traceback.format_exc()
dump(os.path.join(ROOT, 'results', 'emp_s3_auxscene.json'), res)
print("RESULT emp_s3", res.get('error'), res.get('calls'), res.get('unkeyed_value_kept_after_update'))
