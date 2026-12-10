"""V52: markdown before/after tables from battery directories: python tables52.py <before label> <after label>  (out/<label>_plain, out/<label>_rigify)"""
import sys, glob, json, numpy as np
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_2/scripts"))
import tab52, sumtests as ST
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_2/out/")
B, A = sys.argv[1], sys.argv[2]
def feelrows(od):
    rows = []
    for f in glob.glob(W + od + "/rv51_*.json"):
        rows += json.load(open(f)).get("feel", [])
    return rows
def feel_tab(od):
    rows = feelrows(od); raw = tab52.load(W + od, "feel"); out = {}
    for pth in ("erratic", "flick", "jumps", "slow"):
        rs = [r for r in rows if r["path"] == pth]
        bad = tot = 0; worst = 0.0; wdeg = 0.0
        for k, a in raw.items():
            if not k.endswith("|" + pth): continue
            m = a["mouse"]; j = a["jump"]; dg = a["deg"]; sel = m <= 50; b = sel & ((j > np.maximum(5 * m, 3.0)) | (dg > 4.0)); bad += int(b.sum()); tot += int(sel.sum())
            mv = sel & (m > 0.05); worst = max(worst, float(np.max(np.where(mv, j / np.maximum(m, 1e-9), 0)))); wdeg = max(wdeg, float(dg[m <= 10].max()) if (m <= 10).any() else 0)
        rev = [x["rig_mm"] for r in rs for x in r["return_err"]]
        out[pth] = dict(runs=len(rs), runs_pop=sum(1 for r in rs if r["n_pops"]), pops=sum(r["n_pops"] for r in rs), bad=bad, tot=tot, worst_ratio=worst, worst_deg=wdeg, rev_bad=sum(1 for x in rev if x > 2), rev_n=len(rev), rev_worst=max(rev or [0]),
                        worst_pop=max([p["jump_mm"] for r in rs for p in r["pops"]] or [0]))
    return out
for kind in ("plain", "rigify"):
    print("\n### %s: feel (18 cases x 4 paths)" % kind)
    fb, fa = feel_tab(B + "_" + kind), feel_tab(A + "_" + kind)
    print("| path | pops (review rule) before -> after | strict-rule bad moves | runs with a pop | worst pop mm | worst jump/mouse | revisits > 2 mm | worst revisit mm |"); print("|---|---|---|---|---|---|---|---|")
    for pth in ("erratic", "flick", "jumps", "slow"):
        b, a = fb[pth], fa[pth]
        print("| %s | %d -> %d | %d -> %d of %d | %d -> %d of %d | %.1f -> %.1f | %.1f -> %.1f | %d -> %d of %d | %.1f -> %.1f |" % (pth, b["pops"], a["pops"], b["bad"], a["bad"], a["tot"], b["runs_pop"], a["runs_pop"], a["runs"], b["worst_pop"], a["worst_pop"], b["worst_ratio"], a["worst_ratio"], b["rev_bad"], a["rev_bad"], a["rev_n"], b["rev_worst"], a["rev_worst"]))
    for nm in ("walk", "long"):
        for lab, od in (("before (v5.1)", B + "_" + kind), ("after (v5.2)", A + "_" + kind)):
            print("\n%s, %s" % (nm, lab)); print(tab52.table(W + od, nm))
