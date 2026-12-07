"""Offline analysis of review/results/rv_sky.json (+npz) from live_states.py."""
import json, sys, os, types, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
for n in ("bpy", "mathutils"):
    m = types.ModuleType(n); sys.modules[n] = m
sys.modules["mathutils"].Matrix = sys.modules["mathutils"].Quaternion = sys.modules["mathutils"].Euler = sys.modules["mathutils"].Vector = object
import measure_frozen as MF, measure_x as MX, truth as TR, score as S
RV = "D:/bfa_spikes_work/7171-measure/per_rig/sky/review/"
d = json.load(open(RV + "results/rv_sky.json")); M = d["meta"]; Z = dict(np.load(RV + "results/rv_sky_resp.npz"))
fro = json.load(open("D:/bfa_spikes_work/7171-measure/results/devF_sky.json"))["meta"]; FZ = np.load("D:/bfa_spikes_work/7171-measure/results/devF_sky_resp.npz")
R_ = M["responses"]
# (a) reproduction of state 0 and 1 against the frozen run
def idx(recs, st): return {(r["ctrl"], r["kind"], r["axis"]): i for i, r in enumerate(recs) if r["state"] == st}
for st in (0, 1):
    a = idx(R_, st); b = idx(fro["responses"], st)
    common = set(a) & set(b)
    mx = max(float(np.abs(Z["rot"][a[k]] - FZ["rot"][b[k]]).max()) for k in common)
    print("state %d: responses here %d frozen %d common %d, max |rot diff| %.3g, moved flags equal %s" % (st, len(a), len(b), len(common), mx, all(R_[a[k]]["moved"] == fro["responses"][b[k]]["moved"] for k in common)))
def sub_meta(states):
    keep = [i for i, r in enumerate(R_) if r["state"] in states]
    m2 = dict(M); m2["responses"] = [R_[i] for i in keep]
    arr = {k: v for k, v in Z.items()}; arr["rot"] = Z["rot"][keep]; arr["dpos"] = Z["dpos"][keep]
    return m2, arr
t, body = TR.load("sky")
def per_joint(an, label):
    fk = an["fk"]; out = {}
    for j in TR.JOINTS:
        tb, how = S.map_truth_bone(M, t[j]["bone"]); f = fk.get(tb)
        b = f["best"] if f else None
        tq = [q for q in (f["qualifying"] if f else []) if q["ctrl"] == t[j]["ctrl"]]
        out[j] = dict(best=(b["ctrl"], b["state"], b["carries_children"]) if b else None, truth=t[j]["ctrl"], truth_q=[(q["state"], q["carries"], q["nmoved"]) for q in tq])
    return out
live = {}
for st in sorted({r["state"] for r in R_}):
    live[st] = {r["ctrl"] for r in R_ if r["state"] == st and r["moved"]}
print("\n(c) live controls per state vs state 0 (a control is live if any nudged channel moves a deform bone)")
for st in sorted(live):
    print("  state %2d %-60s live %d  newly live %s  newly dead %s" % (st, M["states_desc"][str(st)], len(live[st]), sorted(live[st] - live[0]), sorted(live[0] - live[st])))
print("\n(b) per joint, truth control in state 20 (IK_foot.L=0, IK_foot.R=0, everything else default) and in state 1 (all 14 flips)")
V0 = "ik,carry,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio"
for states, label in (([20], "only state 20"), ([1], "only state 1"), ([0], "only state 0"), ([0, 20], "states 0+20"), ([0, 1, 2, 3, 4, 5, 20, 21], "all live states")):
    m2, arr = sub_meta(states)
    an = MX.analyse(m2, arr, order=V0, list_cap=1000)
    pj = per_joint(an, label)
    ok = sum(1 for j in pj if pj[j]["best"] and pj[j]["best"][0] == pj[j]["truth"])
    tq = sum(1 for j in pj if any(c for s, c, n in pj[j]["truth_q"]))
    print("  %-18s A(best==truth) %2d/22, truth control qualifies AND carries %2d/22, body %s" % (label, ok, tq, an["body_ranking"][0]["ctrl"]))
    for j in pj:
        if not (pj[j]["best"] and pj[j]["best"][0] == pj[j]["truth"]) or not any(c for s, c, n in pj[j]["truth_q"]):
            print("      %-8s truth %-15s best %s truth entries %s" % (j, pj[j]["truth"], pj[j]["best"], pj[j]["truth_q"]))
    for kw, lab in ((dict(twin=True), "twin"), (dict(twin=True, anc_tie=True, body_anc=True), "twin+anc_tie+body_anc"), (dict(anc_tie=True, body_anc=True), "anc_tie+body_anc")):
        an2 = MX.analyse(m2, arr, order=V0, list_cap=1000, **kw); f = an2["fk"]["hips"]
        print("      [%s] hips best %s | first 5: %s | body %s" % (lab, (f["best"]["ctrl"], f["best"]["state"]) if f["best"] else None, [(q["ctrl"], q["state"], q["nmoved"], q["carries"]) for q in f["qualifying"][:5]], an2["body_ranking"][0]["ctrl"]))
m2, arr = sub_meta([20]); an = MX.analyse(m2, arr, order=V0, list_cap=1000)
print("\nhips bone, state 20, all qualifying:", [(q["ctrl"], q["nmoved"], q["carries"]) for q in an["fk"]["hips"]["qualifying"]])
# which deform bones turn with the hips bone when torso / hips are rotated in state 20
names = [x["name"] for x in M["deform"]]; ih = names.index("hips")
for c in ("torso", "torso_assistant", "hips", "master"):
    for i, r in enumerate(R_):
        if r["state"] == 20 and r["ctrl"] == c and r["kind"] == "rot" and r["axis"] == 0:
            rot = Z["rot"][i]; same = [names[k] for k in range(len(names)) if np.linalg.norm(rot[k] - rot[ih]) < 0.25 * r["step"] and np.linalg.norm(rot[k]) > 0.2 * r["step"]]
            print("  state 20 rotX %-16s turns with hips: %2d bones, incl. thighs %s, spine1 %s" % (c, len(same), all(x in same for x in ("DEF_thigh.L", "DEF_thigh.R")), "spine1" in same))
