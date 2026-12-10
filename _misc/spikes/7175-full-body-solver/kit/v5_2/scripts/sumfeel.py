import json, sys, glob
for f in sys.argv[1:]:
    d = json.load(open(f)); print("#####", f.split("/")[-1], d.get("puppet_sha"))
    for key in ("feel", "long"):
        for r in d.get(key, []):
            ret = [x.get("rig_mm") for x in r.get("return_err", r.get("revisits", []))]
            print("%-30s %-8s rat p95 %5.2f max %6.2f | deg %5.2f | still %5.2f | slip %5.2f | gap %5.2f | ms %5.1f/%5.1f/%6.1f rnd %s | ret %s | pops %d" % (
                r["case"][:30], r.get("path", "long"), r["ratio_moving"]["p95"], r["ratio_moving"]["max"], (r["deg_small_steps"] or {}).get("max", 0), (r["still_change_mm"] or {}).get("max", 0),
                r["slip_mm"]["max"], r["rig_vs_solver_mm"]["max"], r["step_ms"]["median"], r["step_ms"]["p95"], r["step_ms"]["max"], r["rounds"]["max"], ret, r["n_pops"]))
            for p in r["pops"][:2]: print("      pop", p)
