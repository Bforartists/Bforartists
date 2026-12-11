import json, os
for k in ("plain", "rigify", "tentacle"):
    for V in "BC":
        f = "out/c7%s_%s/c7_%s_new.json" % (V, k, k)
        if not os.path.exists(f): continue
        rows = json.load(open(f))["rows"]; print("=== %s %s (cw of 30 deg sweep; 0 = nothing happened)" % (k, V))
        for fill in (0.75, 2.25, 4.5):
            rr = [r for r in rows if r["fill"] == fill]
            vals = lambda r: r["cw_orient"]   # rotation of the joint about the view axis (the screen angle of a foreshortened bone in a strong perspective is not the rotation angle)
            dead = sum(1 for r in rr if abs(vals(r)) < 3.0); ok = sum(1 for r in rr if abs(vals(r) - 30) <= 6)
            print("  zoom %.2fx (character %d px): %d presses, %d within 6 deg of 30, %d did nothing (|turn|<3)" % (fill, fill * 900, len(rr), ok, dead))
