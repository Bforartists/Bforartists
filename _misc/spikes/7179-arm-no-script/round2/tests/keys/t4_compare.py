# Compares the two dumps of t4_dump.py (plain python, no Blender).
import json, math
res = {}
for name in ("ikfk_anim", "parent_anim"):
    a, b = (json.load(open("tmp/%s_%s.json" % (name, p))) for p in ("bfa", "blender"))
    mm = mat = 0.0
    for f, bones in a["frames"].items():
        for bone, m in bones.items():
            n = b["frames"][f][bone]
            mm = max(mm, math.dist([m[i][3] for i in range(3)], [n[i][3] for i in range(3)]) * 1000, math.dist(m[4], n[4]) * 1000)
            mat = max(mat, max(abs(m[i][j] - n[i][j]) for i in range(3) for j in range(4)))
    res[name] = {"frames": len(a["frames"]), "max_head_tail_mm": mm, "max_matrix_element": mat, "keys": [a["keys"], b["keys"]],
                 "versions": [a["version"], b["version"]], "autoexec_fail": [a["autoexec_fail"], b["autoexec_fail"]],
                 "operators_present": [a["operators_present"], b["operators_present"]], "texts": [a["texts"], b["texts"]]}
json.dump(res, open("results/t4_plain_blender.json", "w"), indent=1)
print(json.dumps(res, indent=1))
