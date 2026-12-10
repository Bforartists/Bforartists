"""V51: the 18 scenarios of the builder's stage 2, through the rig: per scenario the worst over its drags (E: over drags and kinds), v5 against v5.1. usage: s2table.py <before label> <after label>"""
import json, os, sys
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_1/results/"); B, A = sys.argv[1], sys.argv[2]
def load(lab, kind, su):
    f = W + f"s2_{lab}_{kind}/s2_{kind}_{su}.json"; return json.load(open(f))["results"] if os.path.exists(f) else {}
def agg(rows, sol):
    r = [x for x in rows if x["solver"] == sol]
    return dict(miss=max(x["miss_rig_mm"] for x in r), pin=max(x["pin_rig_max_mm"] for x in r), free=max(x["free_move_max_mm"] for x in r), step=sorted(x["ms_step_median"] for x in r)[len(r) // 2], n=len(r))
print("| scenario | rig | puppet target miss mm (v5 -> v5.1) | puppet pins moved mm | puppet free parts mm | old solver miss / pins / free (v5 -> v5.1) |"); print("| --- | --- | --- | --- | --- | --- |")
bad = []
for sc in ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8"] + ["N%d" % i for i in range(1, 11)] + ["E1", "E2", "E2b", "E3", "E4", "E4b", "E5"]:
    for kind in ("plain", "rigify"):
        su = sc[0]; b = load(B, kind, su).get(sc if su != "E" else "E", []); a = load(A, kind, su).get(sc if su != "E" else "E", [])
        if su == "E": b = [x for x in b if x["case"] == sc]; a = [x for x in a if x["case"] == sc]
        if not b or not a: continue
        pb, pa, ob, oa = agg(b, "puppet"), agg(a, "puppet"), agg(b, "old"), agg(a, "old")
        print("| %s | %s | %.1f -> %.1f | %.2f -> %.2f | %.0f -> %.0f | %.1f/%.2f/%.0f -> %.1f/%.2f/%.0f |" % (sc, kind, pb["miss"], pa["miss"], pb["pin"], pa["pin"], pb["free"], pa["free"], ob["miss"], ob["pin"], ob["free"], oa["miss"], oa["pin"], oa["free"]))
        if pa["miss"] - pb["miss"] > 3 or pa["pin"] - pb["pin"] > 0.5 or pa["free"] - pb["free"] > 30: bad.append((sc, kind, pb, pa))
print("\nworse by more than 3 mm miss, 0.5 mm pins or 30 mm free parts:")
for sc, kind, pb, pa in bad: print(" ", sc, kind, {k: (round(pb[k], 1), round(pa[k], 1)) for k in ("miss", "pin", "free")})
