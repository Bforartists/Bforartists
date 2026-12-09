"""Rule catalogue + scoring of all nine rigs under a chosen truth. python rules.py [truth]   (truth: orig | rev)"""
import sys, os, json, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv, truths

DOLL = "ik,carry,pivot,mixed,shape,dof,nmoved,nall,depth,state,pivotv,ratio"
MRB = "carry2,pivot,mixed,shape,ik,dof,nmoved,nall,depth,state,pivotv,ratio"
PRES0 = "present," + rv.V0

def cfg(name, order, mode="abs", par_t=None, helper=None, excl=False, twin=0.01, rel_band=(0.4, 2.5), par_pos=0, par_key="par_ratio"):
    return dict(name=name, order=order, mode=mode, par_t=par_t, helper=helper, excl=excl, twin=twin, rel_band=rel_band, par_pos=par_pos, par_key=par_key)

_S = {}
def S(key, mode, twin, rel_band):
    ck = (key, mode, twin, rel_band)
    if ck not in _S: _S[ck] = rv.summaries(key, mode=mode, twin=twin, rel_band=rel_band)
    return _S[ck]

def picks(key, c):
    L, names, _ = S(key, c["mode"], c["twin"], c["rel_band"])
    out = {}
    for b, l in enumerate(L):
        best, q = rv.rank(l, c["order"], par_t=c["par_t"], helper_ax=c["helper"], exclusive=c["excl"], par_key=c["par_key"], par_pos=c["par_pos"])
        out[names[b]] = best["ctrl"] if best else None
    return out

def run(c, truth="orig", keys=rv.KEYS):
    res = {}
    for k in keys:
        A, rows = rv.score(k, picks(k, c), truths.get(truth, k))
        res[k] = (A, [r for r in rows if not r[4]])
    return res

BASE = {
    "V0 frozen": cfg("V0", rv.V0),
    "V1 shape first": cfg("V1", rv.V1),
    "P0 parent rule on V0": cfg("P0", rv.V0, par_t=0.5, helper=2, excl=True),
    "P1 parent rule on V1": cfg("P1", rv.V1, par_t=0.5, helper=2, excl=True),
    "D doll order": cfg("D", DOLL),
    "C presented first": cfg("C", PRES0),
    "M MrBHead (or-relative + order)": cfg("M", MRB, mode="or_rel"),
    "P+C parent rule, presented first": cfg("PC", PRES0, par_t=0.5, helper=2, excl=True),
    "C+P presented, then parent": cfg("CP", PRES0, par_t=0.5, helper=2, excl=True, par_pos=1),
    "P+D parent rule on doll order": cfg("PD", DOLL, par_t=0.5, helper=2, excl=True),
    "P+M parent rule on MrBHead": cfg("PM", MRB, mode="or_rel", par_t=0.5, helper=2, excl=True),
    "P+M (no 'none')": cfg("PMn", MRB, mode="or_rel", par_t=0.5, helper=2, excl=False),
}

if __name__ == "__main__":
    tr = sys.argv[1] if len(sys.argv) > 1 else "orig"
    lines = ["truth: " + tr, "%-36s " % "rule" + " ".join("%7s" % k for k in rv.KEYS) + "   sum"]
    for n, c in BASE.items():
        r = run(c, tr)
        lines.append("%-36s " % n + " ".join("%7d" % r[k][0] for k in rv.KEYS) + "   %3d" % sum(v[0] for v in r.values()))
        print(lines[-1], flush=True)
    open(rv.REV + "results/rules_%s.txt" % tr, "w").write("\n".join(lines) + "\n")
