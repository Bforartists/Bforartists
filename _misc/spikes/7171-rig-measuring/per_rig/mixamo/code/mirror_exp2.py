"""offline: mirror variants on my Mixamo run variants (rotated, scaled, other characters). plain python."""
import sys, os, json, types, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
for n in ("bpy", "mathutils"):
    m = types.ModuleType(n); sys.modules[n] = m
sys.modules["mathutils"].Matrix = sys.modules["mathutils"].Quaternion = sys.modules["mathutils"].Euler = sys.modules["mathutils"].Vector = object
import measure_frozen as V1, measure_v2 as V2, mirror_gen as MG, score as S, score_gen as SG, truth as TR
R = S.R
TAGS = sys.argv[1:] or ["xbot_base", "xbot_scale1", "xbot_scale100", "xbot_s001_rotz37", "xbot_yup", "xbot_fbx001", "xbot_pose_s1_rotz200", "archer_f1", "ch29bd_f1", "ch29_f1", "run_f1", "lola_f1", "rumba_f1"]
VARS = [("v1 frozen (as scored in the first report)", V1, None), ("v2 as is", V2, None),
        ("plane=estimated, central by tol", V2, lambda *a: MG.mirror(*a, plane="est", central="tol")),
        ("central=nearest, x plane", V2, lambda *a: MG.mirror(*a, plane="x", central="nearest")),
        ("plane=estimated + central=nearest", V2, lambda *a: MG.mirror(*a, plane="est", central="nearest"))]
orig = {V1: V1._mirror, V2: V2._mirror}
res = {}
for vn, mod, fn in VARS:
    row = {}
    for t in TAGS:
        d = json.load(open(R + "%s_mixamo.json" % t)); arr = dict(np.load(R + "%s_mixamo_resp.npz" % t))
        mod._mirror = fn if fn else orig[mod]
        d["analysis"] = mod.analyse(d["meta"], arr)
        truth = SG.make_truth(d["meta"]); TR.load = (lambda tr: (lambda key: (tr, ("x", ""))))(truth)
        json.dump(d, open(R + "mxtmp_mixamo.json", "w"), default=lambda o: o.tolist() if hasattr(o, "tolist") else repr(o))
        o = S.score_rig("mxtmp", "mixamo", None)
        row[t] = (o["mirror_truth_pairs_recognised"], len(d["analysis"]["mirror"]["pairs"]), d["analysis"]["mirror"].get("plane", "x"))
    os.remove(R + "mxtmp_mixamo.json")
    res[vn] = row
    print("%-42s" % vn, " ".join("%s %d(%dp,%s)" % (k, r[0], r[1], r[2][0]) for k, r in row.items()))
json.dump(res, open(R + "mirror_variants_mixamo_runs.json", "w"), indent=1)
