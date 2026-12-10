"""Compare v3 and 4.1 rows of cases.py (plain python, outside Bforartists). usage: analyse.py <out dir> <map> [tag41 tag3]"""
import json, sys, os, collections
import numpy as np
OUT, MAP = sys.argv[1], sys.argv[2]
T41 = sys.argv[3] if len(sys.argv) > 3 else "c_v41_" + MAP
T3 = sys.argv[4] if len(sys.argv) > 4 else "c_v3_" + MAP
a41 = json.load(open(os.path.join(OUT, T41, "rows.json")))["rows"]; a3 = json.load(open(os.path.join(OUT, T3, "rows.json")))["rows"]
m41 = np.load(os.path.join(OUT, T41, "meshes.npz")); m3 = np.load(os.path.join(OUT, T3, "meshes.npz"))
key = lambda r: (r["start"], r["role"], str(r["size"]), r["frame"])
d3 = {key(r): r for r in a3}; d41 = {key(r): r for r in a41}
err = [r for r in a41 + a3 if "error" in r]
lines = []
P = lambda *x: lines.append(" ".join(str(v) for v in x))
P("map", MAP, "rows 4.1", len(a41), "v3", len(a3), "errors", len(err), [(e["start"], e["role"], e["error"][:80]) for e in err][:5])
fields = ["miss_mm", "pins_mm", "fk_loc_change_mm", "body_turn_deg", "unwritten_change", "written_scale_change", "vs_hand_mesh", "vs_hand_legs", "vs_hand_body_deg", "vs_before_mesh", "spin_after_deg", "keys_added"]
groups = collections.OrderedDict()
for r in a41: groups.setdefault(r["group"], []).append(r)
summary = {}
for g, rr in groups.items():
    s = {}
    for f in fields:
        v41 = [r[f] for r in rr if r.get(f) is not None and "error" not in r]
        v3 = [d3[key(r)][f] for r in rr if key(r) in d3 and d3[key(r)].get(f) is not None]
        if v41: s[f] = (round(max(v3), 3) if v3 else None, round(max(v41), 3))
    summary[g] = dict(n=len(rr), **s)
    P("GROUP", g, "n", len(rr), " ".join("%s v3/4.1 %s" % (k, v) for k, v in s.items()))
# worse in 4.1 by more than 0.5 mm (miss, pins; and the keyed other-frame damage against the hand key)
worse = []; better = []
for k, r in d41.items():
    if k not in d3 or "error" in r: continue
    q = d3[k]
    for f in ("miss_mm", "pins_mm", "vs_hand_mesh", "vs_hand_legs"):
        if r.get(f) is None or q.get(f) is None: continue
        if r[f] > q[f] + 0.5: worse.append((f, k, round(q[f], 3), round(r[f], 3)))
        if r[f] < q[f] - 0.5: better.append((f, k, round(q[f], 3), round(r[f], 3)))
P("WORSE in 4.1 (>0.5 mm):", len(worse))
for w in sorted(worse, key=lambda x: -(x[3] - x[2])): P("  ", w)
P("BETTER in 4.1 (>0.5 mm):", len(better))
# clean starts: final mesh at the drag frame, v3 against 4.1
clean = [k for k in d41 if d41[k]["group"] == "clean"]
dm = []
for k in clean:
    kk = "%s|%s|%s|%d" % k
    if kk in m41.files and kk in m3.files: dm.append((float(np.linalg.norm(m41[kk] - m3[kk], axis=1).max() * 1e3), k))
dm.sort(reverse=True)
P("CLEAN final mesh 4.1 vs v3: max %.4f mm median %.4f mm over %d drags; worst %s" % (dm[0][0], float(np.median([x[0] for x in dm])), len(dm), dm[0][1]))
P("CLEAN rows: miss/pins difference max", max(abs(d41[k]["miss_mm"] - d3[k]["miss_mm"]) for k in clean if k in d3), max(abs(d41[k]["pins_mm"] - d3[k]["pins_mm"]) for k in clean if k in d3))
# all final meshes
alld = []
for k in d41:
    kk = "%s|%s|%s|%d" % k
    if kk in m41.files and kk in m3.files: alld.append((float(np.linalg.norm(m41[kk] - m3[kk], axis=1).max() * 1e3), k))
alld.sort(reverse=True)
P("ALL final mesh 4.1 vs v3 (top 8):", [(round(a, 2), b) for a, b in alld[:8]])
open(os.path.join(OUT, "cmp_%s.txt" % MAP if len(sys.argv) <= 3 else "cmp_%s_%s.txt" % (T41, T3)), "w").write("\n".join(lines))
json.dump(dict(summary=summary, worse=worse, better_n=len(better), clean_mesh=dm[:20]), open(os.path.join(OUT, "cmp_%s.json" % (MAP if len(sys.argv) <= 3 else T41 + "_" + T3)), "w"), indent=1)
print("\n".join(lines))
