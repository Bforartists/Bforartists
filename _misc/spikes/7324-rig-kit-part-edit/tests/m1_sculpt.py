# SPDX-License-Identifier: GPL-2.0-or-later
"""M1 (sculpt): cache build and limb search time on the two sculpted arms (3k and 198k vertices), cold search from 12 seeds along each mesh."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import numpy as np
from bfa_rigging import limb, placement
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "Arm-Sculpt-CC0.blend"))
dg = bpy.context.evaluated_depsgraph_get()
PROXY = os.environ.get("BFA_PROXY", "auto")
MAXR = float(os.environ.get("BFA_MAXR", "0.2"))
res = {}
for o in [o for o in bpy.data.objects if o.type == 'MESH']:
    t0 = time.perf_counter()
    c = limb.LimbCache(dg, o, proxy=PROXY)
    cache_ms = (time.perf_counter() - t0) * 1000
    nvr = len(o.data.vertices)
    rc = np.empty(nvr * 3, np.float32); o.data.vertices.foreach_get("co", rc)         # seeds are chosen on the REAL mesh whatever the finder uses
    co = rc.reshape(nvr, 3).astype(np.float64) @ np.array(o.matrix_world.to_3x3()).T + np.array(o.matrix_world.translation)
    ctr = co.mean(axis=0)
    u, s, vt = np.linalg.svd(co - ctr, full_matrices=False)
    ax = vt[0]; pr = (co - ctr) @ ax
    rows = []
    for f in np.linspace(0.1, 0.9, 12):
        target = pr.min() + f * (pr.max() - pr.min())
        i = int(np.argmin(np.abs(pr - target) + 5 * np.linalg.norm((co - ctr) - np.outer(pr, ax), axis=1)))
        p = Vector(co[i])
        h = o.closest_point_on_mesh(o.matrix_world.inverted() @ p)
        c.reset()
        r = limb.find_limb(c, h[3], p, part="arm", max_radius=MAXR)
        rows.append(dict(f=round(float(f), 2), ok=r["ok"], reason=r["reason"], ms=round(r["ms"], 1), casts=r["casts"], patch=r.get("patch_verts"), length=round(r["length"], 3), visited=r.get("visited")))
    res[o.name] = dict(verts=len(o.data.vertices), proxy_mode=PROXY, is_proxy=c.is_proxy, proxy_info=c.proxy_info, cache_ms=round(cache_ms, 1), rows=rows,
                       found=sum(1 for r in rows if r["ok"]), ms_med=med([r["ms"] for r in rows]), ms_max=max(r["ms"] for r in rows))
    print("SCULPT", PROXY, c.is_proxy, o.name, res[o.name]["verts"], "cache", res[o.name]["cache_ms"], "found", res[o.name]["found"], "of 12 ms med", res[o.name]["ms_med"], "max", res[o.name]["ms_max"], [r["reason"][:30] for r in rows if not r["ok"]][:2])
write_json("m1_sculpt%s.json" % ("" if PROXY == "auto" else "_" + PROXY), res)
