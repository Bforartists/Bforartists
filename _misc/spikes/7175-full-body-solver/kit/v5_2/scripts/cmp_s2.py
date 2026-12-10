"""V51: the builder's 18 scenarios (S1-S8, N1-N10, E1-E5) through the rig, v5 against v5.1. usage: cmp_s2.py <before label> <after label> [md]"""
import json, os, sys
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/puppet-round/")
B, A = sys.argv[1], sys.argv[2]; md = len(sys.argv) > 3
def load(lab, kind, su): 
    f = W + ("v5_1/results/" if lab == "final" else "v5_2/results/") + f"s2_{lab}_{kind}/s2_{kind}_{su}.json"
    return json.load(open(f))["results"] if os.path.exists(f) else {}
rows = []
for kind in ("plain", "rigify"):
    for su in ("S", "N", "E"):
        b = load(B, kind, su); a = load(A, kind, su)
        for sc in b:
            if sc == "E_along" or sc == "api": continue
            rb, ra = b[sc], a.get(sc, [])
            idx = {(r.get("label"), r.get("kind"), r["solver"]): r for r in ra}      # V52: match the lines by key (a run with only one solver column has no old lines)
            for x in rb:
                y = idx.get((x.get("label"), x.get("kind"), x["solver"]))
                if y is None: continue
                key = (kind, sc, x.get("label") or x.get("kind"), x.get("kind", ""), x["solver"])
                rows.append((key, x, y))
def f(r): return (r["miss_rig_mm"], r["pin_rig_max_mm"], r["free_move_max_mm"], r["pin_rot_rig_max_deg"], r["ms_step_median"], r["ms_step_max"])
# old solver: unchanged?
old = [(k, x, y) for k, x, y in rows if k[-1] == "old"]
mx = {m: 0.0 for m in ("miss", "pins", "free", "rot")}
for k, x, y in old:
    a, b = f(x), f(y)
    mx["miss"] = max(mx["miss"], abs(a[0] - b[0])); mx["pins"] = max(mx["pins"], abs(a[1] - b[1])); mx["free"] = max(mx["free"], abs(a[2] - b[2])); mx["rot"] = max(mx["rot"], abs(a[3] - b[3]))
print("OLD solver columns: %d drags, largest difference v5 -> v5.1: miss %.4f mm, pins %.4f mm, free parts %.4f mm, pin rotation %.4f deg" % (len(old), mx["miss"], mx["pins"], mx["free"], mx["rot"]))
pup = [(k, x, y) for k, x, y in rows if k[-1] == "puppet"]
print("PUPPET: %d drags; lines where something got meaningfully worse (miss +3 mm, pins +1 mm, free parts +30 mm) are marked *" % len(pup))
worse = []
for k, x, y in pup:
    a, b = f(x), f(y)
    flag = "*" if (b[0] - a[0] > 3 or b[1] - a[1] > 1 or b[2] - a[2] > 30) else " "
    if flag == "*": worse.append(k)
    if not md or flag == "*" or "N10" in k[1] or k[1] in ("S1", "S6", "N9"):
        print("%s %-6s %-4s %-26s %-9s miss %7.1f -> %7.1f | pins %5.2f -> %5.2f | free %6.1f -> %6.1f | step ms %5.1f -> %5.1f (max %5.1f -> %5.1f)" % (flag, k[0], k[1], str(k[2])[:26], k[3], a[0], b[0], a[1], b[1], a[2], b[2], a[4], b[4], a[5], b[5]))
print("worse:", len(worse))
