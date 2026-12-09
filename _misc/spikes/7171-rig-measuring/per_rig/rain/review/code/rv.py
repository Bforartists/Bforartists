"""Reviewer's own offline harness (independent of the investigator's rank.py / lab.py).
Re-implements the FK candidate summary of measure_v2.analyse (same thresholds) but keeps every feature per (control, state),
adds `gate` and `vis`, and scores A strict against truth.py, optionally with a truth override."""
import sys, os, json, math, types, numpy as np
for n in ("bpy", "mathutils"):
    m = types.ModuleType(n); sys.modules[n] = m
sys.modules["mathutils"].Matrix = sys.modules["mathutils"].Quaternion = sys.modules["mathutils"].Euler = sys.modules["mathutils"].Vector = object
sys.path.insert(0, "D:/bfa_spikes_work/7171-measure/code")
import measure_v2 as M2, score as S, truth as TR
R = "D:/bfa_spikes_work/7171-measure/results/"
OUT = "D:/bfa_spikes_work/7171-measure/per_rig/rain/review/out/"
RIGS = [("devF", "mixamo"), ("devF", "rigify"), ("devF", "sky"), ("heldF", "bm_jack"), ("heldF", "bm_jill"), ("heldF", "cartoon"), ("heldF", "doll"), ("heldF", "mrb"), ("heldF", "rain")]
ORD_V2 = "shape,ik,carry,pivot,dof,mixed,nmoved,nall,depth,state,pivotv,ratio"      # published v2 default of measure_v2.analyse
ORD_V0 = "ik,carry,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio"      # frozen
VARS = {"V0 frozen": ORD_V0, "V1 shape first (published v2)": ORD_V2,
        "V2 shape first, dof after nmoved": "shape,ik,carry,pivot,mixed,nmoved,nall,dof,depth,state,pivotv,ratio",
        "V3 shape first, no dof": "shape,ik,carry,pivot,mixed,nmoved,nall,depth,state,pivotv,ratio",
        "V4 no dof, shape late": "ik,carry,pivot,mixed,nmoved,nall,shape,depth,state,pivotv,ratio",
        "V5 shape, ik, nmoved, nall": "shape,ik,nmoved,nall,carry,pivot,dof,depth,state,pivotv,ratio"}
_C = {}
def load(tag, key):
    if (tag, key) not in _C:
        d = json.load(open(R + "%s_%s.json" % (tag, key))); arr = dict(np.load(R + "%s_%s_resp.npz" % (tag, key)))
        _C[(tag, key)] = (d, arr)
    return _C[(tag, key)]

