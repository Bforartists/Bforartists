# SPDX-License-Identifier: GPL-2.0-or-later
"""Review, headless: lists the rigs of a saved review file, their pose bones with a non-rest pose, the IK/FK switch value, and how far the
evaluated mesh of each bound mesh is from its rest shape (max / mean mm). No GPU."""
import bpy
import numpy as np
dg = bpy.context.evaluated_depsgraph_get()
for r in [o for o in bpy.data.objects if o.type == 'ARMATURE']:
    print("RIG", r.name, "bones", len(r.data.bones), "parent", r.parent)
    for pb in r.pose.bones:
        moved = any(abs(x) > 1e-6 for x in pb.location) or any(abs(x) > 1e-6 for x in pb.rotation_euler)
        props = {k: pb[k] for k in pb.keys() if isinstance(pb[k], (int, float))}
        if moved or props:
            print("   PB", pb.name, "loc", tuple(round(x, 3) for x in pb.location), "rot", tuple(round(x, 3) for x in pb.rotation_euler), props,
                  [c.type + ":" + c.name + ("(%.2f)" % c.influence) for c in pb.constraints])
for m in [o for o in bpy.data.objects if o.type == 'MESH']:
    arms = [md for md in m.modifiers if md.type == 'ARMATURE']
    if not arms:
        continue
    n = len(m.data.vertices)
    c0 = np.empty(n * 3, np.float32); m.data.vertices.foreach_get("co", c0)
    ev = m.evaluated_get(dg); me = ev.to_mesh()
    c1 = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", c1); ev.to_mesh_clear()
    if len(c1) == len(c0):
        d = np.linalg.norm((c1 - c0).reshape(-1, 3), axis=1) * float(np.mean(m.matrix_world.to_scale())) * 1000
        print("MESH", m.name, "verts", n, "moved max %.1f mm, mean %.1f mm, over 5 mm: %d" % (d.max(), d.mean(), int((d > 5).sum())))
