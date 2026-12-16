"""r2_plain_save.py (from t4_plain_save.py) - R4 (plain Blender): rig a mesh with the operator, put a pose on several bones, save the file and the evaluated vertices (npz).
Args: --mesh NAME [--weights SMOOTH|AUTO|RIGID]. Writes results/r4/plain_<name>.blend and plain_<name>_bfa.npz"""
import sys, os, json, math
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
import bpy, numpy as np
a = rv.args()
mod = rv.use_code(a.get('code', 'r2'))
n = a['mesh']
s, objs = rv.open_mesh(n)
mod.register()
rv.select(objs)
bpy.ops.object.bfa_quick_rig_from_mesh('EXEC_DEFAULT', True, weights=a.get('weights', 'AUTO'))
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
rng = np.random.default_rng(5)
for pb in arm.pose.bones:
    pb.rotation_mode = 'XYZ'
    pb.rotation_euler = tuple(float(x) for x in rng.uniform(-0.35, 0.35, 3))
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
V = []
for o in sorted(objs, key=lambda o: o.name):
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', co)
    V.append(co.reshape(-1, 3).astype(np.float64) @ np.array(o.matrix_world)[:3, :3].T + np.array(o.matrix_world)[:3, 3])
    ev.to_mesh_clear()
V = np.vstack(V)
out = os.path.join(rv.REV, 'results', 'r4')
os.makedirs(out, exist_ok=True)
np.save(os.path.join(out, 'plain_%s_bfa.npy' % n), V)
fp = os.path.join(out, 'plain_%s.blend' % n)
bpy.ops.wm.save_as_mainfile(filepath=fp, compress=True)
print('SAVED', n, len(arm.data.bones), 'bones', V.shape, 'moved max %.3f m' % float(np.abs(V - np.vstack([K_o for K_o in [np.array([[0, 0, 0]])]])).max()) if False else '')
