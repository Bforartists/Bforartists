"""(a)+(b) on a generated Rigify rig with a skinned ~100k-vertex tube (optional subdivision):
handlers fired by EMP's add_paths / update, the user's scene update afterwards, self-trigger hooks,
costs vs native paths_calculate. args: <tag> <subdiv_levels> <n_frames>"""
import bpy, sys, os, time, traceback, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *

argv = sys.argv[sys.argv.index('--') + 1:]
tag = argv[0] if argv else 'rigify'
subdiv = int(argv[1]) if len(argv) > 1 else 0
NF = int(argv[2]) if len(argv) > 2 else 100
res = dict(tag=tag, subdiv=subdiv, frames=NF, note='machine busy with C++ builds: timings noisy')
try:
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    rig = make_rigify()
    body = tube_mesh(rig)
    if subdiv:
        m = body.modifiers.new('Subdiv', 'SUBSURF'); m.levels = subdiv; m.render_levels = subdiv
    sc = bpy.context.scene; sc.frame_start = 1; sc.frame_end = NF
    bones = ['hand_ik.L', 'foot_ik.L', 'torso', 'hand_fk.R', 'forearm_fk.R', 'upper_arm_fk.R']
    key_motion(rig, bones, frames=[1 + round(i * (NF - 1) / 4) for i in range(5)])
    sc.frame_set(10)
    dg = bpy.context.evaluated_depsgraph_get()
    res['mesh_verts_evaluated'] = len(body.evaluated_get(dg).data.vertices)
    res['rig_bones'] = len(rig.data.bones)
    # unkeyed pose edit that must survive
    rig.pose.bones['chest'].rotation_euler = (0.2, 0, 0) if rig.pose.bones['chest'].rotation_mode != 'QUATERNION' else (0, 0, 0)
    if rig.pose.bones['chest'].rotation_mode == 'QUATERNION':
        rig.pose.bones['chest'].rotation_quaternion = (0.98, 0.2, 0, 0)
    bpy.context.view_layer.update()
    unkeyed = tuple(rig.pose.bones['chest'].rotation_quaternion)

    api, core, state = enable_emp()
    hc = HandlerCounter()
    # counters on EMP internals
    calls = dict(schedule_rebake=0, core_bake=0, step_aux=0, step_scene=0, aux_objs=None, dg_objs=None)
    o_sr, o_bake, o_sa, o_ss = state.schedule_rebake, core.bake, core.BakeJob._step_aux, core.BakeJob._step_scene
    def sr(*a, **k): calls['schedule_rebake'] += 1; return o_sr(*a, **k)
    def bk(*a, **k): calls['core_bake'] += 1; return o_bake(*a, **k)
    def sa(self, scene, aux, live, budget, t0):
        calls['step_aux'] += 1
        calls['aux_objs'] = [o.name for o in aux.collection.all_objects]
        r = o_sa(self, scene, aux, live, budget, t0)
        dgx = aux.view_layers[0].depsgraph
        calls['dg_objs'] = sorted({i.object.original.name for i in dgx.object_instances}) if dgx else None
        calls['dg_ids_count'] = len(dgx.ids) if dgx else None
        return r
    def ss(*a, **k): calls['step_scene'] += 1; return o_ss(*a, **k)
    state.schedule_rebake = sr; core.bake = bk; core.BakeJob._step_aux = sa; core.BakeJob._step_scene = ss

    # baseline update costs
    def t_update():
        t = time.perf_counter(); bpy.context.view_layer.update(); return 1000 * (time.perf_counter() - t)
    res['baseline_noop_update_ms'] = [t_update() for _ in range(3)]
    def relink_cost():
        e = bpy.data.objects.new('tmp_empty', None); sc.collection.objects.link(e); bpy.context.view_layer.update()
        bpy.data.objects.remove(e)
        return t_update()
    res['update_after_forced_relations_rebuild_ms'] = [relink_cost() for _ in range(3)]
    # pose edit cost (tag one bone)
    def pose_edit_cost():
        pb = rig.pose.bones['hand_fk.R']; pb.location.x += 1e-4; return t_update()
    res['update_after_pose_edit_ms'] = [pose_edit_cost() for _ in range(3)]

    m = hc.mark(); f0 = sc.frame_current
    t = time.perf_counter(); keys = api.add_paths(rig.name, ['hand_ik.L', 'foot_ik.L'], mode='LOCATION'); res['add_paths_2bones_ms'] = 1000 * (time.perf_counter() - t)
    res['add_paths_handlers'] = hc.since(m)
    res['playhead_before_after'] = [f0, sc.frame_current]
    res['unkeyed_chest_kept'] = all(abs(a - b) < 1e-6 for a, b in zip(unkeyed, rig.pose.bones['chest'].rotation_quaternion))
    res['scenes_after'] = [s.name for s in bpy.data.scenes]
    res['emp_calls_after_add'] = dict(calls)
    m = hc.mark(); res['next_update_after_add_ms'] = t_update(); res['next_update_handlers'] = hc.since(m)
    res['second_update_ms'] = t_update()
    # rebakes (api.update) x3
    rb = []
    for _ in range(3):
        m = hc.mark(); c0 = dict(calls)
        t = time.perf_counter(); api.update(); dt = 1000 * (time.perf_counter() - t)
        t2 = t_update()
        rb.append(dict(update_ms=dt, next_user_update_ms=t2, handlers=hc.since(m)))
    res['api_update_x3'] = rb
    # self trigger: frame change and pose edit with paths present
    c0 = calls['schedule_rebake']; m = hc.mark()
    sc.frame_set(20); res['after_frame_set'] = dict(schedule_rebake=calls['schedule_rebake'] - c0, handlers=hc.since(m))
    c0 = calls['schedule_rebake']; m = hc.mark()
    rig.pose.bones['hand_ik.L'].location.x += 0.01; bpy.context.view_layer.update()
    res['after_pose_edit'] = dict(schedule_rebake=calls['schedule_rebake'] - c0, handlers=hc.since(m), due=getattr(state, '_bake_due', None))
    c0 = calls['schedule_rebake']; m = hc.mark()
    rig.pose.bones['hand_ik.L'].keyframe_insert('location', frame=20); bpy.context.view_layer.update()
    res['after_key_insert'] = dict(schedule_rebake=calls['schedule_rebake'] - c0, handlers=hc.since(m), due=getattr(state, '_bake_due', None))
    res['emp_calls_end'] = dict(calls)
    res['timers_note'] = 'bpy.app.timers do not run in -b script mode: a scheduled rebake is counted, not executed'

    # native motion paths, same bones and range
    api.remove_paths()
    bpy.context.view_layer.objects.active = rig; rig.select_set(True)
    bpy.ops.object.mode_set(mode='POSE')
    for b in rig.pose.bones: b.select = b.name in ('hand_ik.L', 'foot_ik.L')
    nat = []
    for _ in range(3):
        m = hc.mark(); t = time.perf_counter()
        r = bpy.ops.pose.paths_calculate(display_type='RANGE', range='SCENE', bake_location='HEADS')
        dt = 1000 * (time.perf_counter() - t)
        nat.append(dict(ms=dt, ret=list(r), handlers=hc.since(m), next_user_update_ms=t_update()))
        bpy.ops.pose.paths_clear(only_selected=False)
    res['native_paths_calculate_x3'] = nat
    bpy.ops.object.mode_set(mode='OBJECT')
    # EMP add_paths again cold x2 for timing
    rep = []
    for _ in range(2):
        api.remove_paths(); t = time.perf_counter(); api.add_paths(rig.name, ['hand_ik.L', 'foot_ik.L'], mode='LOCATION'); rep.append(1000 * (time.perf_counter() - t))
    res['add_paths_repeat_ms'] = rep
    hc.remove()
except Exception as e:
    res['error'] = repr(e); res['trace'] = traceback.format_exc()
dump('a_handlers_%s_sub%d.json' % (tag, subdiv), res)
print("RESULT", res.get('error'))
