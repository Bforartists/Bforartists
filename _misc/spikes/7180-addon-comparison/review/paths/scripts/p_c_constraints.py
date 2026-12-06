"""(c) move_key on a small hand-built rig with typical non-Rigify setups: visible IK chain, single-axis
Copy Location, Limit Location, Child Of to a moving object; rotation edit with a reachable target."""
import bpy, sys, os, time, traceback, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *
from mathutils import Vector, Euler, Quaternion

res = dict(note='units: metres; mm below')
try:
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    sc = bpy.context.scene; sc.frame_start = 1; sc.frame_end = 40
    # moving empty (Child Of / Copy Location target)
    emp = bpy.data.objects.new('Mover', None); sc.collection.objects.link(emp)
    for f, (x, z, r) in {1: (0, 0, 0), 20: (0.5, 0.3, 0.8), 40: (1.0, 0, 1.6)}.items():
        emp.location = (x, 0, z); emp.rotation_euler = (0, 0, r); emp.keyframe_insert('location', frame=f); emp.keyframe_insert('rotation_euler', frame=f)
    ad = bpy.data.armatures.new('A'); ob = bpy.data.objects.new('Rig', ad); sc.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    def eb(n, h, t, par=None, con=False):
        b = ad.edit_bones.new(n); b.head = h; b.tail = t; b.parent = ad.edit_bones[par] if par else None; b.use_connect = con; return b
    eb('root', (0, 0, 0), (0, 0, 0.5))
    eb('upper', (0, 0, 1), (0, 0, 1.6), 'root')
    eb('lower', (0, 0, 1.6), (0, 0.05, 2.2), 'upper', True)
    eb('ik_tgt', (0.4, 0, 1.8), (0.4, 0, 2.0), 'root')
    eb('cl_x', (1, 0, 1), (1, 0, 1.3), 'root')          # Copy Location X only from Mover
    eb('limit', (2, 0, 1), (2, 0, 1.3), 'root')         # Limit Location max z = 1.2 (pose space)
    eb('childof', (3, 0, 1), (3, 0, 1.3))               # Child Of Mover
    eb('fk_a', (4, 0, 1), (4, 0, 1.5), 'root')
    eb('fk_b', (4, 0, 1.5), (4, 0.0, 2.0), 'fk_a', True)
    bpy.ops.object.mode_set(mode='POSE')
    P = ob.pose.bones
    c = P['lower'].constraints.new('IK'); c.target = ob; c.subtarget = 'ik_tgt'; c.chain_count = 2
    c = P['cl_x'].constraints.new('COPY_LOCATION'); c.target = emp; c.use_y = False; c.use_z = False
    c = P['limit'].constraints.new('LIMIT_LOCATION'); c.use_max_y = True; c.max_y = 0.2; c.owner_space = 'LOCAL'
    c = P['childof'].constraints.new('CHILD_OF'); c.target = emp
    for pb in P: pb.rotation_mode = 'XYZ'
    for i, f in enumerate([1, 10, 20, 30, 40]):
        P['ik_tgt'].location = (0.1 * math.sin(i), 0.05 * i, 0.1 * math.cos(i)); P['ik_tgt'].keyframe_insert('location', frame=f)
        for n in ('cl_x', 'limit', 'childof'):
            P[n].location = (0.05 * i, 0.03 * math.sin(i), 0.04 * i); P[n].keyframe_insert('location', frame=f)
        for n in ('upper', 'fk_a', 'fk_b'):
            P[n].rotation_euler = (0.2 * math.sin(i), 0.1 * i, 0.15 * math.cos(i)); P[n].keyframe_insert('rotation_euler', frame=f)
        P['root'].rotation_euler = (0, 0, 0.1 * i); P['root'].keyframe_insert('rotation_euler', frame=f)
    bpy.ops.object.mode_set(mode='OBJECT')
    api, core, state = enable_emp()

    def actual(bn, f, mode):
        sc.frame_set(f); pb = ob.pose.bones[bn]
        return ob.matrix_world @ (pb.head if mode == 'LOCATION' else pb.tail)
    def emp_pt(bn, f, mode):
        p = api.get_path(ob.name, bn, mode=mode)
        return (Vector(p['points'][p['frames'].index(f)]) if f in p['frames'] else None), p['locked']
    def reachable(bn, f, ang=0.35):
        """a rotation target on the bone's sphere: tip turned by ang about world X around the head"""
        sc.frame_set(f); pb = ob.pose.bones[bn]
        h = ob.matrix_world @ pb.head; t = ob.matrix_world @ pb.tail
        return h + Quaternion((1, 0, 0), ang) @ (t - h)
    cases = [
        ('upper', 'ROTATION', 'reach', 'root of a visible 2-bone IK chain (IK on lower)'),
        ('lower', 'ROTATION', 'reach', 'IK owner, visible'),
        ('cl_x', 'LOCATION', (0.2, 0, 0.2), 'Copy Location X only, no offset'),
        ('limit', 'LOCATION', (0, 0, 0.3), 'Limit Location max z'),
        ('childof', 'LOCATION', (0.2, 0.1, 0.2), 'Child Of a moving, turning empty'),
        ('fk_b', 'ROTATION', 'reach', 'plain FK child, reachable target'),
        ('fk_b', 'ROTATION', (0.0, 0.3, 0.3), 'plain FK child, off-sphere target'),
    ]
    out = []
    for f in (20, 25):
        for bn, mode, off, why in cases:
            e = dict(frame=f, bone=bn, mode=mode, what=why)
            try:
                api.remove_paths(); api.add_paths(ob.name, [bn], mode=mode)
                before = actual(bn, f, mode)
                ep, lk = emp_pt(bn, f, mode); e['locked'] = lk
                want = reachable(bn, f) if off == 'reach' else before + Vector(off)
                t = time.perf_counter(); ret = api.move_key(ob.name, bn, frame=f, target=tuple(want), mode=mode); e['move_key_ms'] = 1000 * (time.perf_counter() - t)
                got = actual(bn, f, mode); ep2, _ = emp_pt(bn, f, mode)
                e['requested_mm'] = 1000 * (want - before).length
                e['actual_move_mm'] = 1000 * (got - before).length
                e['actual_vs_target_mm'] = 1000 * (got - want).length
                e['emp_path_vs_actual_mm'] = 1000 * (ep2 - got).length if ep2 is not None else None
                e['returned_vs_actual_mm'] = 1000 * (Vector(ret) - got).length
                api.update(); ep3, _ = emp_pt(bn, f, mode)
                e['after_rebake_emp_path_vs_actual_mm'] = 1000 * (ep3 - actual(bn, f, mode)).length if ep3 is not None else None
            except Exception as ex:
                e['error'] = repr(ex)
            out.append(e)
    res['cases'] = out
except Exception as e:
    res['error'] = repr(e); res['trace'] = traceback.format_exc()
dump('c_constraints.json', res)
print("RESULT", res.get('error'))
