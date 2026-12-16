"""lamp_pose.py --code r1|r2 --mesh lamp_desk --weights RIGID|AUTO: rig the mesh, rotate the bone whose head is nearest to the centre of the object `lamp_hinge_mid` by 40 degrees
about its local X, save the posed vertices + edges + posed bones to results/lamp_pose_<code>.npz (pictures: draw_lamp_pose.py)."""
import sys, os, math
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
import numpy as np
import bpy
a = rv.args()
mod = rv.use_code(a.get('code', 'r2'))
mod.register()
n = a.get('mesh', 'lamp_desk')
s, objs = rv.open_mesh(n)
target = bpy.data.objects.get(a.get('part', 'lamp_hinge_mid'))
rv.select(objs)
bpy.ops.object.bfa_quick_rig_from_mesh('EXEC_DEFAULT', True, weights=a.get('weights', 'AUTO'))
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
M = np.array(arm.matrix_world)
c = np.array(target.matrix_world.translation) if target else np.zeros(3)
best = arm.pose.bones.get(target.name) if (target and arm.pose.bones.get(target.name)) else min(arm.pose.bones, key=lambda pb: np.linalg.norm((M[:3, :3] @ np.array(pb.bone.head_local) + M[:3, 3]) - c))
print('posed bone', best.name)
def dump(tag):
    dg = bpy.context.evaluated_depsgraph_get()
    V, E, off = [], [], 0
    for o in objs:
        ev = o.evaluated_get(dg); me = ev.to_mesh()
        co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co)
        V.append(co.reshape(-1, 3) @ np.array(o.matrix_world)[:3, :3].T + np.array(o.matrix_world)[:3, 3])
        e = np.empty(len(me.edges) * 2, np.int32); me.edges.foreach_get('vertices', e); E.append(e.reshape(-1, 2) + off); off += len(me.vertices)
        ev.to_mesh_clear()
    B = [np.concatenate([M[:3, :3] @ np.array(pb.head) + M[:3, 3], M[:3, :3] @ np.array(pb.tail) + M[:3, 3]]) for pb in arm.pose.bones]
    return np.vstack(V), np.vstack(E), np.array(B)
V0, E, B0 = dump('rest')
best.rotation_mode = 'XYZ'; best.rotation_euler = (math.radians(40), 0, 0)
bpy.context.view_layer.update()
V1, E, B1 = dump('posed')
np.savez(os.path.join(rv.REV, 'results', 'lamp_pose_%s.npz' % a.get('code', 'r2')), V0=V0, V1=V1, E=E, B1=B1, name=best.name)
print('SAVED', best.name, 'moved verts', int((np.linalg.norm(V1 - V0, axis=1) > 1e-4).sum()), 'of', len(V0))
