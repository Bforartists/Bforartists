# SPDX-License-Identifier: GPL-2.0-or-later
"""Probe: which of the two sculpt meshes is messy (non-manifold edges, separate shells, intersections). Headless."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import numpy as np, bmesh
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "Arm-Sculpt-CC0.blend"))
dg = bpy.context.evaluated_depsgraph_get()
out = {}
for o in bpy.data.objects:
    if o.type != 'MESH':
        continue
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    bm = bmesh.new(); bm.from_mesh(me)
    nm = sum(1 for e in bm.edges if len(e.link_faces) != 2)
    bnd = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    over = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    # shells
    seen = set(); shells = []
    for v in bm.verts:
        if v.index in seen: continue
        st = [v]; seen.add(v.index); n = 0
        while st:
            a = st.pop(); n += 1
            for e in a.link_edges:
                w = e.other_vert(a)
                if w.index not in seen: seen.add(w.index); st.append(w)
        shells.append(n)
    out[o.name] = dict(verts=len(me.vertices), faces=len(me.polygons), nonmanifold_edges=nm, boundary_edges=bnd, over2=over, shells=sorted(shells, reverse=True)[:10], n_shells=len(shells),
                       mods=[(m.name, m.type) for m in o.modifiers], scale=list(o.scale), loc=list(o.location), dims=list(o.dimensions), hidden=o.hide_viewport or o.hide_get(),
                       parent=o.parent.name if o.parent else None)
    bm.free(); ev.to_mesh_clear()
print("SCULPT", json.dumps(out, indent=1))
write_json("p_inspect_sculpt.json", out)
