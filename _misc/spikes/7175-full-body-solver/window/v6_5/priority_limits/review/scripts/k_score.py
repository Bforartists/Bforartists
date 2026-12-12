# K1: k_score.py <base> <cfg> [-v]  score of one run against OFF per pull and metric with the review's tolerances (3 mm per-step maxima, 5 mm miss, pops 0, slip 0.1 mm) plus the extra metrics of this spike.
import sys, json, numpy as np
sys.path.insert(0, "scripts"); import sum2
TOL = dict(head=3.0, hand=3.0, foot=3.0, pops=0, miss_end=5.0, slip=0.1)
def extra(r):
    """early: the largest head / free hand / free foot step in the 8 mouse steps after the limb hits its limit; smooth: the largest increase of the head step from one mouse step to the next after the limit"""
    L = r["limit_step"] or 0; W = r["watch"]; early = 0.0; sm = 0.0
    for k, v in W.items():
        s = np.array(v["step"]); early = max(early, float(s[L:L + 8].max()) if len(s[L:L + 8]) else 0.0)
    h = np.array(W["HeadTop"]["step"]); a = h[L:]; sm = float(np.max(np.diff(a))) if len(a) > 1 else 0.0
    return dict(early=early, smooth=sm)
def strict(r, m):
    """K1: the spec's order: legs hips < spine < chest < neckhead; arms shoulders < chest < spine < hips; every onset a LATER mouse step than the one before (a group that never starts counts as later)"""
    on = {g: v["onset"] for g, v in r["groups"].items()}; seq = ("hips", "spine", "chest", "neckhead") if r["dragged"] in ("LeftLeg", "LeftFoot") else ("shoulders", "chest", "spine", "hips")
    t = [on.get(g) for g in seq if g in on]; t = [10 ** 6 if x is None else x for x in t]
    return all(t[i] < t[i + 1] or (t[i] == t[i + 1] == 10 ** 6) for i in range(len(t) - 1))
def score(base, cfg, verbose=False, rigs=("plain", "rigify")):
    tot = {k: [0, 0] for k in ("same", "ord", "strict", "head", "hand", "foot", "pops", "miss_end", "slip", "early", "smooth")}; worst = []; bad = []; maxhd = 0; maxhdoff = 0
    for rg in rigs:
        B = sum2.load(base, rg); C = sum2.load(cfg, rg)
        for n in B:
            if n not in C or n.startswith("spine") or n == "shin_out": continue
            b = sum2.metrics(B[n]); x = sum2.metrics(C[n]); eb = extra(B[n]); ex = extra(C[n]); b.update(eb); x.update(ex)
            if x["same"] < b["same"]: tot["same"][0] += 1
            elif x["same"] > b["same"]: tot["same"][1] += 1
            sb = strict(B[n], b); sx = strict(C[n], x)
            if sx and not sb: tot["strict"][0] += 1
            elif sb and not sx: tot["strict"][1] += 1
            if x["ordered"] and not b["ordered"]: tot["ord"][0] += 1
            elif b["ordered"] and not x["ordered"]: tot["ord"][1] += 1
            tl = dict(TOL, early=3.0, smooth=3.0)
            for k in ("head", "hand", "foot", "pops", "miss_end", "slip", "early", "smooth"):
                if x[k] < b[k] - tl[k]: tot[k][0] += 1
                elif x[k] > b[k] + tl[k]:
                    tot[k][1] += 1
                    if k in ("pops", "miss_end", "slip"): bad.append("%s.%s %s %.1f>%.1f" % (rg[0], n, k, x[k], b[k]))
                    if k in ("head", "hand"): worst.append("%s.%s %s %.0f>%.0f" % (rg[0], n, k, x[k], b[k]))
            maxhd = max(maxhd, x["head"], x["hand"], x["foot"]); maxhdoff = max(maxhdoff, b["head"], b["hand"], b["foot"])
    return tot, bad, worst, maxhd, maxhdoff
if __name__ == "__main__":
    base = sys.argv[1]
    for c in [a for a in sys.argv[2:] if not a.startswith("-")]:
        tot, bad, worst, mh, mho = score(base, c)
        wt = dict(pops=3, miss_end=3, slip=3); sc = sum(tot[k][0] - wt.get(k, 1) * tot[k][1] for k in tot if k != "foot")
        print("%-6s " % c + " ".join("%s %d/%d" % (k[:5], *tot[k]) for k in tot) + " maxstep %.0f (off %.0f) SCORE %d" % (mh, mho, sc))
        if "-r" in sys.argv:
            for rg in ("plain", "rigify"):
                t2, _, _, m2, _ = score(base, c, rigs=(rg,)); print("   %-6s " % rg + " ".join("%s %d/%d" % (k[:5], *t2[k]) for k in t2) + " maxstep %.0f" % m2)
        if "-v" in sys.argv: print("   worse pops/miss/slip: " + "; ".join(bad)); print("   worse head/hand: " + "; ".join(worst))
