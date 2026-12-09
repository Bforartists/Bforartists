"""Reviewer's own offline re-analysis of the saved response data (independent re-implementation, not a copy of measure_r.py).

load(key)            -> saved result JSON + response arrays (shared results folder, read only)
entries(key)         -> per deform bone, per (control, state): channel entries with absolute AND parent-relative numbers
summaries(key, ...)  -> per deform bone: one summary per (control, state) with every ranking feature
pick(key, rule)      -> per deform bone: chosen control (or None)
score(key, picks, truth) -> A strict per joint

Everything is written only below per_rig/rigify/review/.
"""
import json, math, os, numpy as np

SH = "D:/bfa_spikes_work/7171-measure/results/"
REV = "D:/bfa_spikes_work/7171-measure/per_rig/rigify/review/"
TAGS = dict(sky="devF", rigify="devF", mixamo="devF", cartoon="heldF", bm_jack="heldF", bm_jill="heldF", mrb="heldF", doll="heldF", rain="heldF")
V2TAGS = dict(sky="devV2", rigify="devV2", mixamo="devV2", cartoon="heldV2", bm_jack="heldV2", bm_jill="heldV2", mrb="heldV2", doll="heldV2", rain="heldV2")
KEYS = list(TAGS)
JOINTS = ["hips", "spine1", "spine2", "spine3", "neck", "head"] + [j + "_" + s for s in "LR" for j in ("clav", "uarm", "farm", "hand", "thigh", "shin", "foot", "toe")]
V0 = "ik,carry,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio"
V1 = "shape,ik,carry,pivot,dof,mixed,nmoved,nall,depth,state,pivotv,ratio"

_cache = {}
def load(key):
    if key not in _cache:
        tag = TAGS[key]
        d = json.load(open(SH + "%s_%s.json" % (tag, key)))
        arr = dict(np.load(SH + "%s_%s_resp.npz" % (tag, key)))
        _cache[key] = (d, arr)
    return _cache[key]

def _subtree(dparent):
    n = len(dparent); ch = [[] for _ in range(n)]
    for i, p in enumerate(dparent):
        if p >= 0: ch[p].append(i)
    sub = []
    for i in range(n):
        s = [i]; st = list(ch[i])
        while st:
            c = st.pop(); s.append(c); st.extend(ch[c])
        sub.append(np.array(sorted(s)))
    return sub

_ent = {}
def entries(key, twin=0.01):
    """per bone index: ordered dict (ctrl,state) -> list of channel entries. Each entry has abs and rel numbers.
    par = parent for the 'turns the parent' test: nearest tracked deform ancestor whose head is not within twin*height of the bone's head.
    rel = relative to the plain tracked deform parent (as the MrBHead agent defined it)."""
    ck = (key, twin)
    if ck in _ent: return _ent[ck]
    d, arr = load(key); meta = d["meta"]
    D = meta["deform"]; nd = len(D); dpar = np.array([x["parent"] for x in D]); H = meta["height"]
    Hd = np.array([x["head"] for x in D])
    sub = _subtree(list(dpar))
    par2 = []
    for i in range(nd):
        p = dpar[i]
        while p >= 0 and np.linalg.norm(Hd[p] - Hd[i]) < twin * H: p = dpar[p]
        par2.append(p)
    par2 = np.array(par2)
    R_ = meta["responses"]; ROT = arr["rot"]; DP = arr["dpos"]; eps_r, eps_t = meta["eps_r"], meta["eps_t"]
    ctrl_info = {c["name"]: c for c in meta["controls"]}
    by = {}
    for ri, r in enumerate(R_):
        if r["kind"] == "rot": by.setdefault((r["ctrl"], r["state"]), []).append(ri)
    out = [dict() for _ in range(nd)]
    has = dpar >= 0; pidx = np.where(has, dpar, 0)
    for (cn, st), ris in by.items():
        nunl = sum(1 for k in range(3) if ctrl_info[cn]["rot"][k]) if cn in ctrl_info else len(ris)
        Hs = arr["H0"] if st == 0 else arr.get("H0_state%d" % st, arr["H0"])
        Hs = Hs.astype(np.float64)
        for ri in ris:
            r = R_[ri]
            rot = ROT[ri].astype(np.float64); dp = DP[ri].astype(np.float64)
            ang = np.linalg.norm(rot, axis=1); disp = np.linalg.norm(dp, axis=1)
            moved = (ang > eps_r) | (disp > eps_t); nmov = int(moved.sum())
            if nmov == 0: continue
            step = r["step"]; thr = max(0.2 * step, eps_r * 5); wa = np.array(r["world_axis"])
            rrot = np.where(has[:, None], rot - rot[pidx], rot)
            rdp = np.where(has[:, None], dp - dp[pidx] - np.cross(rot[pidx], Hs - Hs[pidx]), dp)
            angr = np.linalg.norm(rrot, axis=1)
            for b in np.where((ang > thr) | (angr > thr))[0]:
                S = sub[b]; kids = S[S != b]
                e = dict(ctrl=cn, state=st, ch=r["axis"], step=step, nmoved=nmov, n_all=int(r.get("n_all_moved", 0)), n_unlocked=nunl, ri=ri, n_kids=int(len(kids)))
                inS = np.zeros(nd, bool); inS[S] = True; e["n_out"] = int((moved & ~inS).sum())
                p = par2[b]; e["par_ratio"] = float(ang[p] / step) if p >= 0 else 0.0
                p0 = dpar[b]; e["par0_ratio"] = float(ang[p0] / step) if p0 >= 0 else 0.0
                if ang[b] > thr:
                    av = rot[b] / ang[b]
                    e["abs"] = dict(ratio=float(ang[b] / step), pivot=float(np.linalg.norm(dp[b]) / (2 * math.sin(min(ang[b], 3.0) / 2))), axis_dot=float(av @ wa))
                    if len(kids):
                        e["rigid_frac"] = float((np.linalg.norm(rot[kids] - rot[b], axis=1) < 0.25 * step).mean())
                        e["c2"] = float(((rot[kids] @ av) >= 0.5 * ang[b]).mean())
                    else: e["rigid_frac"] = 1.0; e["c2"] = 1.0
                else: e["abs"] = None; e["rigid_frac"] = 1.0; e["c2"] = 1.0
                if angr[b] > thr:
                    rv = rrot[b] / angr[b]
                    e["rel"] = dict(ratio=float(angr[b] / step), pivot=float(np.linalg.norm(rdp[b]) / (2 * math.sin(min(angr[b], 3.0) / 2))), axis_dot=float(rv @ wa))
                    if e["abs"] is None:      # MrBHead code computes rigid_frac / c2 from the absolute rotation even when only the relative one is above threshold
                        if len(kids):
                            nb = rot[b] / max(ang[b], 1e-12)
                            e["rigid_frac"] = float((np.linalg.norm(rot[kids] - rot[b], axis=1) < 0.25 * step).mean())
                            e["c2"] = float(((rot[kids] @ nb) >= 0.5 * ang[b]).mean())
                else: e["rel"] = None
                out[b].setdefault((cn, st), []).append(e)
    _ent[ck] = (out, par2)
    return _ent[ck]

