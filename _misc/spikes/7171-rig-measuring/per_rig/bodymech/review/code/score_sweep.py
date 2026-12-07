"""score every sweep run (A strict), list joints that differ from base, and limb bend angles in the measured pose (from H0)."""
import sys, os, json, glob, numpy as np
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import score as S
tag = sys.argv[1] if len(sys.argv) > 1 else "sw"
def bend(H, names, a, b, c):
    i, j, k = names.index(a), names.index(b), names.index(c); u = H[j] - H[i]; v = H[k] - H[j]
    return round(float(np.degrees(np.arccos(np.clip(u @ v / np.linalg.norm(u) / np.linalg.norm(v), -1, 1)))), 1)
out = {}
for k in ("bm_jack", "bm_jill"):
    files = sorted(glob.glob(S.R + "%s_*_%s.json" % (tag, k)))
    base = None; out[k] = {}
    for f in files:
        name = os.path.basename(f)[len(tag) + 1:-len("_" + k + ".json")]
        if name.endswith("summary"): continue
        sc = S.score_rig("%s_%s" % (tag, name), k)
        d = json.load(open(f)); a = np.load(f.replace(".json", "_resp.npz")); names = [x["name"] for x in d["meta"]["deform"]]; H = a["H0"]
        bends = dict(elbowL=bend(H, names, "DEF-upper_arm.L", "DEF-forearm.L", "DEF-hand.L"), kneeL=bend(H, names, "DEF-thigh.L", "DEF-shin.L", "DEF-foot.L"))
        ik = sorted({(i["ctrl"], i["state"]) for i in d["analysis"]["ik_candidates"] if i["kind"] == "ik_end"})
        pole = sorted({(i["ctrl"], i["state"]) for i in d["analysis"]["ik_candidates"] if i["kind"] == "pole"})
        row = dict(A=sc["A"], misses={r["joint"]: r["measured_ctrl"] for r in sc["rows"] if not r["A"]}, body=sc["body_measured"], bends=bends, ik_end=ik, pole=pole)
        out[k][name] = row
    b = out[k].get("base")
    for name, row in out[k].items():
        extra = sorted(set(row["misses"]) - set(b["misses"])); fixed = sorted(set(b["misses"]) - set(row["misses"]))
        ikd = sorted({c for c, s in row["ik_end"]} ^ {c for c, s in b["ik_end"]})
        print("%-8s %-12s A=%2d body=%-6s newMiss=%s fixed=%s bends=%s IKend-diff-vs-base=%s" % (k, name, row["A"], row["body"], [(j, row["misses"][j]) for j in extra], fixed, row["bends"], ikd))
json.dump(out, open(S.R + "score_%s.json" % tag, "w"), indent=1)
