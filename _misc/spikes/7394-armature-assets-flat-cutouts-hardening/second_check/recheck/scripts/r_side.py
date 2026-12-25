"""Side names on every limb of the real characters: name, distance of the root from the torso middle in half widths, draw order. Truth side from the piece names. arg: none"""
import sys, os, json
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); W = os.path.dirname(os.path.dirname(H))
sys.path.insert(0, os.path.join(W, "tests"))
_H = H
from flib import *
H = _H          # the helper has an H of its own (the tests folder)
register(); N = Vector((0, -1, 0)); CH = os.path.join(os.path.dirname(W), "shared_input", "cc0_cutouts")
S = json.load(open(os.path.join(CH, "SPLIT.json"))); D = dict(arm="Part Arm", leg="Part Leg")
tot = [0, 0]; both = 0
for i, c in enumerate(S["tune"] + S["holdout"], 1):
    if i == 12: continue
    open_blend(os.path.join(CH, "characters", c, c + ".blend")); T = json.load(open(os.path.join(CH, "characters", c, c + ".json")))
    names = {}
    for limb, sp in T["limbs"].items():
        J = [Vector(v["co"]) for v in sp["joints"].values()]
        for a, b in zip(J, J[1:]):
            for f in (.3, .5, .7):
                p = a.lerp(b, f); st = state(defn(D[limb[:3]]), limb[:3], Vector((p.x, 0, p.z)) + N * 20, -N); m = st.get("flat")
                if not m or not m["joints"]: continue
                g = {x.split("#")[0] for x in m["chosen"]}
                if len(g & set(sp["pieces"])) < max(1, len(sp["pieces"]) - 1): continue
                F = m["F"]; body = [q for q in FC.bodies(F) if q.id in m["comp"]]
                q = max(body, key=lambda q: F.shape(q)["area"]) if body else None
                off = (m["joints"][0][0] - F.shape(q)["centre"][0]) / F.shape(q)["half"] if q else None
                s = A.part_from_state(st, defn(D[limb[:3]]))["label"]; ok = s[-2:] == limb[-2:]
                tot[0] += ok; tot[1] += 1
                e = names.setdefault(limb, {}); e.setdefault((s, None if off is None else round(float(off), 2), q and q.id, q and q.depth, max(F.by_id[x].depth for x in m["chosen"] if not q or x != q.id)), 0)
                e[list(e)[-1]] += 1
    for l, e in names.items():
        print("RES", i, l, "OK " if all(k[0][-2:] == l[-2:] for k in e) else "BAD", e, flush=True)
print("RES total right side", tot)
