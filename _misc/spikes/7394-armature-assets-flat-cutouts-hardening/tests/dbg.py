# SPDX-License-Identifier: GPL-2.0-or-later
"""One drop, explained.  run_bfa.sh <blend> tests/dbg.py -- <limb> <segment> <share>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flib import *
register()
path = bpy.data.filepath
T = json.load(open(path[:-6] + ".json"))
limb, i, f = ARGS[0], int(ARGS[1]), float(ARGS[2])
n = Vector(T["normal"])
v = [Vector(p) for p in T["joints"][limb].values()]
p = v[i].lerp(v[i + 1], f)
st = state(defn("Part " + ("Arm" if limb.startswith("arm") else "Leg")), "arm" if limb.startswith("arm") else "leg", p + n * 20 * max(1, T["size"]), -n)
m = st.get("flat")
if m is None:
    print("RES refused", st.get("flat_refused"))
else:
    F = m["F"]
    print("RES chosen", m["chosen"], "picked", m["picked"])
    print("RES slots", m["slots"], "ask", m["ask"])
    for k, (j, t) in enumerate(zip(FU.world_joints(m), v)):
        d = j - t; d -= n * d.dot(n)
        print("RES joint", k, round(d.length / limb_len(T, limb), 3))
    for q in m["comp"]:
        S = F.shape(F.by_id[q])
        print("RES piece %-12s centre %6.3f %6.3f len %.3f half %.3f area %.4f depth %.3f body %s" % (q, *S["centre"], S["length"], S["half"], S["area"], F.by_id[q].depth, FC.is_body(F, F.by_id[q])))
if m is not None:
    print("RES truth ", [tuple(np.round(F.q_of(q), 3).tolist()) for q in v])
    print("RES model ", [tuple(np.round(q, 3).tolist()) for q in m["joints"]])
    for q in m["comp"]:
        e = F.shape(F.by_id[q])["ends"]
        print("RES ends %-12s %s r %.3f | %s r %.3f" % (q, np.round(e[0]["tip"], 3).tolist(), e[0]["r"], np.round(e[1]["tip"], 3).tolist(), e[1]["r"]))
