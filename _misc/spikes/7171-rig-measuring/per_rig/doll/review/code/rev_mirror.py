"""REVIEW: mirror-pair numbers of claim 1 (frozen and v2) recomputed from the shared doll response data with the shared analysis code."""
import sys, os, json, types, numpy as np
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for n in ("bpy", "mathutils"):
    m = types.ModuleType(n); sys.modules[n] = m
sys.modules["mathutils"].Matrix = sys.modules["mathutils"].Quaternion = sys.modules["mathutils"].Euler = sys.modules["mathutils"].Vector = object
import measure_rev as M
sys.path.insert(0, "D:/bfa_spikes_work/7171-measure/code")
import truth as TR
SH = "D:/bfa_spikes_work/7171-measure/results/"
d = json.load(open(SH + "heldF_doll.json")); arr = dict(np.load(SH + "heldF_doll_resp.npz"))
truth, _ = TR.load("doll")
def side(n):
    if n.endswith(".L") or ".L." in n: return "L"
    if n.endswith(".R") or ".R." in n: return "R"
    return None
def base(n): return n.replace(".L", "").replace(".R", "").split(".")[0].lower()
for nm, pairs in (("frozen v1 (saved analysis)", d["analysis"]["mirror"]["pairs"]), ("v2 (shared analyse, shape-first order)", M.analyse(d["meta"], arr)["mirror"]["pairs"])):
    P = {frozenset((p["a"], p["b"])) for p in pairs}
    wrong = [(p["a"], p["b"]) for p in pairs if not (side(p["a"]) and side(p["b"]) and side(p["a"]) != side(p["b"]) and base(p["a"]) == base(p["b"]))]
    tp = sum(frozenset((truth[j + "_L"]["ctrl"], truth[j + "_R"]["ctrl"])) in P for j in ("clav", "uarm", "farm", "hand", "thigh", "shin", "foot", "toe"))
    print(nm, "pairs", len(pairs), "truth pairs found %d/8" % tp, "name-check suspicious:", wrong)
