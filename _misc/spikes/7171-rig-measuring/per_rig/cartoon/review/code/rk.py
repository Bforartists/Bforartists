"""Reviewer (cartoon): ranking + scoring engine on the dumped qualifying lists (review/results/feat_<rig>.pkl).
A rule = (order string, params). Features are recomputed HERE from the raw summaries, so thresholds can be varied.
Scoring A strict is my own loop; truth and the truth-bone mapping are imported from the shared code (read only)."""
import sys, os, pickle, importlib.util, types
import numpy as np
SH = "D:/bfa_spikes_work/7171-measure/"
OUT = "D:/bfa_spikes_work/7171-measure/per_rig/cartoon/review/results/"
def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m; spec.loader.exec_module(m); return m
sys.path.insert(0, SH + "code")
TR = _load_mod("truth", SH + "code/truth.py")
SS = _load_mod("shared_score", SH + "code/score.py")     # only map_truth_bone is used
RIGS = ["sky", "rigify", "mixamo", "cartoon", "bm_jack", "bm_jill", "mrb", "doll", "rain"]
_c = {}
def load(k):
    if k not in _c:
        f = pickle.load(open(OUT + "feat_%s.pkl" % k, "rb"))
        f["ci"] = {c["name"]: c for c in f["meta"]["controls"]}
        allb = {b["name"]: b for b in f["meta"]["all_bones"]}
        def bdepth(n):
            d = 0; p = allb[n]["parent"]
            while p: d += 1; p = allb[p]["parent"]
            return d
        f["depth"] = {n: bdepth(n) for n in allb}
        f["ik_ctrl"] = {tuple(x) for x in f["ik_ctrl"]}
        f["ik_driven"] = {int(k2): set(v) for k2, v in f["ik_driven"].items()}
        # scoring map: joint -> (tracked bone or None, virtual, truth ctrl)
        truth, body = TR.load(k); seen = set(); jm = {}
        for j in TR.JOINTS:
            t = truth[j]; tb, how = SS.map_truth_bone(f["meta"], t["bone"])
            virtual = tb in seen; seen.add(tb)
            jm[j] = dict(bone=tb, virtual=virtual, truth=t["ctrl"], truth_bone=t["bone"], how=how)
        f["jm"] = jm; f["body_truth"] = body[0]
        _c[k] = f
    return _c[k]

DEFAULT_P = dict(pivot_good=0.01)
def present_of(ci, mode="shipped"):
    """'presented' per the cartoon rule, under a visibility scenario"""
    shape = bool(ci.get("custom_shape")); vis = bool(ci.get("visible_collections")); hide = bool(ci.get("hide"))
    if mode == "all_visible": vis = True                       # user shows every bone collection (hide flags kept)
    elif mode == "all_visible_unhidden": vis = True; hide = False   # ... and unhides every bone (Alt+H)
    elif mode == "shape_only": return shape
    elif mode == "vis_only": return vis and not hide
    return shape or (vis and not hide)

def feats(f, bone, s, p, scen=None):
    ci = f["ci"].get(s["ctrl"], {}); H = f["meta"]["height"]
    if scen and "ci_override" in scen: ci = scen["ci_override"](s["ctrl"], ci)
    pres = present_of(ci, (scen or {}).get("present_mode", "shipped"))
    d = dict(ik=(1 if (s["ctrl"], s["state"]) in f["ik_ctrl"] else 0) + (1 if bone in f["ik_driven"].get(s["state"], ()) else 0),
             carry=0 if s["carries_children"] else 1, pivot=0 if s["pivot"] <= p["pivot_good"] * H else 1, dof=-len(s["channels"]),
             mixed=1 if s["mixed"] else 0, nmoved=s["nmoved"], nall=s["n_all"], shape=0 if ci.get("custom_shape") else 1,
             depth=-f["depth"].get(s["ctrl"], 0), state=s["state"], pivotv=s["pivot"], ratio=abs(s["ratio"] - 1),
             present=0 if pres else 1, vis=0 if (ci.get("visible_collections") and not ci.get("hide")) else 1)
    if scen and "extra" in scen: d.update(scen["extra"](f, bone, s))
    return d

def rank(f, bone, order, p=DEFAULT_P, scen=None):
    O = order.split(",") if isinstance(order, str) else order
    L = f["allq"].get(bone) or []
    return sorted(L, key=lambda s: tuple(feats(f, bone, s, p, scen)[o] for o in O))    # stable: ties keep the measurer's insertion order

def score(k, order, p=DEFAULT_P, scen=None):
    f = load(k); A = 0; inq = 0; rows = []
    for j, m in f["jm"].items():
        if m["virtual"] or m["bone"] is None: mc = None; L = []
        else:
            L = rank(f, m["bone"], order, p, scen); mc = L[0]["ctrl"] if L else None
        ok = (mc == m["truth"])
        A += ok; rows.append((j, m["truth"], mc, ok))
    return A, rows

def body_pick(f, gate=0.9, scen=None):
    bl = f["body_all"]; mx = max([e["frac_union"] for e in bl], default=0)
    big = [e for e in bl if e["frac_union"] >= gate * mx and e["frac_union"] > 0]
    big.sort(key=lambda e: (e["n_all_moved"], e["depth"], 0 if f["ci"].get(e["ctrl"], {}).get("custom_shape") else 1))
    return big[0]["ctrl"] if big else None

V0 = "ik,carry,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio"
V2 = "shape,ik,carry,pivot,dof,mixed,nmoved,nall,depth,state,pivotv,ratio"
RC = "present," + V0                                                       # cartoon rule (as described: presented first, then the frozen order)
RD = "ik,carry,pivot,mixed,shape,dof,nmoved,nall,depth,state,pivotv,ratio"  # doll rule
