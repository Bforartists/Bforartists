"""compare rv51 feel/revisit/cross results of two versions: usage feelcmp.py <dirA> <dirB> (par_a52 par_a53)"""
import sys, json
def load(d, k): return json.load(open("%s/rv51_%s_fee.json" % (d, k)))
for k in ("plain", "rigify"):
    A, B = load(sys.argv[1], k), load(sys.argv[2], k)
    print("==", k)
    def agg(D):
        pops = sum(r["n_pops"] for r in D["feel"]); ret = [e["rig_mm"] for r in D["feel"] for e in r["return_err"]]
        gap = max((r["rig_vs_solver"]["max"] if isinstance(r.get("rig_vs_solver"), dict) and "max" in r["rig_vs_solver"] else 0) for r in D["feel"])
        pm = max((p.get("jump_mm", 0) for r in D["feel"] for p in (r.get("pops") or [])), default=0)
        return pops, sum(1 for x in ret if x > 2.0), len(ret), max(ret), gap, pm
    a, b = agg(A), agg(B)
    print("  feel: pops %d -> %d | revisits > 2 mm %d/%d -> %d/%d | worst revisit %.1f -> %.1f mm | rig-vs-solver gap max %.2f -> %.2f | worst pop %.0f -> %.0f mm" % (a[0], b[0], a[1], a[2], b[1], b[2], a[3], b[3], a[4], b[4], a[5], b[5]))
    ia = {(r["case"], r["path"]): r for r in A["feel"]}; worse = []
    for r in B["feel"]:
        x = ia.get((r["case"], r["path"]))
        if not x: continue
        ra = max([e["rig_mm"] for e in x["return_err"]] or [0]); rb = max([e["rig_mm"] for e in r["return_err"]] or [0])
        if rb > ra + 2 or r["n_pops"] > x["n_pops"] + 1: worse.append("%s/%s pops %d->%d revisit %.1f->%.1f" % (r["case"], r["path"], x["n_pops"], r["n_pops"], ra, rb))
    print("  worse feel lines (revisit +2 mm or pops +2):", len(worse)); [print("    ", w) for w in worse[:14]]
    for key in ("revisit",):
        for D, lab in ((A, "A"), (B, "B")):
            v = D.get(key); print("  ", key, lab, (json.dumps(v)[:260] if v is not None else None))
    ca = {(r["pins"], r["direction"], r["step_mm"]): r for r in A["cross"]}
    print("  cross worst jump (mm) v-A -> v-B per pins/dir/step >= 2.5:", [(r["pins"][:4], r["direction"][:6], r["step_mm"], round(ca[(r["pins"], r["direction"], r["step_mm"])]["worst_jump_mm"]), round(r["worst_jump_mm"])) for r in B["cross"] if r["step_mm"] >= 2.5 and (ca[(r["pins"], r["direction"], r["step_mm"])]["worst_jump_mm"] > 30 or r["worst_jump_mm"] > 30)])
