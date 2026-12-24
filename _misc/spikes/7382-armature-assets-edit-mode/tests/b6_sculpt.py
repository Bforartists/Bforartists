# SPDX-License-Identifier: GPL-2.0-or-later
"""B6 (headless, #7382): drops along the two sculpted arms, with and without the world bias: which end is the root. The shoulder end of each is the thicker end of the mesh."""
import sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *
import numpy as np
from bfa_rigging import bias
real = bias.decide
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "Arm-Sculpt-CC0.blend"))
drop.register()
defn = definition()
dg = bpy.context.evaluated_depsgraph_get()
res = {}
for obj in [o for o in bpy.data.objects if o.type == 'MESH']:
    P = np.array([obj.matrix_world @ v.co for v in obj.data.vertices])
    u, s, vt = np.linalg.svd(P[::max(1, len(P) // 6000)] - P.mean(0), full_matrices=False)
    t = (P - P.mean(0)) @ vt[0]
    ends = []
    for q in (0.0, 1.0):
        v = t.min() + q * np.ptp(t)
        sel = P[np.abs(t - v) < 0.12 * np.ptp(t)]
        rad = np.linalg.norm(sel - sel.mean(0) - np.outer((sel - sel.mean(0)) @ vt[0], vt[0]), axis=1)
        ends.append((float(np.percentile(rad, 80)), [round(float(x), 3) for x in sel.mean(0)]))
    print("B6", obj.name, len(P), "ends (radius, centre)", ends)
    rows = []
    srt = P[np.argsort(t)]
    for f in (0.08, 0.3, 0.5, 0.7, 0.92):
        c = Vector(srt[int(f * (len(P) - 1))])
        for vname in ("front", "three_q_fl"):
            view = HV.MatView(vname, c, True, dist=5.0)
            o, d = view.ray_at(view.project(c))
            row = {}
            for mode, fn in (("before", lambda *a, **k: (False, "none", "")), ("after", real)):
                bias.decide = fn
                drop._guess_memo.clear()
                st = drop.make_state(dg, bpy.context.scene, defn, "arm", o, d, allowed={obj.name})
                if st["kind"] == "ok":
                    a, b = st["tube"]["joints"][0][1], st["tube"]["joints"][-1][1]
                    thick = Vector(ends[0][1] if ends[0][0] > ends[1][0] else ends[1][1])
                    thin = Vector(ends[1][1] if ends[0][0] > ends[1][0] else ends[0][1])
                    if mode == "after" and (st.get("guess") or {}).get("kind") == "mesh":
                        print("B6M", f, vname, round(st["tube"]["length"], 2), [round(x, 2) for x in a], [round(x, 2) for x in b], st["tube"].get("root_end"), st.get("bias"), st["guess"]["text"])
                    row[mode] = ((a - thick).length < (a - thin).length, (st.get("guess") or {}).get("kind"), st["needs_adjust"], (st.get("bias") or {}).get("rule"))
                else:
                    row[mode] = (None, st["kind"])
            rows.append(row)
    bias.decide = real
    for mode in ("before", "after"):
        print("B6", obj.name, mode, collections.Counter(r[mode] for r in rows).most_common())
