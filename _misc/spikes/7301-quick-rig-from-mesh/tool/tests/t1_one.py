"""t1_one.py - one mesh from the button to a posed picture (headless). Args: --mesh NAME [--opts JSON] [--out DIR] [--pose 1]
Runs the operator, dumps bones (rest) and, with --pose, rotates the first bone of every chain by 30 degrees and dumps the
deformed mesh vertices to a npz so that the picture script can draw rest and posed state."""
import sys, os, json, time
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K
import bpy
import numpy as np
from mathutils import Euler

a = K.parse_args()
name = a['mesh']
opts = json.loads(a.get('opts', '{}'))
out = a.get('out', os.path.join(K.WORK, 'results', 'one'))
os.makedirs(out, exist_ok=True)
s, objs = K.open_mesh(name)
K.register()
K.select(objs)
t0 = time.perf_counter()
r = bpy.ops.object.bfa_quick_rig_from_mesh('EXEC_DEFAULT', True, **opts)
dt = time.perf_counter() - t0
print('RESULT', name, r, 'time %.2f' % dt)
arm = bpy.context.view_layer.objects.active
print('armature', arm.name, len(arm.data.bones), 'bones')
rig = {'mesh': name, 'bones': K.dump_armature(arm), 'time': dt}
json.dump(rig, open(os.path.join(out, name + '.rig.json'), 'w'))
if a.get('pose'):
    dg = bpy.context.evaluated_depsgraph_get()
    def verts():
        res = []
        for o in objs:
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            co = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get('co', co)
            M = np.array(o.matrix_world)
            res.append(co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3])
            ev.to_mesh_clear()
        return np.vstack(res)
    rest = verts()
    Fs, off = [], 0
    for o in objs:
        ev = o.evaluated_get(dg); me = ev.to_mesh(); me.calc_loop_triangles()
        t = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('vertices', t)
        Fs.append(t.reshape(-1, 3) + off); off += len(me.vertices); ev.to_mesh_clear()
    F = np.vstack(Fs)
    bpy.context.view_layer.objects.active = arm
    firsts = [b.name for b in arm.data.bones if b.parent is None or not b.use_connect or b.parent.children[0] != b or True]
    # rotate the first bone of every chain: bone whose parent is another chain or none
    def chain_of(n):
        return n.rsplit('.', 2)[0] if n[-2:] in ('.L', '.R') else n.rsplit('.', 1)[0]
    chains_seen = {}
    for b in arm.data.bones:
        c = chain_of(b.name)
        if c not in chains_seen:
            chains_seen[c] = b.name
    posed = {}
    for c, bn in chains_seen.items():
        pb = arm.pose.bones[bn]
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = Euler((np.radians(30), 0, 0))
        bpy.context.view_layer.update()
        posed[c] = verts()
        pb.rotation_euler = Euler((0, 0, 0))
    np.savez_compressed(os.path.join(out, name + '.pose.npz'), rest=rest, F=F, **{k.replace('.', '_'): v for k, v in posed.items()})
    print('posed chains', list(chains_seen))
