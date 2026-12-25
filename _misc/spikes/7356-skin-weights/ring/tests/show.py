# What it is: print the character results of real.py compactly (issue #7356). Read only, any Python 3.
import json, os, sys
root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")
for c in sys.argv[1:]:
    d = json.load(open(os.path.join(root, "real_%s.json" % c)))
    print(c, d["points"], d["bones"])
    for k in ["today", "core", "ring 0.25", "ring 0.5", "ring 1", "ring 2", "ring 4"]:
        v = d[k]
        print("  %-9s" % k, " ".join("%s %.2f/%.1f" % (p, q["worst_stretch"], q["volume_mean_abs"] or 0)
              for p, q in v["poses"].items()), "wrong %.2f" % v["wrong_part_pct"],
              {a: round(b, 2) for a, b in v["unrelated"].items()})
    s = d["session"]
    print("  session %.2fs" % s["seconds"], {k: round(v, 2) for k, v in s["stages"].items()}, "cubes", s["cubes"],
          "mm %.1f" % s["cube_mm"], "field MB %.0f" % s["field_mb"], "sumerr %.5f" % d["field_sum_error_max"],
          "range", [round(x, 4) for x in d["field_range"]])
    print("  radius", d["radius_m"], "coarse", d["coarse"])
    for b, rows in d["drag"].items():
        for f, v in rows.items():
            print("  drag %s x%s cold %.2f warm %.2f local %.3f (solve %.3f) next %.3f cols %d unk %d field_diff %.4f pts>5%% %d changed %d" % (
                b, f, v["all_bones_cold_s"], v["all_bones_warm_s"], v["local"]["total_s"], v["local"]["solve_s"],
                v["local_next_move"]["total_s"], v["local"]["columns"], v["local"]["unknowns"], v["field_diff_max"],
                v["local_vs_cold_points_over_5pct"], v["changed_by_drag_points"]))
