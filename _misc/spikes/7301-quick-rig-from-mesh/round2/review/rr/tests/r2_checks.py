"""r2_checks.py - R4 of round 2 (derived from t4_checks.py, round 1) plus the data-recognition checks: undo, remove, second run, register/unregister, save for plain Blender. Args: --names a,b [--weights SMOOTH|AUTO|RIGID]
Uses the operators the way the interface does (undo pushed: bpy.ops...('EXEC_DEFAULT', True)).
State hash: objects (name, type, world matrix, parent, modifiers, vertex group names, vertex positions rounded to 1e-6), armature bone names and positions."""
import sys, os, json, time, hashlib
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
import numpy as np
import bpy

a = rv.args()
rv.use_code(a.get('code', 'r2'))
names = a['names'].split(',')
wmode = a.get('weights', 'AUTO')
out = os.path.join(rv.REV, 'results', 'r4_' + a.get('code', 'r2'))
os.makedirs(out, exist_ok=True)


def state():
    items = []
    for ob in sorted(bpy.data.objects, key=lambda o: o.name):
        d = {'n': ob.name, 't': ob.type, 'mw': [round(x, 6) for row in ob.matrix_world for x in row],
             'parent': ob.parent.name if ob.parent else None, 'mods': [(m.type, m.name, getattr(m, 'object', None) and m.object.name) for m in ob.modifiers],
             'vg': [g.name for g in ob.vertex_groups], 'col': [c.name for c in ob.users_collection]}
        if ob.type == 'MESH':
            co = np.empty(len(ob.data.vertices) * 3, np.float32)
            ob.data.vertices.foreach_get('co', co)
            d['v'] = hashlib.md5(np.round(co, 6).tobytes()).hexdigest()
            # weights
            w = []
            for v in ob.data.vertices:
                w.append(tuple((g.group, round(g.weight, 5)) for g in v.groups))
            d['w'] = hashlib.md5(repr(w).encode()).hexdigest()
        if ob.type == 'ARMATURE':
            d['bones'] = [(b.name, [round(x, 6) for x in b.head_local], [round(x, 6) for x in b.tail_local], b.parent.name if b.parent else None, b.use_connect) for b in ob.data.bones]
        items.append(d)
    data = {'objects': items, 'armatures': sorted(x.name for x in bpy.data.armatures), 'meshes': sorted(x.name for x in bpy.data.meshes)}
    return hashlib.md5(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest(), data


res = {}
# register / unregister twice
import bfa_quick_rig
ok_reg = True
for i in range(2):
    try:
        bfa_quick_rig.register()
        assert hasattr(bpy.ops.object, 'bfa_quick_rig_from_mesh'), 'op missing after register'
        assert 'bfa_quick_rig_from_mesh' in dir(bpy.ops.object) or True
        bfa_quick_rig.unregister()
        try:
            bpy.ops.object.bfa_quick_rig_from_mesh.poll()
            still = True
        except Exception:
            still = False
        assert not still, 'op still callable after unregister'
        assert not hasattr(bpy.types, 'VIEW3D_PT_bfa_quick_rig'), 'panel type still registered'
    except Exception as e:
        ok_reg = False
        print('REG FAIL', i, repr(e))
bfa_quick_rig.register()
res['register_twice'] = ok_reg
print('register/unregister twice:', ok_reg)

for n in names:
    s, objs = rv.open_mesh(n)
    onames = [o.name for o in objs]
    fresh = lambda: [bpy.data.objects[x] for x in onames]
    rv.select(objs)
    bpy.ops.ed.undo_push(message='start')   # background mode: the undo system must be started explicitly
    r = {}
    h0, d0 = state()
    t0 = time.perf_counter()
    ret = bpy.ops.object.bfa_quick_rig_from_mesh('EXEC_DEFAULT', True, weights=wmode)
    r['run'] = list(ret)
    r['time_operator_s'] = time.perf_counter() - t0
    h1, d1 = state()
    r['changed_by_run'] = h1 != h0
    # second run
    rv.select(fresh())
    try:
        ret2 = bpy.ops.object.bfa_quick_rig_from_mesh('EXEC_DEFAULT', True, weights=wmode)
        r['second_run'] = list(ret2)
    except RuntimeError as e:
        r['second_run'] = 'refused: ' + str(e).strip()[:90]
    h2, _ = state()
    r['second_run_changed_scene'] = h2 != h1
    # undo twice? one undo step: Ctrl+Z restores the scene before the run
    bpy.ops.ed.undo()
    hu, du = state()
    r['undo_restores_exactly'] = hu == h0
    bpy.ops.ed.redo()
    hr, dr = state()
    r['redo_restores_exactly'] = hr == h1
    # remove
    rv.select(fresh())
    retr = bpy.ops.object.bfa_quick_rig_remove('EXEC_DEFAULT', True)
    hrm, drm = state()
    r['remove'] = list(retr)
    r['remove_restores_exactly'] = hrm == h0
    if hrm != h0:
        # what differs
        names0 = {o['n'] for o in d0['objects']}
        namesr = {o['n'] for o in drm['objects']}
        diffs = []
        for o0 in d0['objects']:
            for o1 in drm['objects']:
                if o0['n'] == o1['n'] and o0 != o1:
                    diffs.append({k: (o0.get(k), o1.get(k)) for k in set(o0) | set(o1) if o0.get(k) != o1.get(k) and k not in ('v', 'w')} or 'v/w differ')
        r['remove_diff'] = {'objects_only_before': sorted(names0 - namesr), 'objects_only_after': sorted(namesr - names0), 'changed': diffs[:3],
                            'armatures': (d0['armatures'], drm['armatures'])}
    # undo the remove, rig again for the file
    bpy.ops.ed.undo()
    hb, _ = state()
    r['undo_remove_restores_rig'] = hb == h1

    # --- round 2, point 6: recognition by data. Run again, rename EVERY bone, then second run must still be refused and Remove must still find the rig
    arm_o = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    r['armature_props'] = sorted(arm_o.data.keys())
    for i, bn in enumerate(list(arm_o.data.bones)):
        bn.name = 'zz_renamed_%03d' % i
    groups_after_rename = [g.name for o in fresh() for g in o.vertex_groups]
    r['groups_follow_rename'] = all(g.startswith('zz_renamed_') for g in groups_after_rename) if groups_after_rename else None
    rv.select(fresh())
    try:
        rr = bpy.ops.object.bfa_quick_rig_from_mesh('EXEC_DEFAULT', True, weights=wmode)
        r['renamed_second_run'] = list(rr)
    except RuntimeError as e:
        r['renamed_second_run'] = 'refused: ' + str(e).strip()[:60]
    r['renamed_remove_poll'] = bool(bpy.ops.object.bfa_quick_rig_remove.poll())
    if r['renamed_remove_poll']:
        rr = bpy.ops.object.bfa_quick_rig_remove('EXEC_DEFAULT', True)
        r['renamed_remove'] = list(rr)
    hz, dz = state()
    r['renamed_remove_restores_exactly'] = hz == h0
    res[n] = r
    print('RESULT', n, json.dumps(r))
json.dump(res, open(os.path.join(out, 'checks_%s_%s.json' % ('_'.join(names), wmode)), 'w'), indent=1)
