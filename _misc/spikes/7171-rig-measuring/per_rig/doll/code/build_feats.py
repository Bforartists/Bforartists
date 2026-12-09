"""offline: for each of the 9 rigs run measure_v3.analyse on the saved shared response data (read-only) and cache a lite JSON (meta-lite + analysis incl. all features) in my results folder."""
import sys, json, os, types, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for n in ("bpy", "mathutils"):
    m = types.ModuleType(n); sys.modules[n] = m
sys.modules["mathutils"].Matrix = sys.modules["mathutils"].Quaternion = sys.modules["mathutils"].Euler = sys.modules["mathutils"].Vector = object
import measure_v3 as M
SH = "D:/bfa_spikes_work/7171-measure/results/"
OUT = "D:/bfa_spikes_work/7171-measure/per_rig/doll/results/"
TAGS = dict(sky="devF", rigify="devF", mixamo="devF", cartoon="heldF", bm_jack="heldF", bm_jill="heldF", mrb="heldF", doll="heldF", rain="heldF")
for k in (sys.argv[1:] or TAGS):
    t = TAGS[k]
    d = json.load(open(SH + "%s_%s.json" % (t, k))); arr = dict(np.load(SH + "%s_%s_resp.npz" % (t, k)))
    ana = M.analyse(d["meta"], arr, list_cap=999)
    meta = d["meta"]
    lite = dict(meta={x: meta[x] for x in ("deform", "all_bones", "height", "extra_tracked", "controls", "rig_scale") if x in meta}, analysis=ana)
    json.dump(lite, open(OUT + "v3_%s.json" % k, "w"), default=lambda o: o.tolist() if hasattr(o, "tolist") else repr(o))
    print("ok", k, len(ana["fk"]))
