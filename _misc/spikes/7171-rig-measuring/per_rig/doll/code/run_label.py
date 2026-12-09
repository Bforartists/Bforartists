import sys, json, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import label2 as L, truth as TR, score_mem as S
RIGS = ["sky","rigify","mixamo","cartoon","bm_jack","bm_jill","mrb","doll","rain"]
def run(fix_toe, fix_hand, fix_spine, prop=False, short=False, rigs=RIGS, verbose=False):
    L.FIX_TOE, L.FIX_HAND, L.FIX_SPINE, L.FIX_PROP, L.FIX_SHORT = fix_toe, fix_hand, fix_spine, prop, short
    tot = {}
    for k in rigs:
        meta = json.load(open(L.R + "v3_%s.json" % k))["meta"]
        lab, notes = L.label(meta); truth, _ = TR.load(k); ok = 0; bad = []
        for j in TR.JOINTS:
            tb, how = S.map_truth_bone(meta, truth[j]["bone"]); pb = lab.get(j)
            good = pb is not None and tb is not None and (pb == tb or S.geo_equiv(meta, truth[j]["bone"], pb))
            ok += bool(good)
            if not good: bad.append((j, tb, pb))
        tot[k] = (ok, bad)
    return tot
if __name__ == "__main__":
    for name, f in (("original", (0,0,0)), ("toe", (1,0,0)), ("hand", (0,1,0)), ("spine", (0,0,1)), ("all three", (1,1,1)), ("all three + length prior", (1,1,1,True)), ("... + short-bone rule", (1,1,1,True,True))):
        t = run(*f)
        print("%-10s" % name, " ".join("%s %d" % (k, v[0]) for k, v in t.items()), "| sum", sum(v[0] for v in t.values()))
    t = run(1,1,1,True,True)
    print("doll remaining misses:", t["doll"][1])
