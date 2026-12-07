"""REVIEW (independent of the investigator's exp*.py / v3 caches).
For each of the nine rigs: run the SHARED measurer v2 analysis (patched copy measure_rev.py: adds only a feature dump hook and a body_gate
parameter) on the SHARED saved response data, and store
  - per tracked deform bone: the unsorted list of qualifying (control, state) entries with all ranking features
  - the body list (all translating controls with coverage, bones dragged, depth, shape)
  - the official best pick per bone under V0 (frozen order), V1 (v2 shape-first) and R (investigator's rule R), computed by analyse() itself
so the in-memory ranking can be checked against analyse() before it is trusted.
Writes review/results/feat_<rig>.json."""
import sys, json, os, types, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
for n in ("bpy", "mathutils"):
    m = types.ModuleType(n); sys.modules[n] = m
sys.modules["mathutils"].Matrix = sys.modules["mathutils"].Quaternion = sys.modules["mathutils"].Euler = sys.modules["mathutils"].Vector = object
import measure_rev as M
SH = "D:/bfa_spikes_work/7171-measure/results/"
OUT = os.path.join(HERE, "..", "results")
TAGS = dict(sky="devF", rigify="devF", mixamo="devF", cartoon="heldF", bm_jack="heldF", bm_jill="heldF", mrb="heldF", doll="heldF", rain="heldF")
ORDERS = dict(V0="ik,carry,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio",
              V1="shape,ik,carry,pivot,dof,mixed,nmoved,nall,depth,state,pivotv,ratio",
              R="ik,carry,pivot,mixed,shape,dof,nmoved,nall,depth,state,pivotv,ratio")
def j(o): return o.tolist() if hasattr(o, "tolist") else (bool(o) if isinstance(o, np.bool_) else repr(o))
for k in (sys.argv[1:] or TAGS):
    t = TAGS[k]
    d = json.load(open(SH + "%s_%s.json" % (t, k))); arr = dict(np.load(SH + "%s_%s_resp.npz" % (t, k)))
    off = {}
    for on, o in ORDERS.items():
        M.REV["fk"] = {}
        ana = M.analyse(d["meta"], arr, order=o, body_gate=(0.95 if on == "R" else 0.9))
        off[on] = dict(best={b: (f["best"]["ctrl"] if f["best"] else None) for b, f in ana["fk"].items()}, body=[e["ctrl"] for e in ana["body_ranking"][:3]])
        feats = M.REV["fk"]; body = M.REV["body"]
    meta = d["meta"]
    lite = dict(meta={x: meta[x] for x in ("deform", "all_bones", "height", "extra_tracked", "controls") if x in meta}, feats=feats,
                body=[{x: e[x] for x in ("ctrl", "frac_union", "n_all_moved", "depth", "shape")} for e in body], official=off)
    json.dump(lite, open(os.path.join(OUT, "feat_%s.json" % k), "w"), default=j)
    print("ok", k, len(feats), sum(len(v) for v in feats.values()))
