"""t4_plain_check.py - runs in PLAIN Blender: opens results/r4/plain_<name>.blend (made by Bforartists with Quick Rig), evaluates the posed mesh and compares with plain_<name>_bfa.npy.
Args: --mesh NAME. Prints the largest difference in metres and whether Blender knows the add-on (it must not need it)."""
import sys, os, json
sys.dont_write_bytecode = True
import bpy, numpy as np
a = sys.argv[sys.argv.index('--') + 1:]
n = a[a.index('--mesh') + 1]
W = a[a.index('--work') + 1]
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, 'results', 'r4', 'plain_%s.blend' % n))
objs = sorted([o for o in bpy.data.objects if o.type == 'MESH'], key=lambda o: o.name)
dg = bpy.context.evaluated_depsgraph_get()
V = []
for o in objs:
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', co)
    V.append(co.reshape(-1, 3).astype(np.float64) @ np.array(o.matrix_world)[:3, :3].T + np.array(o.matrix_world)[:3, 3])
    ev.to_mesh_clear()
V = np.vstack(V)
V0 = np.load(os.path.join(W, 'results', 'r4', 'plain_%s_bfa.npy' % n))
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE']
print('PLAIN', bpy.app.version_string, 'RESULT', n, 'bones', len(arm[0].data.bones), 'verts', len(V), 'max diff m %.3e' % float(np.abs(V - V0).max()), 'ok(1e-5)', bool(np.abs(V - V0).max() < 1e-5),
      'addon loaded in plain:', 'bfa_quick_rig' in sys.modules, 'custom props on armature:', list(arm[0].keys()), 'on meshes:', [list(o.keys()) for o in objs])
