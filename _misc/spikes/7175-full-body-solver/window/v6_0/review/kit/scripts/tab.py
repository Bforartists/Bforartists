import json, glob, os, sys, numpy as np
O = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/review/kit/out"); EO = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v6/review/out")
def L(d, rg):
    f = glob.glob("%s/r_%s_*.json" % (d, rg)); return json.load(open(f[0]))
def S(r):
    D = [d for t in r["tasks"] for d in t["drags"]]; P = [p for d in D for p in d["pops_all"]]; I = [p for p in P if p["where"] == "in reach"]
    return dict(inr=len(I), allp=len(P), worst_in=max([p["mm"] for p in I], default=0), worst=max([p["mm"] for p in P], default=0), slip=max(d["slip_max_mm"] for d in D),
                med=float(np.median([d["miss_release_mm"] for d in D])), mx=max(d["miss_release_mm"] for d in D), unf=sum(len(d["unfollowed"] or []) for d in D), it=r["stats"]["inner_iters"])
def strip(o):
    if isinstance(o, dict): return {k: strip(v) for k, v in o.items() if k not in ("code", "puppet_sha", "solve_sha", "kit_sha", "KIT_SHA", "step_ms", "real_s", "wall_s", "inner_real_s", "samples", "when", "time", "pid", "opt", "out", "stats", "seconds")}
    if isinstance(o, list): return [strip(v) for v in o]
    return o
rigs = ["plain", "rigify", "mixamo", "cloudrig"]
print("| rig | kit | in-reach pops (all) | worst in-reach mm | worst overall mm | pin slip max mm | miss median / max mm | unfollowed | GN iterations |\n|---|---|---|---|---|---|---|---|---|")
for rg in rigs:
    for name, d in (("v5.3", O + "/bud_v53"), ("v6+patch", O + "/bud_patch"), ("v6.1", O + "/bud_v61"), ("(earlier v5.3)", EO + "/bud_v53"), ("(earlier patch pS)", EO + "/bud_pS"), ("(builder v6.1)", (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v6_1/results/bud_final"))):
        s = S(L(d, rg)); print("| %s | %s | %d (%d) | %.0f | %.0f | %.2f | %.1f / %.0f | %d | %d |" % (rg, name, s["inr"], s["allp"], s["worst_in"], s["worst"], s["slip"], s["med"], s["mx"], s["unf"], s["it"]))
print()
for rg in rigs:
    a, b = L(O + "/bud_v61", rg), L(O + "/bud_patch", rg); c, d_ = L(O + "/bud_v53", rg), L(EO + "/bud_v53", rg); e, f = L(O + "/bud_patch", rg), L(EO + "/bud_pS", rg)
    ja = lambda x: json.dumps(strip(x["tasks"]), sort_keys=True)
    print(rg, "v6.1 tasks == patch tasks:", ja(a) == ja(b), "| my v5.3 == earlier v5.3:", ja(c) == ja(d_), "| my patch == earlier pS:", ja(e) == ja(f))
    # raw frames
    for pre in ("raw", "caps"):
        fa = glob.glob("%s/bud_v61/%s_%s_*.npz" % (O, pre, rg)); fb = glob.glob("%s/bud_patch/%s_%s_*.npz" % (O, pre, rg))
        if fa and fb:
            A, B = np.load(fa[0]), np.load(fb[0]); same = set(A.files) == set(B.files) and all(np.array_equal(A[k], B[k]) for k in A.files if A[k].dtype != object)
            print("   ", pre, "npz identical:", same, len(A.files), "arrays")
