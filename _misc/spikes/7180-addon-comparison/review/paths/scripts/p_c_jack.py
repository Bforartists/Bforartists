"""(b)+(c) on Body Mechanics Jack (Rigify 2.81). File opened read-only, never saved.
args: <subdiv levels added to the Jack mesh>"""
import bpy, sys, os, time, traceback, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:]
SUB = int(argv[0]) if argv else 0
res = dict(subdiv=SUB, note='busy machine (C++ builds): timings noisy; file units (Jack ~19 units tall)')
try:
    bpy.ops.wm.open_mainfile(filepath=BODYMECH, load_ui=False)
    sc = bpy.context.scene; sc.frame_start = 1; sc.frame_end = 100
    rig = bpy.data.objects['Jack Controls']; body = bpy.data.objects['Jack']
    if SUB:
        m = body.modifiers.new('Subdiv', 'SUBSURF'); m.levels = SUB
    dg = bpy.context.evaluated_depsgraph_get()
    res['jack_mesh_verts_eval'] = len(body.evaluated_get(dg).data.vertices)
    zs = [(rig.matrix_world @ b.head_local).z for b in rig.data.bones] + [(rig.matrix_world @ b.tail_local).z for b in rig.data.bones]
    H = max(zs) - min(zs); res['rig_height_units'] = H
    arm_switch = rig.pose.bones['upper_arm_parent.L']
    res['IK_FK_initial'] = arm_switch['IK_FK']
    # find which IK_FK value means FK: ORG-forearm follows forearm_fk
    def org_follows_fk():
        rig.pose.bones['forearm_fk.L'].rotation_quaternion = Euler((0.6, 0, 0)).to_quaternion() if False else rig.pose.bones['forearm_fk.L'].rotation_quaternion
        bpy.context.view_layer.update()
        a = rig.matrix_world @ rig.pose.bones['ORG-forearm.L'].tail; b = rig.matrix_world @ rig.pose.bones['forearm_fk.L'].tail
        return (a - b).length
    from mathutils import Euler
    rig.pose.bones['forearm_fk.L'].rotation_quaternion = Euler((0.0, 0, 0.7)).to_quaternion()
    probe = {}
    for v in (0.0, 1.0):
        arm_switch['IK_FK'] = v; rig.update_tag(); bpy.context.view_layer.update(); probe[v] = org_follows_fk()
    res['org_forearm_tail_vs_fk_tail_by_IK_FK'] = probe
    FKV = min(probe, key=probe.get); IKV = 1.0 - FKV
    res['FK_value'] = FKV
    rig.pose.bones['forearm_fk.L'].rotation_quaternion = (1, 0, 0, 0)
    arm_switch['IK_FK'] = IKV
    frames = [1, 25, 50, 75, 100]
    key_motion(rig, ['hand_ik.L', 'foot_ik.L', 'torso'], frames=frames, amp=0.04 * H)
    key_motion(rig, ['upper_arm_fk.L', 'forearm_fk.L', 'DEF-forearm.L', 'MCH-forearm_ik.L'], frames=frames, amp=0.0)
    # keyframe the switch so it is animated? keep static, set per test
    api, core, state = enable_emp()

    # ---- (b) cost: add_paths on two IK controls, 100 frames, vs native
    hc = HandlerCounter()
    tl = []
    for _ in range(3):
        api.remove_paths(); m = hc.mark(); t = time.perf_counter()
        api.add_paths(rig.name, ['hand_ik.L', 'foot_ik.L'], mode='LOCATION'); tl.append(1000 * (time.perf_counter() - t))
    res['emp_add_paths_2_ms_x3'] = tl
    res['emp_add_paths_handlers_last'] = hc.since(m)
    t = time.perf_counter(); bpy.context.view_layer.update(); res['user_update_after_bake_ms'] = 1000 * (time.perf_counter() - t)
    calls = {}
    o_sa = core.BakeJob._step_aux
    def sa(self, scene, aux, live, budget, t0):
        r = o_sa(self, scene, aux, live, budget, t0)
        dgx = aux.view_layers[0].depsgraph
        calls['aux_linked'] = [o.name for o in aux.collection.all_objects]
        calls['aux_dg_objects'] = sorted({i.object.original.name for i in dgx.object_instances})
        calls['aux_dg_ids'] = len(dgx.ids)
        return r
    core.BakeJob._step_aux = sa
    api.update(); res['aux_contents'] = calls
    # native
    bpy.context.view_layer.objects.active = rig; rig.select_set(True)
    bpy.ops.object.mode_set(mode='POSE')
    for b in rig.pose.bones: b.select = b.name in ('hand_ik.L', 'foot_ik.L')
    nat = []
    for _ in range(3):
        m = hc.mark(); t = time.perf_counter()
        bpy.ops.pose.paths_calculate(display_type='RANGE', range='SCENE', bake_location='HEADS')
        nat.append(dict(ms=1000 * (time.perf_counter() - t), handlers=hc.since(m)))
        bpy.ops.pose.paths_clear(only_selected=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    res['native_paths_calculate_x3'] = nat

    # ---- (c) exactness cases
    def actual(bn, f, mode):
        sc.frame_set(f); pb = rig.pose.bones[bn]
        return rig.matrix_world @ (pb.head if mode == 'LOCATION' else pb.tail)
    def emp_point(bn, f, mode):
        p = api.get_path(rig.name, bn, mode=mode)
        if f in p['frames']:
            return Vector(p['points'][p['frames'].index(f)]), p['locked']
        return None, p['locked']
    cases = [
        ('hand_ik.L', 'LOCATION', IKV, 'IK control itself (arm in IK)'),
        ('foot_ik.L', 'LOCATION', IKV, 'IK foot control (leg in IK by file default)'),
        ('forearm_fk.L', 'ROTATION', FKV, 'FK forearm, arm in FK'),
        ('forearm_fk.L', 'ROTATION', IKV, 'FK forearm, arm in IK (FK control is not what the mesh follows)'),
        ('DEF-forearm.L', 'ROTATION', IKV, 'deform bone driven by Copy Transforms + Stretch To'),
        ('MCH-forearm_ik.L', 'ROTATION', IKV, 'IK-chain bone (IK constraint owner)'),
        ('ORG-hand.L', 'LOCATION', IKV, 'ORG hand, Copy Transforms (2x) - should be locked'),
    ]
    out = []
    f = 50
    for bn, mode, sw, why in cases:
        e = dict(bone=bn, mode=mode, IK_FK=sw, what=why)
        try:
            arm_switch['IK_FK'] = sw; rig.update_tag(); bpy.context.view_layer.update()
            api.remove_paths()
            api.add_paths(rig.name, [bn], mode=mode)
            before = actual(bn, f, mode)
            org_before = rig.matrix_world @ rig.pose.bones['ORG-hand.L'].head
            def_before = rig.matrix_world @ rig.pose.bones['DEF-forearm.L'].tail
            ep, locked = emp_point(bn, f, mode)
            e['locked'] = locked
            e['emp_point_vs_actual_before'] = (ep - before).length / H * 100 if ep is not None else None
            off = Vector((0.03 * H, 0.0, 0.03 * H))
            want = before + off
            ad = rig.animation_data.action
            from pcommon import OUT
            t = time.perf_counter()
            ret = api.move_key(rig.name, bn, frame=f, target=tuple(want), mode=mode)
            e['move_key_ms'] = 1000 * (time.perf_counter() - t)
            got = actual(bn, f, mode)
            ep2, _ = emp_point(bn, f, mode)
            e['returned_vs_actual_pct_H'] = (Vector(ret) - got).length / H * 100
            e['actual_vs_target_pct_H'] = (got - want).length / H * 100
            e['emp_path_vs_actual_after_pct_H'] = (ep2 - got).length / H * 100 if ep2 is not None else None
            e['requested_move_pct_H'] = off.length / H * 100
            e['actual_move_pct_H'] = (got - before).length / H * 100
            # what the visible arm did: ORG-hand head / DEF-forearm tail
            sc.frame_set(f)
            e['visible_hand_moved_pct_H'] = ((rig.matrix_world @ rig.pose.bones['ORG-hand.L'].head) - org_before).length / H * 100
            e['visible_forearm_tip_moved_pct_H'] = ((rig.matrix_world @ rig.pose.bones['DEF-forearm.L'].tail) - def_before).length / H * 100
        except Exception as ex:
            e['error'] = repr(ex)
        out.append(e)
    res['cases'] = out
    hc.remove()
except Exception as e:
    res['error'] = repr(e); res['trace'] = traceback.format_exc()
dump('c_jack_sub%d.json' % SUB, res)
print("RESULT", res.get('error'))
