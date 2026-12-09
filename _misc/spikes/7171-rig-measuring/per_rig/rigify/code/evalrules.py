"""offline: re-rank saved collections of all nine rigs with an ordering string (measure_r features) and score them. python evalrules.py "<name>=<order>" ... [--rigs a,b] 
Writes only into per_rig/rigify/results (tag tmpr_<k>)."""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mylib as L, measure_r as MR, score as S
TAGS = dict(sky="devF", rigify="devF", mixamo="devF", cartoon="heldF", bm_jack="heldF", bm_jill="heldF", mrb="heldF", doll="heldF", rain="heldF")
KEYS = list(TAGS)
_cache = {}
def get(k):
    if k not in _cache:
        tag = "repF" if k == "rigify" else TAGS[k]
        meta, arr, d = L.load(tag, k); _cache[k] = (meta, arr)
    return _cache[k]
def run(order, keys=KEYS, detail=False):
    hard = ()
    if order.startswith('H('): hard, order = order[2:].split(')', 1); hard = tuple(hard.split('+'))
    excl = order.startswith('X:'); order = order[2:] if excl else order
    res = {}
    for k in keys:
        meta, arr = get(k)
        ana = MR.analyse(meta, arr, order=order, list_cap=12, exclusive=excl, hard=hard)
        d = dict(meta=meta, analysis=ana)
        json.dump(d, open(L.MY + "tmpr_%s.json" % k, "w"), default=lambda o: o.tolist() if hasattr(o, "tolist") else repr(o))
        o = S.score_rig("tmpr", k, None); res[k] = (o["A"], o["A_in_qualifying"], o["body_ok"], [r["joint"] for r in o["rows"] if not r["A"]])
    return res
if __name__ == "__main__":
    keys = KEYS
    args = [a for a in sys.argv[1:]]
    if "--rigs" in args:
        i = args.index("--rigs"); keys = args[i + 1].split(","); del args[i:i + 2]
    out = {}
    for a in args:
        name, order = a.split("=", 1)
        r = run(order, keys); out[name] = {k: v[:3] for k, v in r.items()}
        dev = sum(r[k][0] for k in ("sky", "rigify", "mixamo") if k in r); held = sum(r[k][0] for k in r if k not in ("sky", "rigify", "mixamo"))
        print("%-22s" % name, " ".join("%s %d" % (k, r[k][0]) for k in keys), "| dev %d held %d all %d" % (dev, held, dev + held), flush=True)
        if "-v" in os.environ.get("EV", ""): 
            for k in keys: print("    ", k, r[k][3])
    json.dump(out, open(L.MY + "evalrules_last.json", "w"), indent=1)
