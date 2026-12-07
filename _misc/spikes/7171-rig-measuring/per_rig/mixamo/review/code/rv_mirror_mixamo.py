"""plain python: rule M pairs on the investigator's rotated / other-character Mixamo runs (read only) and on my runs, classified by name"""
import sys, os, json, types, numpy as np, glob
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
for n in ("bpy", "mathutils"):
    m = types.ModuleType(n); sys.modules[n] = m
sys.modules["mathutils"].Matrix = sys.modules["mathutils"].Quaternion = sys.modules["mathutils"].Euler = sys.modules["mathutils"].Vector = object
import measure_v2 as V2, mirror_gen as MG
from rv_mirror_pairs import classify
INV = "D:/bfa_spikes_work/7171-measure/per_rig/mixamo/results/"; MY = "D:/bfa_spikes_work/7171-measure/per_rig/mixamo/review/results/"
out = {}
for src, tags in ((INV, ["xbot_base", "xbot_s001_rotz37", "xbot_pose_s1_rotz200", "xbot_yup", "ch29bd_f1", "archer_f1", "rumba_f1"]), (MY, ["rv_nu_up", "rv_combo", "rv_bigpose1", "rv_crouch"])):
    for t in tags:
        d = json.load(open(src + "%s_mixamo.json" % t)); arr = dict(np.load(src + "%s_mixamo_resp.npz" % t))
        V2._mirror = lambda *a: MG.mirror(*a, plane="est", central="nearest")
        ana = V2.analyse(d["meta"], arr); pairs = [(p["a"], p["b"]) for p in ana["mirror"]["pairs"]]
        c = {}
        for p in pairs: c.setdefault(classify(*p), []).append(p)
        out[t] = dict(plane=ana["mirror"]["plane"], normal=ana["mirror"]["normal"], counts={k: len(v) for k, v in c.items()}, wrong=[p for k, v in c.items() if "right" not in k for p in v])
        print("%-22s plane %-9s n=%2d %s %s" % (t, ana["mirror"]["plane"], len(pairs), out[t]["counts"], out[t]["wrong"][:4]))
json.dump(out, open(MY + "mirror_ruleM_mixamo_runs.json", "w"), indent=1)
