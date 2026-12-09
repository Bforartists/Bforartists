"""Does the parent rule depend on bones that are tracked only because they are truth (or guess.py) bones ('extra_tracked')?
For every joint whose pick changes between V1 and P1 (and V0 / P0): the parent used by the rule, and whether it is an extra-tracked bone.
Then: rescore P0/P1 with every extra-tracked bone removed from the parent search (parent = nearest ancestor that is a weighted deform bone)."""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv, rules, truths
lines = []
for base, rule in (("V0 frozen", "P0 parent rule on V0"), ("V1 shape first", "P1 parent rule on V1")):
    for k in rv.KEYS:
        d, _ = rv.load(k); meta = d["meta"]; extra = set(meta.get("extra_tracked", []))
        S, names, par2 = rv.summaries(k)
        pa = rules.picks(k, rules.BASE[base]); pb = rules.picks(k, rules.BASE[rule])
        t = truths.get("orig", k)
        for j in rv.JOINTS:
            tb = rv.map_truth_bone(meta, t[j]["bone"])
            if tb is None or pa.get(tb) == pb.get(tb): continue
            b = names.index(tb); p = par2[b]
            lines.append("%-22s %-8s %-6s %-18s %-16s -> %-16s rule parent %-20s extra-tracked: %s" % (rule, k, j, tb, pa.get(tb), pb.get(tb), names[p] if p >= 0 else None, (names[p] in extra) if p >= 0 else "-"))
txt = "\n".join(lines); print(txt)

# variant: parent search skips extra-tracked bones
import copy
def summaries_noextra(k):
    d, arr = rv.load(k); meta = d["meta"]; extra = set(meta.get("extra_tracked", []))
    D = meta["deform"]; names = [x["name"] for x in D]; dpar = [x["parent"] for x in D]; H = meta["height"]; Hd = np.array([x["head"] for x in D])
    newpar = []
    for i in range(len(D)):
        p = dpar[i]
        while p >= 0 and (names[p] in extra or np.linalg.norm(Hd[p] - Hd[i]) < 0.01 * H): p = dpar[p]
        newpar.append(p)
    return newpar
out = ["\nparent search without extra-tracked bones (A strict, truth orig / rev):"]
for rule in ("P0 parent rule on V0", "P1 parent rule on V1"):
    for tr in ("orig", "rev"):
        tot = 0; per = []
        for k in rv.KEYS:
            d, arr = rv.load(k)
            ent, par2 = rv.entries(k)
            npar = summaries_noextra(k)
            # recompute par_ratio for every entry with the new parent: need the response arrays
            ROT = arr["rot"]; R_ = d["meta"]["responses"]
            L, names, _ = rv.summaries(k)
            c = rules.BASE[rule]
            picks = {}
            for b, l in enumerate(L):
                l2 = []
                for s in l:
                    s = dict(s)
                    # max over the good channels of |rot(parent)| / step, using every rot response of this control/state (upper bound of the rule's value)
                    p = npar[b]
                    if p < 0: s["par_ratio"] = 0.0
                    else:
                        es = ent[b][(s["ctrl"], s["state"])]
                        vals = [float(np.linalg.norm(ROT[e["ri"]][p]) / e["step"]) for e in es if e["abs"] is not None and e["ch"] in s["channels"]]
                        s["par_ratio"] = max(vals) if vals else 0.0
                    l2.append(s)
                best, q = rv.rank(l2, c["order"], par_t=c["par_t"], helper_ax=c["helper"], exclusive=c["excl"])
                picks[names[b]] = best["ctrl"] if best else None
            A, _ = rv.score(k, picks, truths.get(tr, k)); tot += A; per.append("%s %d" % (k, A))
        out.append("  %-22s truth %-5s %s  sum %d" % (rule, tr, " ".join(per), tot))
txt2 = "\n".join(out); print(txt2)
open(rv.REV + "results/leak_check.txt", "w").write(txt + "\n" + txt2 + "\n")
