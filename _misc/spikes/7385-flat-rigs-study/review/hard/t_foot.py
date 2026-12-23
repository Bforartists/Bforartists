# SPDX-License-Identifier: GPL-2.0-or-later
"""The builder's own characters, drops on the FOOT (their test has thigh and shin drops only), and the F key (flip the root) on a flat target. -> results/foot_flip.json"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlib import *
register()
out = dict(foot=[], flip=[])
B = os.path.join(R, "repro", "blend")
for f in sorted(x[:-5] for x in os.listdir(B) if x.startswith("flat_") and x.endswith(".json")):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(B, f + ".blend")); flat.clear(); drop._guess_memo.clear()
    T = json.load(open(os.path.join(B, f + ".json"))); T.update(normal=(0, -1, 0), size=1.0)
    d = defn("Part Leg")
    for limb in ("leg.L", "leg.R"):
        a, b = (Vector(T["joints"][limb][k]) for k in ("ankle", "toe_tip"))
        for t in (0.3, 0.5, 0.7):
            st = state(d, "leg", *ray(a.lerp(b, t), (0, -1, 0), T))
            e, L = errors(st, T, limb)
            out["foot"].append(dict(file=f, limb=limb, f=t, worst=round(max(e.values()), 1) if e else None, pieces=((st.get("guess") or {}).get("notes") or {}).get("pieces")))
print("RES foot drops on the builder's files:", len(out["foot"]), "worst per drop", sorted(set(r["worst"] for r in out["foot"])), out["foot"][0]["pieces"])
for case in ("base", "side_view", "gp_base"):
    T = open_case(case); d = defn("Part Arm")
    p = Vector(T["joints"]["arm.L"]["shoulder"]).lerp(Vector(T["joints"]["arm.L"]["elbow"]), 0.5)
    J = [[tuple(round(v, 4) for v in q) for _n, q, _s in state(d, "arm", *ray(p, T["normal"], T), flip=fl)["tube"]["joints"]] for fl in (False, True)]
    out["flip"].append(dict(case=case, changes=J[0] != J[1])); print("RES flip", case, "changes the guess:", J[0] != J[1])
dump("foot_flip.json", out)
