"""REVIEW scorer, my own counting. Uses only the shared truth (truth.py: skeleton JSONs of spike 7175 + BODY table) and the shared
truth-bone mapping (score.map_truth_bone, the agreed scoring convention). Ranking is done here, in memory, from feat_<rig>.json."""
import sys, json, os, types
sys.dont_write_bytecode = True   # never write __pycache__ into the shared code folder
HERE = os.path.dirname(os.path.abspath(__file__))
SH = "D:/bfa_spikes_work/7171-measure/code"
sys.path.insert(0, SH)
import truth as TR, score as S          # shared, read-only imports
RES = os.path.join(HERE, "..", "results")
RIGS = ["sky", "rigify", "mixamo", "cartoon", "bm_jack", "bm_jill", "mrb", "doll", "rain"]
TAIL = ["nmoved", "nall", "depth", "state", "pivotv", "ratio"]
_c = {}
def load(k):
    if k not in _c:
        d = json.load(open(os.path.join(RES, "feat_%s.json" % k)))
        truth, body = TR.load(k)
        rows = []; seen = []
        for jn in TR.JOINTS:
            tb, how = S.map_truth_bone(d["meta"], truth[jn]["bone"])
            virtual = tb in seen; seen.append(tb)
            rows.append((jn, tb, truth[jn]["ctrl"], virtual))
        d["rows"] = rows; d["body_truth"] = body[0]
        _c[k] = d
    return _c[k]

def pick(L, order):
    if not L: return None
    return min(L, key=lambda f: tuple(f[o] for o in order))["ctrl"]   # min = first of a stable sort

def picks(k, order):
    d = load(k); return {b: pick(L, order) for b, L in d["feats"].items()}

def score(k, order, detail=False):
    """A strict for one rig: joints where the best control of the truth bone equals the truth control"""
    d = load(k); ok = 0; miss = []
    for jn, tb, tc, virtual in d["rows"]:
        mc = None if (virtual or tb is None) else pick(d["feats"].get(tb, []), order)
        if mc == tc: ok += 1
        else: miss.append((jn, tb, tc, mc))
    return (ok, miss) if detail else ok

def body_pick(k, gate):
    d = load(k); B = d["body"]
    mx = max([e["frac_union"] for e in B], default=0)
    big = [e for e in B if e["frac_union"] >= gate * mx and e["frac_union"] > 0]
    big.sort(key=lambda e: (e["n_all_moved"], e["depth"], 0 if e["shape"] else 1))
    return big[0]["ctrl"] if big else None

def body_ok(k, gate): return body_pick(k, gate) == load(k)["body_truth"]

def full(o6): return list(o6) + TAIL

if __name__ == "__main__":
    V0 = "ik,carry,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio".split(",")
    V1 = "shape,ik,carry,pivot,dof,mixed,nmoved,nall,depth,state,pivotv,ratio".split(",")
    R = "ik,carry,pivot,mixed,shape,dof,nmoved,nall,depth,state,pivotv,ratio".split(",")
    # 1. consistency: my in-memory ranking vs analyse() itself
    bad = 0
    for k in RIGS:
        d = load(k)
        for on, o in (("V0", V0), ("V1", V1), ("R", R)):
            P = picks(k, o)
            for b, c in d["official"][on]["best"].items():
                if P.get(b) != c: bad += 1; print("MISMATCH", k, on, b, c, P.get(b))
        if body_pick(k, 0.9) != d["official"]["V0"]["body"][0]: print("BODY MISMATCH", k)
        if body_pick(k, 0.95) != d["official"]["R"]["body"][0]: print("BODY MISMATCH R", k)
    print("in-memory vs analyse() mismatches:", bad)
    for on, o in (("V0", V0), ("V1", V1), ("R", R)):
        s = {k: score(k, o) for k in RIGS}
        print(on, s, "all9", sum(s.values()), "held6", sum(s[k] for k in ("cartoon", "bm_jack", "bm_jill", "mrb", "doll", "rain")))
    for g in (0.9, 0.95):
        print("body gate", g, {k: (body_pick(k, g), body_ok(k, g)) for k in RIGS})
    print("doll misses R", score("doll", R, True)[1])
    print("doll misses V0", score("doll", V0, True)[1])
