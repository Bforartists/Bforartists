"""Claim 3: Stretch To lever on the Rain spine. Predicted share from rest geometry (control pivot, bone head, Stretch To target, full 3D, per measured world axis)
against the measured rotation ratio in the saved response data (state 0, each rotation channel)."""
import json, numpy as np, sys
sys.path.insert(0, "."); import rv
d, arr = rv.load("heldF", "rain"); meta = d["meta"]
P1 = json.load(open(rv.OUT + "p1_cloudrig_meta.json"))
ab = {b["name"]: b for b in meta["all_bones"]}; names = [x["name"] for x in meta["deform"]]
lines = []
for b in ("DEF-Spine1", "DEF-Spine2", "DEF-Spine3"):
    lines.append("%s constraints (live): %s" % (b, P1["bones"][b]["cons"]))
pairs = [("FK-Spine", "DEF-Spine1"), ("FK-RibCage", "DEF-Spine2"), ("FK-Chest", "DEF-Spine3")]
tgt = {}
for b in ("DEF-Spine1", "DEF-Spine2", "DEF-Spine3"):
    st = [c for c in P1["bones"][b]["cons"] if c[0] == "STRETCH_TO"]; tgt[b] = st[0][2] if st else None
for c, b in pairs:
    h = np.array(ab[b]["head"]); t = np.array(ab[tgt[b]]["head"]); p = np.array(ab[c]["head"]); v = t - h
    lines.append("%s -> %s: bone head z=%.3f tail z=%.3f, control head z=%.3f, Stretch To target %s z=%.3f; dist(target, bone tail)=%.4f" % (c, b, h[2], ab[b]["tail"][2], p[2], tgt[b], t[2], np.linalg.norm(t - np.array(ab[b]["tail"]))))
    for i, r in enumerate(meta["responses"]):
        if r["ctrl"] != c or r["state"] != 0 or r["kind"] != "rot": continue
        w = np.array(r["world_axis"]); dt = np.cross(w, t - p)           # target velocity per radian
        perp = dt - np.dot(dt, v) / np.dot(v, v) * v
        pred = np.linalg.norm(perp) / np.linalg.norm(v)
        meas = np.linalg.norm(arr["rot"][i][names.index(b)]) / r["step"]
        above = {n: round(float(np.linalg.norm(arr["rot"][i][names.index(n)]) / r["step"]), 3) for n in ("DEF-Spine1", "DEF-Spine2", "DEF-Spine3", "DEF-Neck") if n in names}
        lines.append("   channel %d world_axis %s: predicted %.3f measured %.3f   all spine ratios %s" % (r["axis"], np.round(w, 2).tolist(), pred, meas, above))
open(rv.OUT + "c3_spine.txt", "w").write("\n".join(lines)); print("\n".join(lines))
