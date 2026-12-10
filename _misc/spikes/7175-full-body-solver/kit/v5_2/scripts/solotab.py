import json, glob, sys, numpy as np
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_2/out/")
def feel(od):
    rows = []
    for f in glob.glob(W + od + "/rv51_*_feel.json"): rows += json.load(open(f))["feel"]
    return rows
def stress(od):
    rows = []
    for f in glob.glob(W + od + "/rv51_*_stress.json"): rows += json.load(open(f)).get("stress", [])
    return rows
kind = sys.argv[1]
print("### step times (solo, step() API), %s: median / p95 / worst ms per call; v5.1 (full solve) -> v5.2 (anytime)" % kind)
a = feel("solo_s51_" + kind); b = feel("solo_s52_" + kind)
print("| case | path | v5.1 median / p95 / worst | v5.2 median / p95 / worst |"); print("|---|---|---|---|")
bi = {(r["case"], r["path"]): r for r in b}
for r in sorted(a, key=lambda r: (r["case"], r["path"])):
    s = r["step_ms"]; t = bi.get((r["case"], r["path"]))
    if t is None: continue
    u = t["step_ms"]
    print("| %s | %s | %.1f / %.1f / %.0f | %.1f / %.1f / %.0f |" % (r["case"], r["path"], s["median"], s["p95"], s["max"], u["median"], u["p95"], u["max"]))
print("\n### one big move through step(): first call ms (v5.1 = the whole solve)")
sa = {r["case"]: r for r in stress("solo_s51_" + kind)}; sb = {r["case"]: r for r in stress("solo_s52_" + kind)}
print("| case | v5.1 one move ms | v5.2 first call ms | v5.1 40 moves median / max | v5.2 40 moves median / max |"); print("|---|---|---|---|---|")
for k, r in sa.items():
    t = sb.get(k)
    if t: print("| %s | %.0f | %.0f | %.1f / %.0f | %.1f / %.0f |" % (k, r["one_move_ms"], t["one_move_ms"], r["forty_ms"]["median"], r["forty_ms"]["max"], t["forty_ms"]["median"], t["forty_ms"]["max"]))
