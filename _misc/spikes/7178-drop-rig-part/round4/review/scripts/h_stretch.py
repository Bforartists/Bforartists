# SPDX-License-Identifier: GPL-2.0-or-later
"""Review, headless: in a saved posed file, how much the bound mesh tears. For every edge the ratio posed length / rest length; a tear (one side of the
surface follows a bone, the other stays) shows as edges stretched far beyond what a bend gives. Reported per body region (height bands of the rest mesh,
as a share of the height: feet 0-10 %, shins 10-28 %, knees 28-34 %, thighs 34-48 %, hips 48-56 %, belly/chest 56-80 %, neck 80-87 %, head 87-100 %) and
side (x of the rest mesh against its centre). Also: unbound objects of the scene that sit inside the body's bounding box (eyes, clothes) and stay when posed."""
import bpy
import numpy as np
dg = bpy.context.evaluated_depsgraph_get()
BANDS = [("feet", 0.0, 0.10), ("shins", 0.10, 0.28), ("knees", 0.28, 0.34), ("thighs", 0.34, 0.48), ("hips", 0.48, 0.56), ("belly_chest", 0.56, 0.80),
         ("neck", 0.80, 0.87), ("head", 0.87, 1.01)]
for m in [o for o in bpy.data.objects if o.type == 'MESH']:
    mods = [md for md in m.modifiers if md.type == 'ARMATURE' and md.object is not None]
    if not mods:
        continue
    n = len(m.data.vertices)
    c0 = np.empty(n * 3, np.float32); m.data.vertices.foreach_get("co", c0); c0 = c0.reshape(n, 3).astype(np.float64)
    ev = m.evaluated_get(dg); me = ev.to_mesh()
    if len(me.vertices) != n:
        print("MESH", m.name, "evaluated vertex count differs (modifier before the armature): skipped"); ev.to_mesh_clear(); continue
    c1 = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", c1); c1 = c1.reshape(n, 3).astype(np.float64); ev.to_mesh_clear()
    ne = len(m.data.edges)
    ed = np.empty(ne * 2, np.int32); m.data.edges.foreach_get("vertices", ed); ed = ed.reshape(ne, 2)
    l0 = np.linalg.norm(c0[ed[:, 0]] - c0[ed[:, 1]], axis=1); l1 = np.linalg.norm(c1[ed[:, 0]] - c1[ed[:, 1]], axis=1)
    r = l1 / np.maximum(l0, 1e-9)
    z = (c0[ed[:, 0], 2] + c0[ed[:, 1], 2]) / 2
    x = (c0[ed[:, 0], 0] + c0[ed[:, 1], 0]) / 2
    zl, zh = c0[:, 2].min(), c0[:, 2].max(); H = zh - zl
    xc = float(np.median(c0[:, 0]))
    mv = np.linalg.norm(c1 - c0, axis=1)
    print("MESH %s verts %d edges %d  moved>1mm: %d vertices" % (m.name, n, ne, int((mv * float(np.mean(m.matrix_world.to_scale())) > 0.001).sum())))
    for name, a, b in BANDS:
        for side, sel in (("L", x > xc), ("R", x <= xc)):
            s = (z >= zl + a * H) & (z < zl + b * H) & sel
            if s.sum() == 0:
                continue
            rr = r[s]
            print("   %-12s %s edges %5d  stretch max %5.2f  p99 %5.2f  over 1.5x: %4d  over 2x: %4d  squashed under 0.5x: %4d" % (
                name, side, int(s.sum()), rr.max(), np.percentile(rr, 99), int((rr > 1.5).sum()), int((rr > 2.0).sum()), int((rr < 0.5).sum())))
    # unbound objects inside the body's box that do not follow
    lo = np.array(m.matrix_world) @ np.r_[c0.min(axis=0), 1]; hi = np.array(m.matrix_world) @ np.r_[c0.max(axis=0), 1]
    for o in bpy.data.objects:
        if o.type != 'MESH' or o == m:
            continue
        p = np.array(o.matrix_world.translation)
        bb = [o.matrix_world @ __import__("mathutils").Vector(c) for c in o.bound_box]
        ctr = np.mean([tuple(v) for v in bb], axis=0)
        inside = all(min(lo[i], hi[i]) - 0.05 <= ctr[i] <= max(lo[i], hi[i]) + 0.05 for i in range(3))
        bound = any(md.type == 'ARMATURE' and md.object is not None for md in o.modifiers)
        par = o.parent.name if o.parent else None
        if inside:
            print("   OTHER %-34s bound=%s parent=%s parent_type=%s parent_bone=%s" % (o.name, bound, par, o.parent_type, o.parent_bone))
