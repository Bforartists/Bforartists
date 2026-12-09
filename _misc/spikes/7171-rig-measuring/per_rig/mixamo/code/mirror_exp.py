"""offline: mirror variants over the nine saved rigs (shared results read only) and my xbot variants. python mirror_exp.py"""
import sys, os, json, types, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
for n in ("bpy", "mathutils"):
    m = types.ModuleType(n); sys.modules[n] = m
sys.modules["mathutils"].Matrix = sys.modules["mathutils"].Quaternion = sys.modules["mathutils"].Euler = sys.modules["mathutils"].Vector = object
import measure_v2 as V2, measure_frozen as V1, mirror_gen as MG, score as S, truth as TR
SH = "D:/bfa_spikes_work/7171-measure/results/"; MY = S.R
ORIG2 = V2._mirror; ORIG1 = V1._mirror
VARIANTS = {
 "v2 as is (x plane, central by tol)": ("v2", None),
 "central=nearest (x plane)": ("v2", lambda *a: MG.mirror(*a, plane="x", central="nearest")),
 "plane=estimated (central by tol)": ("v2", lambda *a: MG.mirror(*a, plane="est", central="tol")),
 "plane=estimated + central=nearest": ("v2", lambda *a: MG.mirror(*a, plane="est", central="nearest")),
 "v1 as is": ("v1", None),
 "v1 + plane est + central nearest (state 0 only unchanged? NO: uses states 0,1)": None,
}
RIGS = [("devF", k) for k in ("sky", "rigify", "mixamo")] + [("heldF", k) for k in ("cartoon", "bm_jack", "bm_jill", "mrb", "doll", "rain")]
def run(variant, mod, fn, src, key, base):
    d = json.load(open(src + "%s_%s.json" % (base, key))); arr = dict(np.load(src + "%s_%s_resp.npz" % (base, key)))
    mod._mirror = fn if fn else (ORIG2 if mod is V2 else ORIG1)
    d["analysis"] = mod.analyse(d["meta"], arr)
    tag = "mx_" + str(abs(hash(variant)) % 10**6)
    json.dump(d, open(MY + "%s_%s.json" % (tag, key), "w"), default=lambda o: o.tolist() if hasattr(o, "tolist") else repr(o))
    o = S.score_rig(tag, key, None); os.remove(MY + "%s_%s.json" % (tag, key))
    return o["mirror_truth_pairs_recognised"], len(d["analysis"]["mirror"]["pairs"]), d["analysis"]["mirror"].get("plane", "x")
if __name__ == "__main__":
    out = {}
    for vn, v in VARIANTS.items():
        if v is None: continue
        mname, fn = v; mod = V2 if mname == "v2" else V1; row = {}
        for base, key in RIGS:
            row[key] = run(vn, mod, fn, SH, key, base)
        out[vn] = row
        print("%-40s" % vn, " ".join("%s %d(%dp,%s)" % (k, r[0], r[1], r[2][0]) for k, r in row.items()), "| truth pairs sum", sum(r[0] for r in row.values()))
    json.dump(out, open(MY + "mirror_variants_9rigs.json", "w"), indent=1)
