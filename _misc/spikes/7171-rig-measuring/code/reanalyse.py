"""offline: re-run analyse() of a measure module on a saved collection. usage: python reanalyse.py <module> <tag_in> <tag_out> <key>... [k=v ...]"""
import sys, json, importlib, numpy as np, types, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# measure.py imports bpy at module level; stub it so the numpy part runs outside Blender
for n in ("bpy", "mathutils"):
    if n not in sys.modules:
        m = types.ModuleType(n); sys.modules[n] = m
sys.modules["mathutils"].Matrix = sys.modules["mathutils"].Quaternion = sys.modules["mathutils"].Euler = sys.modules["mathutils"].Vector = object
mod = importlib.import_module(sys.argv[1]); tin, tout = sys.argv[2], sys.argv[3]
kw = {}; keys = []
for a in sys.argv[4:]:
    if "=" in a:
        k, v = a.split("=")
        try: kw[k] = float(v)
        except ValueError: kw[k] = v
    else: keys.append(a)
R = "D:/bfa_spikes_work/7171-measure/results/"
for k in keys:
    d = json.load(open(R + "%s_%s.json" % (tin, k))); arr = dict(np.load(R + "%s_%s_resp.npz" % (tin, k)))
    d["analysis"] = mod.analyse(d["meta"], arr, **kw)
    json.dump(d, open(R + "%s_%s.json" % (tout, k), "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else repr(o))
    print("reanalysed", k)
