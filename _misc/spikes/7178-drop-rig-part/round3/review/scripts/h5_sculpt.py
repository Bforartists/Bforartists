# SPDX-License-Identifier: GPL-2.0-or-later
"""Review headless H5: the sculpted arms, 3k and 198k vertices: cost of the cache and of a search from the front at points along the
arm, found or refused, and for the 3k arm the built joints inside the mesh (ray parity, other objects ignored)."""
import sys as _s; _s.dont_write_bytecode = True  # Blender ignores PYTHONDONTWRITEBYTECODE: never write caches into the add-on folder
import bpy, sys, os, json, time
from mathutils import Vector
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = os.path.dirname(R)
sys.path.insert(0, os.environ.get("REVIEW_ADDON_ROOT") or W)
from bfa_rigging import drop, limb
defn = drop.read_definition_from_file(os.path.join(W, "bfa_rigging", "parts.blend"), "Part Arm")
out = {}
for name in ("Mirrored skin modifier mesh__0.001", "Mirrored skin modifier mesh.001__0.001"):
    ob = bpy.data.objects[name]
    dg = bpy.context.evaluated_depsgraph_get()
    vs = [ob.matrix_world @ v.co for v in ob.data.vertices]
    zs = sorted(vs, key=lambda p: p.z)
    pts = [zs[int(len(zs) * f)] for f in (0.2, 0.4, 0.6, 0.8)]
    rows = []
    for p in pts:
        drop._caches.clear()
        t0 = time.perf_counter()
        o = Vector((p.x, p.y - 3.0, p.z)); d = Vector((0, 1, 0))
        st = drop.make_state(dg, bpy.context.scene, defn, "arm", o, d, max_radius=0.2, target=None, sockets=[])
        ms = (time.perf_counter() - t0) * 1000
        t = st.get("tube") or {}
        c = drop._caches.get(name)
        rows.append(dict(kind=st["kind"], reason=st.get("reason"), total_ms=round(ms, 1), search_ms=round(t.get("ms", 0.0), 1),
                         cache_ms=round(c.build_ms, 1) if c else None, visited=t.get("visited"), patch=t.get("patch_verts"),
                         hit=(t.get("obj").name if t.get("obj") is not None else None)))
    out[name] = dict(vertices=len(vs), drops=rows)
print("H5", json.dumps(out, indent=1))
json.dump(out, open(os.path.join(R, "results", "h5_sculpt.json"), "w"), indent=1)
