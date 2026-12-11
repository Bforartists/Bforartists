# SPDX-License-Identifier: GPL-2.0-or-later
"""Review, headless: where the torn edges of a posed file are (edges stretched over 2x), and the weights of their two vertices (largest groups). No GPU."""
import bpy
import numpy as np
dg = bpy.context.evaluated_depsgraph_get()
for m in [o for o in bpy.data.objects if o.type == 'MESH']:
    if not any(md.type == 'ARMATURE' and md.object is not None for md in m.modifiers):
        continue
    n = len(m.data.vertices)
    c0 = np.empty(n * 3, np.float32); m.data.vertices.foreach_get("co", c0); c0 = c0.reshape(n, 3).astype(np.float64)
    ev = m.evaluated_get(dg); me = ev.to_mesh()
    c1 = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", c1); c1 = c1.reshape(n, 3).astype(np.float64); ev.to_mesh_clear()
    ne = len(m.data.edges)
    ed = np.empty(ne * 2, np.int32); m.data.edges.foreach_get("vertices", ed); ed = ed.reshape(ne, 2)
    r = np.linalg.norm(c1[ed[:, 0]] - c1[ed[:, 1]], axis=1) / np.maximum(np.linalg.norm(c0[ed[:, 0]] - c0[ed[:, 1]], axis=1), 1e-9)
    bad = np.nonzero(r > 2.0)[0]
    names = {g.index: g.name for g in m.vertex_groups}
    Mw = np.array(m.matrix_world)
    zl, zh = c0[:, 2].min(), c0[:, 2].max()
    print("MESH", m.name, "edges over 2x:", len(bad))
    seen = set()
    for e in bad[np.argsort(-r[bad])][:400]:
        for v in ed[e]:
            if v in seen:
                continue
            seen.add(v)
    # group the torn vertices by height band and print a few with weights
    pts = sorted(seen, key=lambda v: c0[v, 2])
    shown = {}
    for v in pts:
        band = int(10 * (c0[v, 2] - zl) / (zh - zl))
        if shown.get(band, 0) >= 3:
            continue
        shown[band] = shown.get(band, 0) + 1
        ws = sorted(((names[g.group], round(g.weight, 2)) for g in m.data.vertices[v].groups if g.weight > 0.01), key=lambda t: -t[1])[:4]
        w = Mw[:3, :3] @ c0[v] + Mw[:3, 3]
        print("   v%-6d height %3d %%  world %s  moved %.0f mm  weights %s" % (v, int(100 * (c0[v, 2] - zl) / (zh - zl)), tuple(round(x, 3) for x in w),
                                                                         1000 * np.linalg.norm(c1[v] - c0[v]), ws or "NONE"))
