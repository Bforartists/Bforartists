"""Claim 6: is there a measurable definition of the body control that is right on all nine rigs?
Uses the saved translation responses (loc nudges). Joint bones come from truth.py's deform bones (scoring mode A: the skeleton is given).
D0  published rule (union over states >= 0.9 of best, then fewest rig bones dragged)
D1  core-carrier: a control whose translation (one state, any axis) moves the heads of hips, spine1-3, neck, head and both thighs by 0.8..1.25 of the nudge;
    among those the fewest rig bones dragged (n_all). Variants: state 0 only / any state.
D1t D1 plus twin climb: while the pose parent of the pick is also a carrier with the same moved deform set and drags at most 2 % more rig bones, take the parent.
D2  lowest common pose ancestor of the truth FK controls of thigh_L, thigh_R and spine1 (hierarchy only)."""
import sys, json, numpy as np
sys.path.insert(0, "."); import rv
CORE = ["hips", "spine1", "spine2", "spine3", "neck", "head", "thigh_L", "thigh_R"]
TRUTH_TWIN = {"rain": "MSTR-Pelvis_Parent"}
def run(tag, key, states=None, twin=False):
    d, arr = rv.load(tag, key); meta = d["meta"]; names = [x["name"] for x in meta["deform"]]; truth, body = rv.truth_rows(key)
    idx = []
    for j in CORE:
        tb, _ = rv.S.map_truth_bone(meta, truth[j]["bone"])
        if tb in names and names.index(tb) not in idx: idx.append(names.index(tb))
    delta = None; ok = {}
    for i, r in enumerate(meta["responses"]):
        if r["kind"] != "loc" or (states is not None and r["state"] not in states): continue
        dl = r["step"] * meta["rig_scale"]; disp = np.linalg.norm(arr["dpos"][i], axis=1) / dl
        if np.all((disp[idx] > 0.8) & (disp[idx] < 1.25)):
            mv = frozenset(np.where(disp > 0.05)[0].tolist())
            e = ok.setdefault(r["ctrl"], dict(nall=r.get("n_all_moved", 0), sets=set()))
            e["nall"] = min(e["nall"], r.get("n_all_moved", 0)); e["sets"].add(mv)
    if not ok: return None, ok
    pick = min(ok, key=lambda c: ok[c]["nall"])
    if twin:
        par = {b["name"]: b["parent"] for b in meta["all_bones"]}
        # climb only to a pose parent that moves the same deform set and drags at most 2 % more rig bones (a nested twin, not a root)
        while par.get(pick) in ok and (ok[par[pick]]["sets"] & ok[pick]["sets"]) and ok[par[pick]]["nall"] - ok[pick]["nall"] <= 0.02 * ok[pick]["nall"]: pick = par[pick]
    return pick, ok
def lca(key, tag):
    d, _ = rv.load(tag, key); meta = d["meta"]; par = {b["name"]: b["parent"] for b in meta["all_bones"]}; truth, _ = rv.truth_rows(key)
    def chain(n):
        out = []
        while n: out.append(n); n = par.get(n)
        return out
    cs = [truth[j]["ctrl"] for j in ("thigh_L", "thigh_R", "spine1") if truth[j]["ctrl"]]
    if key == "rain": cs = ["FK-Thigh_Parent.L", "FK-Thigh_Parent.R", "FK-Spine"]
    chs = [chain(c) for c in cs]
    for n in chs[0]:
        if all(n in c for c in chs[1:]): return n, cs
    return None, cs
lines = []
hdr = "%-8s %-22s | %-20s | %-26s %-26s %-26s | %s"
lines.append(hdr % ("rig", "truth body", "D0 published", "D1 state0", "D1 any state", "D1t any state + twin climb", "D2 LCA(thighs, spine1)"))
tot = {k: 0 for k in ("D0", "D1s0", "D1any", "D1t", "D2")}
for t, k in rv.RIGS:
    d, _ = rv.load(t, k); truth, body = rv.truth_rows(k); tb = body[0]; tbt = TRUTH_TWIN.get(k, tb)
    d0 = d["analysis"]["body_ranking"][0]["ctrl"]
    p1, ok1 = run(t, k, states={0}); p2, ok2 = run(t, k); p3, _ = run(t, k, twin=True); p4, cs = lca(k, t)
    def mark(p, key_):
        good = p in (tb, tbt); tot[key_] += int(good); return "%s%s" % (p, "" if good else " X")
    lines.append(hdr % (k, tb + ("/" + tbt if tbt != tb else ""), mark(d0, "D0"), mark(p1, "D1s0") + " (%d)" % len(ok1), mark(p2, "D1any") + " (%d)" % len(ok2), mark(p3, "D1t"), mark(p4, "D2")))
lines.append("right of 9 (truth or, on Rain, its visible twin): %s" % tot)
lines.append("(n) = number of controls that satisfy D1")
# detail for the rigs where D1 fails
for t, k in rv.RIGS:
    p, ok = run(t, k)
    lines.append("%s D1 carriers by n_all: %s" % (k, sorted(((v["nall"], c) for c, v in ok.items()))[:6]))
open(rv.OUT + "c6_body.txt", "w").write("\n".join(lines)); print("\n".join(lines))