def bdepth_fn(meta):
    allb = {b["name"]: b for b in meta["all_bones"]}; memo = {}
    def f(n):
        if n in memo: return memo[n]
        dd = 0; p = allb[n]["parent"]
        while p: dd += 1; p = allb[p]["parent"]
        memo[n] = dd; return dd
    return f

def ik_sets(d):
    a = d["analysis"]
    ikc = {(i["ctrl"], i["state"]) for i in a["ik_candidates"] if i["kind"] == "ik_end"}
    drv = {}
    for i in a["ik_candidates"]:
        if i["kind"] == "ik_end": drv.setdefault(i["state"], set()).update([i["end"]] + i["chain"] + i["rotated"])
    return ikc, drv

def summaries(key, mode="abs", band=(0.8, 1.25), rel_band=(0.4, 2.5), pivot_ok=0.08, axis_min=0.9, twin=0.01):
    """mode 'abs' = frozen test; 'or_rel' = MrBHead agent's test (absolute, or parent-relative in rel_band)"""
    d, arr = load(key); meta = d["meta"]; H = meta["height"]
    out, par2 = entries(key, twin)
    ci = {c["name"]: c for c in meta["controls"]}
    ikc, drv = ik_sets(d); bd = bdepth_fn(meta)
    names = [x["name"] for x in meta["deform"]]
    res = []
    def good(x, bnd): return x is not None and bnd[0] <= x["ratio"] <= bnd[1] and x["pivot"] <= pivot_ok * H and x["axis_dot"] >= axis_min
    for b, g in enumerate(out):
        L = []
        for (cn, st), es in g.items():
            gl = []
            for e in es:
                if mode == "abs":
                    if good(e["abs"], band): gl.append((e, e["abs"]))
                else:
                    # replicate MrBHead's choice: abs entry if it is good or there is no rel entry; else rel if good
                    if e["abs"] is not None and (good(e["abs"], band) or e["rel"] is None):
                        if good(e["abs"], band): gl.append((e, e["abs"]))
                    elif e["rel"] is not None and good(e["rel"], rel_band): gl.append((e, e["rel"]))
            if not gl: continue
            c = ci.get(cn, {})
            s = dict(ctrl=cn, state=st, n_unlocked=gl[0][0]["n_unlocked"], n_kids=gl[0][0]["n_kids"],
                     ratio=float(np.median([x["ratio"] for e, x in gl])), pivot=float(np.median([x["pivot"] for e, x in gl])),
                     rigid_frac=float(np.median([e["rigid_frac"] for e, x in gl])), nmoved=int(np.median([e["nmoved"] for e, x in gl])),
                     n_all=int(np.median([e["n_all"] for e, x in gl])), channels=sorted(e["ch"] for e, x in gl),
                     par_ratio=float(np.max([e["par_ratio"] for e, x in gl])), par_ratio_med=float(np.median([e["par_ratio"] for e, x in gl])),
                     par0_ratio=float(np.max([e["par0_ratio"] for e, x in gl])),
                     c2=float(np.median([e["c2"] for e, x in gl])), n_out=int(np.median([e["n_out"] for e, x in gl])),
                     shape=bool(c.get("custom_shape")), visible=bool(c.get("visible_collections")) and not c.get("hide"), deform=bool(c.get("deform")))
            s["carries"] = (s["n_kids"] == 0) or (s["rigid_frac"] >= 0.5)
            s["mixed"] = len(gl) < min(s["n_unlocked"], 3)
            s["f"] = dict(ik=(1 if (cn, st) in ikc else 0) + (1 if names[b] in drv.get(st, ()) else 0),
                          carry=0 if s["carries"] else 1, pivot=0 if s["pivot"] <= 0.01 * H else 1, dof=-len(s["channels"]), mixed=1 if s["mixed"] else 0,
                          nmoved=s["nmoved"], nall=s["n_all"], shape=0 if s["shape"] else 1, depth=-bd(cn), state=st, pivotv=s["pivot"], ratio=abs(s["ratio"] - 1),
                          present=0 if (s["shape"] or s["visible"]) else 1, carry2=0 if (s["c2"] >= 0.5 or s["n_kids"] == 0) else 1)
            L.append(s)
        res.append(L)
    return res, names, par2