_T = {}
def table(tag, key):
    """per deform bone: list of qualifying (control, state) summaries with raw features"""
    if (tag, key) in _T: return _T[(tag, key)]
    d, arr = load(tag, key); meta = d["meta"]
    a = M2.analyse(meta, arr, list_cap=10 ** 6)        # only used for the ik candidates (same code as published)
    D = meta["deform"]; nd = len(D); names = [x["name"] for x in D]; sub, _ = M2._subtree([x["parent"] for x in D])
    H = meta["height"]; R_ = meta["responses"]; ROT = arr["rot"]; DP = arr["dpos"]; eps_r, eps_t = meta["eps_r"], meta["eps_t"]
    ci = {c["name"]: c for c in meta["controls"]}; allb = {b["name"]: b for b in meta["all_bones"]}
    def bdepth(n):
        k = 0; p = allb[n]["parent"]
        while p: k += 1; p = allb[p]["parent"]
        return k
    live = {}
    for r in R_:
        if r["moved"]: live.setdefault(r["ctrl"], set()).add(r["state"])
    has1 = any(r["state"] == 1 for r in R_)
    gated = {c: ((0 in s) != (1 in s)) for c, s in live.items()} if has1 else {}
    ik_ctrl = {(i["ctrl"], i["state"]) for i in a["ik_candidates"] if i["kind"] == "ik_end"}; ik_driven = {}
    for i in a["ik_candidates"]:
        if i["kind"] == "ik_end": ik_driven.setdefault(i["state"], set()).update([i["end"]] + i["chain"] + i["rotated"])
    cand = {i: [] for i in range(nd)}; bycs = {}
    for ri, r in enumerate(R_):
        if r["kind"] == "rot": bycs.setdefault((r["ctrl"], r["state"]), []).append(ri)
    for (cn, st), ris in bycs.items():
        nun = sum(1 for k in range(3) if ci[cn]["rot"][k]) if cn in ci else len(ris)
        for ri in ris:
            r = R_[ri]; rot = ROT[ri]; dp = DP[ri]; ang = np.linalg.norm(rot, axis=1); disp = np.linalg.norm(dp, axis=1)
            mv = (ang > eps_r) | (disp > eps_t); nmov = int(mv.sum())
            if nmov == 0: continue
            step = r["step"]
            for b in np.where(ang > max(0.2 * step, eps_r * 5))[0]:
                ratio = ang[b] / step; s2 = 2 * math.sin(min(ang[b], 3.0) / 2); piv = float(np.linalg.norm(dp[b]) / s2)
                Sb = sub[b]; kids = Sb[Sb != b]
                rf = float((np.linalg.norm(rot[kids] - rot[b], axis=1) < 0.25 * step).mean()) if len(kids) else 1.0
                av = rot[b] / max(ang[b], 1e-12)
                cand[b].append(dict(ctrl=cn, state=st, ch=r["axis"], adot=float(np.dot(av, np.array(r["world_axis"]))), n_all=int(r.get("n_all_moved", 0)), ratio=float(ratio), pivot=piv, rf=rf, nk=int(len(kids)), nmoved=nmov, nun=nun))
    out = {}
    for b in range(nd):
        g = {}
        for e in cand[b]: g.setdefault((e["ctrl"], e["state"]), []).append(e)
        L = []
        for (cn, st), es in g.items():
            good = [e for e in es if 0.8 <= e["ratio"] <= 1.25 and e["pivot"] <= 0.08 * H and e["adot"] >= 0.9]
            if not good: continue
            rigf = float(np.median([e["rf"] for e in good])); c = ci.get(cn, {})
            f = dict(ctrl=cn, state=st, nmoved=int(np.median([e["nmoved"] for e in good])), nall=int(np.median([e["n_all"] for e in good])),
                     pivotv=float(np.median([e["pivot"] for e in good])), ratio_v=float(np.median([e["ratio"] for e in good])), channels=sorted(e["ch"] for e in good))
            f.update(carry=0 if (good[0]["nk"] == 0 or rigf >= 0.5) else 1, pivot=0 if f["pivotv"] <= 0.01 * H else 1, dof=-len(good), mixed=1 if len(good) < min(good[0]["nun"], 3) else 0,
                     shape=0 if c.get("custom_shape") else 1, depth=-bdepth(cn), ratio=abs(f["ratio_v"] - 1),
                     ik=(1 if (cn, st) in ik_ctrl else 0) + (1 if names[b] in ik_driven.get(st, ()) else 0),
                     gate=0 if gated.get(cn) else 1, vis=0 if (c.get("visible_collections") and not c.get("hide")) else 1, deformctl=1 if c.get("deform") else 0)
            L.append(f)
        out[names[b]] = L
    _T[(tag, key)] = dict(meta=meta, fk=out, ana=a, gated=gated, live=live)
    return _T[(tag, key)]

def lex(order):
    ks = order.split(",")
    return lambda t, bone, L: min(L, key=lambda f: tuple(f[k] for k in ks))["ctrl"]

def truth_rows(key, override=None):
    t, body = TR.load(key)
    if override:
        t = {j: dict(v) for j, v in t.items()}
        for j, c in override.items(): t[j]["ctrl"] = c
    return t, body

def score(tag, key, ranker, override=None, accept=None):
    """A strict (score.py semantics). accept: optional dict joint -> set of extra controls counted as right."""
    T = table(tag, key); meta = T["meta"]; truth, body = truth_rows(key, override); seen = {}; A = 0; rows = []
    for j in TR.JOINTS:
        tb, how = S.map_truth_bone(meta, truth[j]["bone"]); virtual = tb in seen.values(); seen[j] = tb
        L = T["fk"].get(tb, []) if tb else []
        pick = ranker(T, tb, L) if (L and not virtual) else None
        tc = truth[j]["ctrl"]; ok = (pick == tc) or (accept is not None and pick in accept.get(j, set()))
        A += int(ok); rows.append(dict(joint=j, bone=tb, truth=tc, pick=pick, ok=ok, inq=tc in {f["ctrl"] for f in L}))
    return A, rows

if __name__ == "__main__":
    for vn, o in VARS.items():
        r = [score(t, k, lex(o))[0] for t, k in RIGS]
        print("%-34s" % vn, r, "dev", sum(r[:3]), "held", sum(r[3:]), "all", sum(r))
