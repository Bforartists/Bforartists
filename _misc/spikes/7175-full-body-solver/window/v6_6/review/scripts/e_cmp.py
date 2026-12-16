"""RV66 reviewer (item E): compare two rp_l.py sim-clock runs (pull2 + tasks). Pulls: max |PP difference| (mm) per pull; tasks: per drag, the numbers that are not timings (ms) compared,
and the pin slip of each side. usage: python e_cmp.py <label A> <label B> [rig ...]"""
import json, sys, numpy as np
A_, B_ = sys.argv[1], sys.argv[2]; rigs = sys.argv[3:] or ["plain", "rigify"]
def load(l, rg): return json.load(open("out/rl/%s/r_%s_v53_%s.json" % (l, rg, rg)))
def leaves(x, p=""):
    if isinstance(x, dict):
        for k, v in x.items(): yield from leaves(v, p + "/" + str(k))
    elif isinstance(x, list):
        for i, v in enumerate(x): yield from leaves(v, p + "[%d]" % i)
    else: yield p, x
TIMING = ("_ms", "ms_", "lag", "wall", "seconds", "over33", "t_still", "dur", "last_move", "/calls")
for rg in rigs:
    a = load(A_, rg); b = load(B_, rg)
    pa = {r["name"]: r for r in a.get("pulls2", [])}; pb = {r["name"]: r for r in b.get("pulls2", [])}
    same = 0; rows = []
    for n in pa:
        if n not in pb: continue
        x = np.array(pa[n]["PP"]); y = np.array(pb[n]["PP"])
        d = float(np.abs(x - y).max()) if x.shape == y.shape else float("nan"); same += (d == 0.0)
        rows.append((n, d, pa[n]["slip_max"], pb[n]["slip_max"], pa[n]["miss_end"], pb[n]["miss_end"], pa[n]["pops"], pb[n]["pops"], pa[n]["pop_max_mm"], pb[n]["pop_max_mm"], pa[n].get("k1_calls"), pb[n].get("k1_calls"), pa[n]["limx_read"], pb[n]["limx_read"]))
    print("== %s pulls: %d of %d bit-identical (PP max diff 0.0)" % (rg, same, len(rows)))
    print("   %-20s %9s | slip A/B | miss_end A/B | pops A/B | popmax A/B | level calls A/B | readback limx A/B" % ("pull", "PPdiff"))
    for r in rows: print("   %-20s %9.4f | %.2f/%.2f | %.1f/%.1f | %d/%d | %.0f/%.0f | %s/%s | %.1f/%.1f" % r)
    ta = a.get("tasks", []); tb = b.get("tasks", []); nd = 0; nsame = 0; worst = []; slipA = 0.0; slipB = 0.0
    for t1, t2 in zip(ta, tb):
        for d1, d2 in zip(t1["drags"], t2["drags"]):
            nd += 1; la = dict(leaves(d1)); lb = dict(leaves(d2)); diff = []
            for k in la:
                if any(s in k for s in TIMING): continue
                u, v = la[k], lb.get(k)
                if isinstance(u, (int, float)) and isinstance(v, (int, float)) and not isinstance(u, bool):
                    if abs(u - v) > 1e-9: diff.append((k, u, v))
                elif u != v: diff.append((k, u, v))
            nsame += (not diff); slipA = max(slipA, d1.get("slip_max_mm", 0.0)); slipB = max(slipB, d2.get("slip_max_mm", 0.0))
            if diff: worst.append((t1["task"][:40], d1["dragged"], len(diff), [(k[-40:], u, v) for k, u, v in diff if "slip" in k or "pops" == k.split("/")[-1] or "miss_release" in k][:4]))
    print("== %s tasks: %d of %d drags identical in every non-timing number; pin slip max A %.3f B %.3f mm" % (rg, nsame, nd, slipA, slipB))
    for w in worst[:40]: print("   ", w)
    print("   level call time A mean/p95 %.1f/%.1f  B %.1f/%.1f ms; staged A %.1f/%.1f B %.1f/%.1f" % (a.get("lvl_calls", {}).get("mean_ms", 0), a.get("lvl_calls", {}).get("p95_ms", 0), b.get("lvl_calls", {}).get("mean_ms", 0), b.get("lvl_calls", {}).get("p95_ms", 0), a["k1_time"]["mean_ms"], a["k1_time"]["p95_ms"], b["k1_time"]["mean_ms"], b["k1_time"]["p95_ms"]))
