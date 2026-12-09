"""offline harness: load saved collections of all nine rigs, re-analyse with a module, score A."""
import sys, os, json, types, importlib, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
for n in ("bpy", "mathutils"):
    m = types.ModuleType(n); sys.modules[n] = m
sys.modules["mathutils"].Matrix = sys.modules["mathutils"].Quaternion = sys.modules["mathutils"].Euler = sys.modules["mathutils"].Vector = object
import score as S, truth as TR
SH = "D:/bfa_spikes_work/7171-measure/results/"
RIGS = [("devF", "sky"), ("devF", "rigify"), ("devF", "mixamo"), ("heldF", "cartoon"), ("heldF", "bm_jack"), ("heldF", "bm_jill"), ("heldF", "mrb"), ("heldF", "doll"), ("heldF", "rain")]
_cache = {}
def load(tag, k):
    if (tag, k) not in _cache:
        _cache.clear() if len(_cache) > 1 else None
        d = json.load(open(SH + "%s_%s.json" % (tag, k))); arr = dict(np.load(SH + "%s_%s_resp.npz" % (tag, k)))
        _cache[(tag, k)] = (d, arr)
    return _cache[(tag, k)]
def run(modname, rigs=RIGS, **kw):
    mod = importlib.import_module(modname); out = {}
    for tag, k in rigs:
        d, arr = load(tag, k)
        d2 = dict(d); d2["analysis"] = mod.analyse(d["meta"], arr, **kw)
        o = S.score_rig("x", k, None, res=d2)
        out[k] = (o["A"], o["A_in_qualifying"], o["body_ok"], o, d2["analysis"])
    return out
def show(out, label=""):
    tot = sum(v[0] for v in out.values())
    print("%-40s" % label, " ".join("%s %d" % (k, v[0]) for k, v in out.items()), "| total", tot, "| held", sum(v[0] for k, v in out.items() if k not in ("sky", "rigify", "mixamo")), "| dev", sum(v[0] for k, v in out.items() if k in ("sky", "rigify", "mixamo")))
