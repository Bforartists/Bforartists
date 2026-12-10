"""compare two T2 dumps (Bforartists vs Blender) and report the jump sizes of the raw parent switch.
  python t2_compare.py <bfa.json> <blender.json> <out.json>"""
import json, sys, math
a = json.load(open(sys.argv[1])); b = json.load(open(sys.argv[2]))
out = {"states": {}, "overall_max_bone_mm": 0.0, "overall_max_vertex_mm": 0.0, "overall_max_matrix_element": 0.0}


def d(u, v):
    return math.dist(u, v) * 1000.0


for k in a["states"]:
    sa, sb = a["states"][k], b["states"][k]
    mb = max(max(d(sa["bones"][n]["head"], sb["bones"][n]["head"]), d(sa["bones"][n]["tail"], sb["bones"][n]["tail"])) for n in sa["bones"])
    me = max(abs(x - y) for n in sa["bones"] for ra, rb in zip(sa["bones"][n]["matrix"], sb["bones"][n]["matrix"]) for x, y in zip(ra, rb))
    mv = max(d(u, v) for u, v in zip(sa["verts"], sb["verts"]))
    out["states"][k] = {"max_bone_mm": mb, "max_matrix_element": me, "max_vertex_mm": mv}
    out["overall_max_bone_mm"] = max(out["overall_max_bone_mm"], mb)
    out["overall_max_vertex_mm"] = max(out["overall_max_vertex_mm"], mv)
    out["overall_max_matrix_element"] = max(out["overall_max_matrix_element"], me)
# jump sizes of the raw switch (Bforartists data): ik_hand.L head and DEF-hand.L head, world -> chest -> hips
S = a["states"]
jumps = {}
for x, y in (("05_parent_0_World", "05_parent_1_Chest"), ("05_parent_1_Chest", "05_parent_2_Hips"), ("05_parent_2_Hips", "05_parent_0_World")):
    jumps["%s -> %s" % (x[10:], y[10:])] = {n: round(d(S[x]["bones"][n]["head"], S[y]["bones"][n]["head"]), 3)
                                           for n in ("ik_hand.L", "DEF-hand.L", "DEF-forearm.L")}
out["raw_parent_switch_jumps_mm"] = jumps
json.dump(out, open(sys.argv[3], "w"), indent=1)
print("T2 compare: max bone diff %.6f mm, max vertex diff %.6f mm, max matrix element diff %.3e" %
      (out["overall_max_bone_mm"], out["overall_max_vertex_mm"], out["overall_max_matrix_element"]))
for k, v in out["states"].items():
    print(" ", k, v)
print(json.dumps(jumps))
