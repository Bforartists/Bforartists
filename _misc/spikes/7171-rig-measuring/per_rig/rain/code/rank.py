"""offline re-ranking on top of the per-(control,state) qualifying summaries of every rig. No bone names are read by any rule."""
import sys, os, inspect, json, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lab, numpy as np
import measure_v3 as M3
src = inspect.getsource(M3.analyse)
src = src.replace('        q = [s for s in summ if s["qualifies"]]', '        q = [s for s in summ if s["qualifies"]]\n        DUMP[names[b]] = [dict(s) for s in q]')
GEO = False; GEOMODE = "both"
def table(tag, key):
    d, arr = lab.get(tag, key); meta = d["meta"]
    ns = dict(M3.__dict__); ns["DUMP"] = {}; exec(src, ns)
    a = ns["analyse"](meta, arr, list_cap=10**6, geo_tree=GEO, geo_mode=GEOMODE)
    return dict(meta=meta, dump=ns["DUMP"], ana=a, arr=arr)
_T = {}
def T(tag, key):
    if (tag, key) not in _T: _T[(tag, key)] = table(tag, key)
    return _T[(tag, key)]

def prep(tag, key):
    t = T(tag, key); meta = t["meta"]
    ci = {c["name"]: c for c in meta["controls"]}; ab = {b["name"]: b for b in meta["all_bones"]}
    def anc(n):   # pose-parent chain set
        s = []; p = ab[n]["parent"]
        while p: s.append(p); p = ab[p]["parent"]
        return s
    ancs = {n: anc(n) for n in ab}
    depth = {n: len(a) for n, a in ancs.items()}
    R_ = meta["responses"]; resp_live = {}
    for r in R_:
        if r["moved"]: resp_live.setdefault(r["ctrl"], set()).add(r["state"])
    has1 = any(r["state"] == 1 for r in R_)
    gated = {c: ((0 in s) != (1 in s)) for c, s in resp_live.items()} if has1 else {}
    t.update(ci=ci, ab=ab, ancs=ancs, depth=depth, gated=gated)
    return t

def candidates(t, bone):
    """candidate list (one entry per control/state) with raw features"""
    ci, ab, ancs, depth, gated = t["ci"], t["ab"], t["ancs"], t["depth"], t["gated"]
    H = t["meta"]["height"]; out = []
    for s in t["dump"].get(bone, []):
        c = ci.get(s["ctrl"], {}); name = s["ctrl"]
        f = dict(ctrl=name, state=s["state"], nmoved=s["nmoved"], nall=s["n_all"], carry=0 if s["carries_children"] else 1, pivot_good=0 if s["pivot"] <= 0.01 * H else 1,
                 dof=-len(s["channels"]), mixed=1 if s["mixed"] else 0, shape=0 if c.get("custom_shape") else 1, depth=-depth.get(name, 0), pivotv=s["pivot"], ratio=abs(s["ratio"] - 1),
                 ndef=1 if c.get("deform") else 0, gate=0 if gated.get(name) else 1, vis=0 if (c.get("visible_collections") and not c.get("hide")) else 1,
                 onchain=0 if name in ancs.get(bone, []) else 1, raw=s)
        out.append(f)
    return out

def add_ik(t, cands, bone):
    a = t["ana"]; names = [d["name"] for d in t["meta"]["deform"]]
    ik_ctrl = {(i["ctrl"], i["state"]) for i in a["ik_candidates"] if i["kind"] == "ik_end"}
    drv = {}
    for i in a["ik_candidates"]:
        if i["kind"] == "ik_end": drv.setdefault(i["state"], set()).update([i["end"]] + i["chain"] + i["rotated"])
    for f in cands: f["ik"] = (1 if (f["ctrl"], f["state"]) in ik_ctrl else 0) + (1 if bone in drv.get(f["state"], ()) else 0)
    return cands

def score(tag, key, ranker, verbose=False):
    t = prep(tag, key); meta = t["meta"]; truth, body = lab.TR.load(key); seen = {}; A = 0; rows = []
    for j in lab.TR.JOINTS:
        tr = truth[j]; tb, how = lab.S.map_truth_bone(meta, tr["bone"]); virtual = tb in seen.values(); seen[j] = tb
        cands = add_ik(t, candidates(t, tb), tb) if tb else []
        pick = ranker(t, tb, cands) if cands and not virtual else None
        tc = tr["ctrl"]; ok = (pick == tc) or (pick is None and tc is None) if not virtual else (tc is None)
        # score.py: okA = (mc == tc) where mc None if nothing; when virtual mc None
        ok = (pick == tc)
        A += int(ok); rows.append((j, tb, tc, pick, ok))
    return A, rows

def lex(order):
    ks = order.split(",")
    def ranker(t, bone, cands):
        return min(cands, key=lambda f: tuple(f[k] for k in ks))["ctrl"]
    return ranker
ORD_V2 = "shape,ik,carry,pivot_good,dof,mixed,nmoved,nall,depth,state,pivotv,ratio"
ORD_V0 = "ik,carry,pivot_good,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio"
