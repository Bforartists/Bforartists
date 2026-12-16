"""dump_mesh.py - world-space vertices and edges of the test meshes to dump/<mesh>.npz (for the pictures). Args: --names a,b|all|new"""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
import numpy as np
import bpy
a = rv.args()
names = [n for _, n in rv.all_names()] if a['names'] == 'all' else ([n for _, n in rv.all_names(('new',))] if a['names'] == 'new' else a['names'].split(','))
for n in names:
    s, objs = rv.open_mesh(n)
    dg = bpy.context.evaluated_depsgraph_get()
    V, E, off = [], [], 0
    for o in objs:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co)
        M = np.array(o.matrix_world)
        V.append(co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3])
        e = np.empty(len(me.edges) * 2, np.int32); me.edges.foreach_get('vertices', e)
        E.append(e.reshape(-1, 2) + off); off += len(me.vertices)
        ev.to_mesh_clear()
    np.savez_compressed(os.path.join(rv.REV, 'dump', n + '.npz'), V=np.vstack(V).astype(np.float32), E=np.vstack(E))
    print('DUMP', n, off)
