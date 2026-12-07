"""plain python: list every pair that measure_v2's mirror and 'rule M' (mirror_gen, plane=est, central=nearest) produce on the nine shared rigs, and classify each pair by its names
(names are used here only to CHECK the name-free result). Shared results are read only. -> review/results/mirror_pairs_check.json"""
import sys, os, json, types, re, time, numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
for n in ("bpy", "mathutils"):
    m = types.ModuleType(n); sys.modules[n] = m
sys.modules["mathutils"].Matrix = sys.modules["mathutils"].Quaternion = sys.modules["mathutils"].Euler = sys.modules["mathutils"].Vector = object
import measure_v2 as V2, mirror_gen as MG
SH = "D:/bfa_spikes_work/7171-measure/results/"
RIGS = [("devF", k) for k in ("sky", "rigify", "mixamo")] + [("heldF", k) for k in ("cartoon", "bm_jack", "bm_jill", "mrb", "doll", "rain")]
PATS = [(r"\.L(?=$|\.|_|\d)", r"\.R(?=$|\.|_|\d)", ".L", ".R"), (r"_L(?=$|\.|_|\d)", r"_R(?=$|\.|_|\d)", "_L", "_R"), (r"\.l(?=$|\.|_|\d)", r"\.r(?=$|\.|_|\d)", ".l", ".r"), (r"_l(?=$|\.|_|\d)", r"_r(?=$|\.|_|\d)", "_l", "_r"),
        (r"Left", r"Right", "Left", "Right"), (r"left", r"right", "left", "right"), (r"(?<![A-Za-z])L_", r"(?<![A-Za-z])R_", "L_", "R_")]
def side(n):
    for pl, pr, tl, tr in PATS:
        if re.search(pl, n): return "L", re.sub(pl, "<S>", n)
        if re.search(pr, n): return "R", re.sub(pr, "<S>", n)
    return "C", n
def classify(a, b):
    a = re.sub(r"(\.\d{3})+$", "", a); b = re.sub(r"(\.\d{3})+$", "", b)   # wooden doll: right side bones are '.R.001' copies
    sa, na = side(a); sb, nb = side(b)
    if sa == "C" and sb == "C": return "both central (false)"
    if "C" in (sa, sb): return "central with sided (false)"
    if sa == sb: return "same side (false)"
    norm = lambda x: re.sub(r"(\.\d{3})+$", "", x).lower()
    return "mirror names (right)" if norm(na) == norm(nb) else "opposite sides, other names (suspect)"
ORIG = V2._mirror
VARS = {"v2": None, "ruleM": lambda *a: MG.mirror(*a, plane="est", central="nearest"), "ruleM_central_only": lambda *a: MG.mirror(*a, plane="x", central="nearest")}
out = {}
for base, key in RIGS:
    d = json.load(open(SH + "%s_%s.json" % (base, key))); arr = dict(np.load(SH + "%s_%s_resp.npz" % (base, key)))
    out[key] = {}
    for vn, fn in VARS.items():
        t0 = time.time(); V2._mirror = fn if fn else ORIG
        ana = V2.analyse(d["meta"], arr)
        pairs = [(p["a"], p["b"]) for p in ana["mirror"]["pairs"]]
        cls = {}
        for a_, b_ in pairs: cls.setdefault(classify(a_, b_), []).append([a_, b_])
        out[key][vn] = dict(n=len(pairs), plane=ana["mirror"].get("plane", "x"), counts={k: len(v) for k, v in cls.items()}, pairs=cls)
        print("%-8s %-20s n=%4d %s  (%.0fs)" % (key, vn, len(pairs), {k: len(v) for k, v in sorted(cls.items())}, time.time() - t0), flush=True)
    s2 = {tuple(sorted(p)) for c in out[key]["v2"]["pairs"].values() for p in c}; sm = {tuple(sorted(p)) for c in out[key]["ruleM"]["pairs"].values() for p in c}
    new = sorted(sm - s2); lost = sorted(s2 - sm)
    out[key]["added_by_ruleM"] = {k: [p for p in new if classify(*p) == k] for k in {classify(*p) for p in new}}
    out[key]["removed_by_ruleM"] = {k: [p for p in lost if classify(*p) == k] for k in {classify(*p) for p in lost}}
    print("   added by rule M:", {k: len(v) for k, v in out[key]["added_by_ruleM"].items()}, " removed:", {k: len(v) for k, v in out[key]["removed_by_ruleM"].items()}, flush=True)
json.dump(out, open("D:/bfa_spikes_work/7171-measure/per_rig/mixamo/review/results/mirror_pairs_check.json", "w"), indent=1)
