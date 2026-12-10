import json, sys
OUT = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5/review/out/")
for k in sys.argv[1:]:
    d = json.load(open(OUT + "rvp_%s_pins.json" % k))
    print("=====", k, d.get("errors"))
    rows = d["pins"]
    for r in rows:
        ex = {kk: r[kk] for kk in ("miss_mm", "pins_moved_max_mm", "max_pin_err_during_mm", "max_jump_deg", "max_jump_joint", "max_jump_move", "max_jump_mm", "max_jump_mm_move", "ms_median", "ms_max", "limit_used_max", "release_jump_mm")}
        ex["joint"] = ex.pop("max_jump_joint").replace("mixamorig:", "")
        for kk, v in r.items():
            if kk not in ex and kk not in ("case", "solver", "moved", "pins_moved_mm", "frozen", "stages", "limit_joint", "frozen_root", "mouse_step_mm", "max_jump_joint"): ex[kk] = v
        print("%-58s %-6s %s" % (r["case"][:58], r["solver"], " ".join("%s=%s" % (a, b) for a, b in ex.items())))
        print("      moved:", " ".join("%s=%s" % (a, b) for a, b in r["moved"].items()), "| stages", r["stages"], "| frozen", len(r["frozen"]), r["frozen_root"])
