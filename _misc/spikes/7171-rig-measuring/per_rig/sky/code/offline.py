"""offline re-ranking on the saved responses of all nine rigs. usage: python offline.py <label> <order> [geo_carry=0/1] [body=mode]"""
import sys, json, os, types, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for n in ("bpy", "mathutils"):
    m = types.ModuleType(n); sys.modules[n] = m
sys.modules["mathutils"].Matrix = sys.modules["mathutils"].Quaternion = sys.modules["mathutils"].Euler = sys.modules["mathutils"].Vector = object
import score as S, measure_x as MX
D = "D:/bfa_spikes_work/7171-measure/per_rig/sky/results/all9/"
S.R = D
RIGS = [("sky", "devF"), ("rigify", "devF"), ("mixamo", "devF"), ("cartoon", "heldF"), ("bm_jack", "heldF"), ("bm_jill", "heldF"), ("mrb", "heldF"), ("doll", "heldF"), ("rain", "heldF")]
_cache = {}
def run(order, rigs=RIGS, **kw):
    out = {}
    for k, tag in rigs:
        if k not in _cache:
            _cache[k] = (json.load(open(D + "%s_%s.json" % (tag, k))), dict(np.load(D + "%s_%s_resp.npz" % (tag, k))))
        d, arr = _cache[k]
        d2 = dict(meta=d["meta"]); d2["analysis"] = MX.analyse(d["meta"], arr, order=order, list_cap=1000, **kw)
        json.dump(d2, open(D + "tmpx_%s.json" % k, "w"), default=lambda o: o.tolist() if hasattr(o, "tolist") else repr(o))
        o = S.score_rig("tmpx", k, None)
        out[k] = o
    return out
def line(label, out):
    dev = sum(out[k]["A"] for k in out if k in ("sky", "rigify", "mixamo")); held = sum(out[k]["A"] for k in out if k not in ("sky", "rigify", "mixamo"))
    q = sum(out[k]["A_in_qualifying"] for k in out)
    print("%-34s " % label + " ".join("%s %d%s" % (k, out[k]["A"], "" if out[k]["body_ok"] else "!") for k in out) + "  | dev %d held %d all %d  inQ %d  body %d/9" % (dev, held, dev + held, q, sum(out[k]["body_ok"] for k in out)))
if __name__ == "__main__":
    label, order = sys.argv[1], sys.argv[2]
    kw = {}
    for a in sys.argv[3:]:
        k, v = a.split("="); kw[k] = bool(int(v))
    line(label, run(order, **kw))