def rank(L, order, par_t=None, helper_ax=None, exclusive=False, par_key="par_ratio", par_pos=0):
    """order: comma list of feature names. par_t: parent threshold (None = no parent key). helper_ax: drop non-carrying controls with fewer free axes.
    par_pos: index in the order where the parent key is inserted (0 = first)."""
    q = list(L)
    if helper_ax is not None:
        q = [s for s in q if not ((not s["carries"]) and s["n_unlocked"] < helper_ax)]
    O = order.split(",")
    def k(s):
        f = [s["f"][o] for o in O]
        if par_t is not None: f.insert(par_pos, 1 if s[par_key] > par_t else 0)
        return tuple(f)
    q.sort(key=k)
    if exclusive and par_t is not None and q and q[0][par_key] > par_t: return None, q
    return (q[0] if q else None), q

# ------------------------------------------------------------------ truth and scoring
T7175 = "D:/bfa_spikes_work/7175-settings/tmp/"
TFILES = dict(sky="skel_sky_after.json", rigify="skel_rigify_after.json", mixamo="skel_mixamo_after.json", rain="skel_rain_after.json", cartoon="skel_cartoon_after.json",
              mrb="skel_mrb_after.json", doll="skel_doll_after.json", bm_jack="skel_bm_jack_after.json", bm_jill="skel_bm_jill_after.json")
def truth_orig(key):
    t = json.load(open(T7175 + TFILES[key])); out = {}
    for n, o, c in zip(t["names"], t["org"], t["ctrl"]):
        if n in JOINTS: out[n] = dict(bone=o, ctrl=c)
    return out

def map_truth_bone(meta, tb):
    """same mapping as the shared score.py (checked line by line): exact deform bone, else ORG-x -> DEF-x, else same head and tail, else extra"""
    extra = set(meta.get("extra_tracked", [])); D = [x for x in meta["deform"] if x["name"] not in extra]
    names = [x["name"] for x in D]; H = meta["height"]
    if tb in names: return tb
    if tb.startswith("ORG-") and ("DEF-" + tb[4:]) in names: return "DEF-" + tb[4:]
    allb = {b["name"]: b for b in meta["all_bones"]}
    if tb not in allb: return None
    h = np.array(allb[tb]["head"]); t = np.array(allb[tb]["tail"]); ln = np.linalg.norm(t - h); best = None
    for x in D:
        dh = np.linalg.norm(np.array(x["head"]) - h); dt = np.linalg.norm(np.array(x["tail"]) - t)
        if dh < 0.02 * H and dt < max(0.01 * H, 0.3 * ln) and (best is None or dh + dt < best[0]): best = (dh + dt, x["name"])
    if best: return best[1]
    if tb in extra: return tb
    return None

def score(key, picks, truth, bone_override=None):
    """picks: dict deform bone name -> ctrl or None. truth: joint -> dict(bone, ctrl) where ctrl may be a set of accepted answers.
    bone_override: joint -> tracked bone name (score on a different bone, e.g. ORG)"""
    d, arr = load(key); meta = d["meta"]
    A = 0; rows = []; seen = []
    for j in JOINTS:
        t = truth[j]; tb = (bone_override or {}).get(j) or map_truth_bone(meta, t["bone"])
        virtual = tb in seen; seen.append(tb)
        mc = None if virtual else picks.get(tb)
        tc = t["ctrl"]; acc = tc if isinstance(tc, (set, frozenset)) else {tc}
        ok = mc in acc
        A += ok; rows.append((j, tb, sorted(map(str, acc)), mc, ok, virtual))
    return A, rows
