import bpy, sys, os, json, time, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rt_common import *
import mathutils
res = dict(scenario='ghost_s1_sparse')
sys.path.insert(0, ROOT + "/addons/pr7087_parent")
try:
    bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, 'work', 'emp_s1_sparse_orig.blend'), load_ui=False)
    ob = bpy.data.objects['RigS1']; sc = bpy.context.scene
    import ghost_tool
    t = time.perf_counter(); ghost_tool.register(); res['register_s'] = time.perf_counter() - t
    from ghost_tool import api, ghost_data
    st = sc.ghost_tool
    res['ghost_mode_default'] = st.ghost_mode
    res['mode_items'] = [i.identifier for i in st.bl_rna.properties['ghost_mode'].enum_items]
    def head_at(f):
        sc.frame_set(f); return list(ob.matrix_world @ ob.pose.bones['b'].head)
    frames = list(range(1, 41))
    before_pos = [head_at(f) for f in frames]; before_fc = fc_dump(ob.animation_data.action)
    before_data = snapshot_data(); scenes_before = [s.name for s in bpy.data.scenes]
    bpy.context.view_layer.objects.active = ob
    t = time.perf_counter()
    n = ghost_data.generate_and_store_ghosts(bpy.context, ob, ob, ['b'], ['location.x', 'location.y', 'location.z'], 1)
    res['generate_s'] = time.perf_counter() - t; res['n_ghosts'] = n
    g = api.get_ghost_positions('RigS1', 'b')
    res['ghost_sample'] = g[:6]; res['frames_with_ghosts'] = sorted({x['frame'] for x in g})[:20]
    res['current_frame_after_generate'] = sc.frame_current
    # move the ghost on location.z at the keyed frame 20 (if present) else nearest
    cand = [x for x in g if x['channel'].endswith('z') or x['channel'] == 'location.z']
    res['channels'] = sorted({x['channel'] for x in g})
    tgt = min(cand, key=lambda x: abs(x['frame'] - 20)) if cand else None
    res['attempts'] = []
    if tgt:
        for mode in ('FREE', 'LOCKED', 'SMOOTH'):
            for dv in (0.3, 0.1, -0.1):
                bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, 'work', 'emp_s1_sparse_orig.blend'), load_ui=False)
                ob = bpy.data.objects['RigS1']; sc = bpy.context.scene
                sc.ghost_tool.curve_mode = mode
                bpy.context.view_layer.objects.active = ob
                before_fc = fc_dump(ob.animation_data.action)
                ghost_data.generate_and_store_ghosts(bpy.context, ob, ob, ['b'], ['location.z'], 1)
                gg = [x for x in api.get_ghost_positions('RigS1', 'b', 'location.z')]
                if not gg: res['attempts'].append(dict(mode=mode, dv=dv, note='no ghosts after reopen')); continue
                tg = min(gg, key=lambda x: abs(x['frame'] - 24))
                ok = api.set_ghost_position(tg['uid'], tg['value'] + dv)
                after = fc_dump(ob.animation_data.action)
                fcm = ob.animation_data.action
                # value of curve at ghost frame
                sc.frame_set(int(tg['frame']))
                cur = ob.pose.bones['b'].location.z
                res['attempts'].append(dict(mode=mode, dv=dv, ghost_frame=tg['frame'], ghost_value=tg['value'], ok=ok, curve_value_after=cur, wanted=tg['value'] + dv, diff=fc_diff(before_fc, after)))
        # final: reopen and keep the last successful state
    ok_any = [a for a in res['attempts'] if a.get('ok')]
    res['n_success'] = len(ok_any)
    bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, 'work', 'emp_s1_sparse_orig.blend'), load_ui=False)
    ob = bpy.data.objects['RigS1']; sc = bpy.context.scene
    def head_at(f):
        sc.frame_set(f); return list(ob.matrix_world @ ob.pose.bones['b'].head)
    before_data = snapshot_data()
    res['leftovers'] = leftovers(ob, before_data)
    res['scenes_end'] = [s.name for s in bpy.data.scenes]
    res['scene_custom_props'] = {k: str(v)[:100] for k, v in sc.items() if not k.startswith('_')}
    res['texts'] = [t.name for t in bpy.data.texts]
    res['final_positions'] = [head_at(f) for f in frames]
    out = os.path.join(ROOT, 'work', 'ghost_s1_sparse.blend'); bpy.ops.wm.save_as_mainfile(filepath=out); res['saved'] = out
except Exception as e:
    res['error'] = repr(e); res['trace'] = traceback.format_exc()
dump(os.path.join(ROOT, 'results', 'ghost_s1_sparse.json'), res)
print("RESULT ghost_s1", res.get('error'))
