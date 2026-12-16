# SPDX-License-Identifier: GPL-2.0-or-later
"""Review, headless: in a saved posed file, do the mesh vertices follow the bone they are weighted to most? For every deform bone: the vertices whose largest
weight is that bone, their rest position in the bone's rest frame against their posed position in the bone's posed frame (mm, world). 0 = rigidly with the bone.
Also where the posed DEF, IK and FK bones of each arm are (world). No GPU."""
import bpy
import numpy as np
from mathutils import Vector
dg = bpy.context.evaluated_depsgraph_get()
for m in [o for o in bpy.data.objects if o.type == 'MESH']:
    mods = [md for md in m.modifiers if md.type == 'ARMATURE' and md.object is not None]
    if not mods:
        continue
    rig = mods[0].object
    n = len(m.data.vertices)
    c0 = np.empty(n * 3, np.float32); m.data.vertices.foreach_get("co", c0); c0 = c0.reshape(n, 3)
    ev = m.evaluated_get(dg); me = ev.to_mesh()
    c1 = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", c1); c1 = c1.reshape(n, 3); ev.to_mesh_clear()
    Mw = np.array(m.matrix_world)
    w0 = c0 @ Mw[:3, :3].T + Mw[:3, 3]; w1 = c1 @ Mw[:3, :3].T + Mw[:3, 3]
    names = {g.index: g.name for g in m.vertex_groups}
    best = np.full(n, -1); bw = np.zeros(n)
    for v in m.data.vertices:
        for g in v.groups:
            if g.weight > bw[v.index]:
                bw[v.index] = g.weight; best[v.index] = g.group
    print("MESH", m.name, "rig", rig.name, "unweighted", int((best < 0).sum()), "of", n)
    R = np.array(rig.matrix_world)
    for gi, gname in names.items():
        if gname not in rig.pose.bones:
            continue
        sel = best == gi
        if sel.sum() == 0:
            continue
        pb = rig.pose.bones[gname]
        rest = np.array(rig.matrix_world @ pb.bone.matrix_local); pose = np.array(rig.matrix_world @ pb.matrix)
        a = (np.linalg.inv(rest) @ np.c_[w0[sel], np.ones(sel.sum())].T).T[:, :3]
        b = (np.linalg.inv(pose) @ np.c_[w1[sel], np.ones(sel.sum())].T).T[:, :3]
        d = np.linalg.norm(a - b, axis=1) * 1000
        moved = np.linalg.norm(w1[sel] - w0[sel], axis=1) * 1000
        print("   %-28s verts %6d  moved mean %6.1f mm  off-bone mean %6.1f mm  p95 %6.1f mm" % (gname, int(sel.sum()), moved.mean(), d.mean(), np.percentile(d, 95)))
    for pb in rig.pose.bones:
        if any(pb.name.startswith(p) for p in ("DEF-forearm", "ik_forearm", "fk_forearm", "DEF-hand", "ik_hand.", "fk_hand")):
            print("   bone %-22s head %s" % (pb.name, tuple(round(x, 3) for x in (rig.matrix_world @ pb.head))))
