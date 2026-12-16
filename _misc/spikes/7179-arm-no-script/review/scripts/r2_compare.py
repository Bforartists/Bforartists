"""Review R2 compare (plain Python): largest difference per state between two R2 dumps; and how far states move from rest."""
import json, sys, math
a, b = (json.load(open(f)) for f in sys.argv[1:3])
out = {"a": a["program"], "b": b["program"], "states": {}}
dist = lambda u, v: math.dist(u, v) * 1000
rest = a["states"]["r00_rest"]
for k in a["states"]:
    A, B = a["states"][k], b["states"][k]
    bones = max(max(dist(A["bones"][n]["head"], B["bones"][n]["head"]), dist(A["bones"][n]["tail"], B["bones"][n]["tail"])) for n in A["bones"])
    mel = max(abs(x - y) for n in A["bones"] for ra, rb in zip(A["bones"][n]["m"], B["bones"][n]["m"]) for x, y in zip(ra, rb))
    verts = max(dist(u, v) for u, v in zip(A["verts"], B["verts"]))
    moved = max(dist(u, v) for u, v in zip(A["verts"], rest["verts"]))
    hand = dist(A["bones"]["DEF-hand.L"]["head"], rest["bones"]["DEF-hand.L"]["head"])
    out["states"][k] = {"bones_mm": bones, "matrix_element": mel, "verts_mm": verts, "verts_moved_from_rest_mm": round(moved, 2),
                        "def_hand_moved_from_rest_mm": round(hand, 2), "weights_eval": A["weights_eval"], "weights_eval_b": B["weights_eval"]}
json.dump(out, open(sys.argv[3], "w"), indent=1)
for k, v in out["states"].items():
    print(k, "bones %.6f mm, verts %.6f mm, matrix %.2e, moved %.1f mm, hand %.1f mm, w %s / %s" % (v["bones_mm"], v["verts_mm"], v["matrix_element"], v["verts_moved_from_rest_mm"], v["def_hand_moved_from_rest_mm"], [round(x, 3) for x in v["weights_eval"]], [round(x, 3) for x in v["weights_eval_b"]]))
