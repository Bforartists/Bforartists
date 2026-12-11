import json, os, sys
OUT = "out"; pref = sys.argv[1] if len(sys.argv) > 1 else "c3"
for k in ("plain", "rigify", "tentacle"):
    print("=== %s (%s)" % (k, pref))
    data = {}
    for V in "ABC":
        f = "%s/%s%s_%s/c3_%s_%s.json" % (OUT, pref, V, k, k, "old" if V == "A" else "new")
        if os.path.exists(f): data[V] = json.load(open(f))["rows"]
    if not data: continue
    keys = [(r["bone"], r["cfg"], r["asked"]) for r in next(iter(data.values()))]
    print("%-12s %-9s | %s" % ("bone", "cfg", " | ".join("%s: slip mm, J world turn, par local turn, twist J" % V for V in data)))
    for key in keys:
        cells = []
        for V in data:
            r = next((x for x in data[V] if (x["bone"], x["cfg"], x["asked"]) == key), None)
            cells.append("%8.3f %6.1f %5.2f %6s" % (r["pin_slip_mm"], r["J_world_deg"], r["par_local_deg"], r.get("twist_J_deg", "")) if r else "   -")
        if key[1] in ("pin", "pin+lock"): print("%-12s %-9s | %s" % (key[0], key[1], " | ".join(cells)))
