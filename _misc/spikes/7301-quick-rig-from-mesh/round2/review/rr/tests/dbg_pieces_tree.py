"""dbg_pieces_tree.py - review: bone tree of an assembly rig (Separate Pieces): bone, parent, head, tail, the object(s) whose vertices it carries."""
import sys, os, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
import numpy as np
import bpy
a = rv.args()
mod = rv.use_code(a.get('code', 'patched')); mod.register()
for n in a['names'].split(','):
    s, objs = rv.open_mesh(n); rv.select(objs)
    bpy.ops.object.bfa_quick_rig_from_mesh('EXEC_DEFAULT', True)
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    carry = {}
    for o in objs:
        for vg in o.vertex_groups:
            carry.setdefault(vg.name, set()).add(o.name)
    print('TREE', n)
    for b in arm.data.bones:
        print('   %-18s parent %-18s head %s tail %s carries %s' % (b.name, b.parent.name if b.parent else '-', np.round(arm.matrix_world @ b.head_local, 3).tolist(), np.round(arm.matrix_world @ b.tail_local, 3).tolist(), sorted(carry.get(b.name, []))))
    for o in objs:
        V = np.array([o.matrix_world @ v.co for v in o.data.vertices])
        print('   object %-18s box %s .. %s' % (o.name, np.round(V.min(0), 3).tolist(), np.round(V.max(0), 3).tolist()))
