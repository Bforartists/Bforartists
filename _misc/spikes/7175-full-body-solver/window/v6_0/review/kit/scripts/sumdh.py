"""REVIEW v6: summary of dh.py battery results. python sumdh.py <label> [<label> ...]  -> per rig table rows (markdown) + per task pops; --tasks prints per task in-reach pops per label"""
import json, sys, glob, os, collections
import numpy as np
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/review/kit/out")
args = [a for a in sys.argv[1:] if not a.startswith("--")]; TASKS = "--tasks" in sys.argv; POPS = "--pops" in sys.argv
RIGS = ["plain", "rigify", "arp", "mixamo", "cloudrig", "rigcreator"]


def load(lb, rg):
    base = lb if os.path.isabs(lb) or ":" in lb else "%s/%s" % (RV, lb)
    f = glob.glob("%s/r_%s_*.json" % (base, rg))
    f = [x for x in f if os.path.basename(x).startswith("r_%s_" % rg)]
    return json.load(open(f[0])) if f else None


def summ(r):
    D = [d for t in r.get("tasks", []) for d in t["drags"]]
    if not D: return None
    pin = [p for d in D for p in d["pops_all"]]
    inr = [p for p in pin if p["where"] == "in reach"]
    fl = collections.defaultdict(list)
    for d in D:
        for k, v in d.get("flex_min", {}).items(): fl[k].append(v)
    elbow_knee = [p for p in inr if any(s in p["joint"] for s in ("ForeArm", "forearm", "Leg", "leg", "shin", "Shin", "hand", "Hand", "foot", "Foot", "elbow", "knee"))]
    return dict(n=len(D), pops=len(pin), inr=len(inr), out=sum(1 for p in pin if p["where"] == "out of reach"), lag=sum(1 for p in pin if p["where"] == "lagging"),
                worst=max([p["mm"] for p in pin], default=0), worst_in=max([p["mm"] for p in inr], default=0), sum_in=round(sum(p["mm"] for p in inr), 0),
                slip=max(d["slip_max_mm"] for d in D), miss_med=float(np.median([d["miss_release_mm"] for d in D])), miss_max=max(d["miss_release_mm"] for d in D),
                unf=sum(len(d["unfollowed"] or []) for d in D), step_med=float(np.median([d["step_ms"]["median"] for d in D])), step_p95=float(np.percentile([d["step_ms"]["p95"] for d in D], 50)),
                flexmin={k: min(v) for k, v in fl.items()}, limx=max(d.get("limx_max", 0) for d in D), iters=r.get("stats", {}).get("inner_iters"))


if not TASKS:
    print("| rig | run | pops in reach (all) | worst in-reach mm | sum in-reach mm | pin slip mm | miss med / max mm | unfollowed | min flex deg (RElbow, LElbow, RKnee, LKnee) | max limit excess deg | inner iterations |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for rg in RIGS:
        for lb in args:
            r = load(lb, rg)
            if r is None: continue
            s = summ(r)
            if s is None: continue
            fm = ", ".join("%.1f" % s["flexmin"].get(k, float("nan")) for k in ("RElbow", "LElbow", "RKnee", "LKnee"))
            print("| %s | %s | %d (%d) | %.0f | %.0f | %.2f | %.1f / %.0f | %d | %s | %.1f | %s |" % (rg, lb, s["inr"], s["pops"], s["worst_in"], s["sum_in"], s["slip"], s["miss_med"], s["miss_max"], s["unf"], fm, s["limx"], s["iters"]))
else:
    for rg in RIGS:
        rows = collections.OrderedDict()
        for lb in args:
            r = load(lb, rg)
            if r is None: continue
            for t in r["tasks"]:
                k = t["task"].split()[0] + t["route"]
                inr = [p for d in t["drags"] for p in d["pops_all"] if p["where"] == "in reach"]
                fmin = min(min(d["flex_min"].values()) for d in t["drags"])
                rows.setdefault(k, {})[lb] = "%d/%.0f/%.0f" % (len(inr), max([p["mm"] for p in inr], default=0), fmin)
        print("##", rg, "(in-reach pops / worst mm / min flex deg)"); print("| task | " + " | ".join(args) + " |"); print("|---" * (len(args) + 1) + "|")
        for k, v in rows.items(): print("| %s | %s |" % (k, " | ".join(v.get(lb, "-") for lb in args)))
if POPS:
    for rg in RIGS:
        for lb in args:
            r = load(lb, rg)
            if r is None: continue
            c = collections.Counter(); cw = collections.Counter()
            for t in r["tasks"]:
                for d in t["drags"]:
                    for p in d["pops_all"]:
                        if p["where"] == "in reach": c[p["joint"]] += 1; cw[(t["task"].split()[0], p["joint"])] += 1
            print(rg, lb, "in-reach pops by jumping joint:", dict(c.most_common(8)))
