# SPDX-License-Identifier: GPL-2.0-or-later
"""Probe: in a saved flow file, pose one control and list the torn edges' vertices with their weights. -- <control> <dx> <dy> <dz>"""
import bpy, sys, numpy as np
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]
bn, v = a[0], Vector(tuple(float(x) for x in a[1:4]))
mesh = [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object for m in o.modifiers)][0]
rig = [m.object for m in mesh.modifiers if m.type == 'ARMATURE'][0]
n = len(mesh.data.vertices); c0 = np.empty(n * 3, np.float32); mesh.data.vertices.foreach_get("co", c0); c0 = c0.reshape(n, 3)
ed = np.empty(len(mesh.data.edges) * 2, np.int32); mesh.data.edges.foreach_get("vertices", ed); ed = ed.reshape(-1, 2)
l0 = np.linalg.norm(c0[ed[:, 0]] - c0[ed[:, 1]], axis=1)
bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='POSE')
p = rig.pose.bones[bn]; p.location = Vector(p.location) + (p.matrix.to_3x3().inverted() @ rig.matrix_world.to_3x3().inverted() @ v)
bpy.context.view_layer.update()
ev = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); c1 = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", c1); c1 = c1.reshape(n, 3); ev.to_mesh_clear()
r = np.linalg.norm(c1[ed[:, 0]] - c1[ed[:, 1]], axis=1) / np.maximum(l0, 1e-9)
names = {g.index: g.name for g in mesh.vertex_groups}
bad = np.nonzero(r > 3)[0]
print("TORN", len(bad), "max", r.max())
seen = set()
for e in bad[:60]:
    for vi in ed[e]:
        if int(vi) in seen: continue
        seen.add(int(vi)); vv = mesh.data.vertices[int(vi)]
        print("  v", int(vi), [round(float(x), 2) for x in c0[vi]], "moved", round(float(np.linalg.norm(c1[vi] - c0[vi])), 3), {names[g.group]: round(g.weight, 2) for g in vv.groups})
