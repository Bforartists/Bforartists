"""M52 helper: prints the window-run results of both rigs (results/win_<rig>_*.json) as numbers for the report."""
import json, glob, sys, numpy as np
base = sys.argv[1] if len(sys.argv) > 1 else "results"
for kind in ("plain", "rigify"):
    print("=======", kind)
    allt = []; alls = []; ev = []
    for f in sorted(glob.glob("%s/win_%s_*.json" % (base, kind))):
        r = json.load(open(f)); T = r.get("scenarios", {})
        print("--", f, "error:", r.get("error"), "timeouts:", r.get("timeouts"), "hover:", r.get("hover_works"))
        for d in r.get("drags", []):
            pass
        print("   step_ms", {k: (round(v, 1) if v else v) for k, v in r["step_ms"].items()}, "settle_ms", r.get("settle_ms"))
        for k in T:
            s = T[k]
            def short(o, n=700): return json.dumps(o, default=str)[:n]
            if k in ("s14",):
                for nm, v in s.items():
                    print("  s14", nm, {a: (round(v[a], 1) if isinstance(v[a], float) else v[a]) for a in ("step_median_ms", "settle_calls", "n_ticks", "settle_median_ms", "settle_worst_ms", "worst_tick_ms_call", "final_miss_mm", "worst_jump_any_sample_mm", "worst_distance_increase_mm", "unfollowed")})
                    print("      dist", v["dist_series_mm"]); print("      t_ms", [x["t_ms"] for x in v["samples"]]); print("      jump", [x["max_joint_jump_mm"] for x in v["samples"]])
            elif k == "s15":
                for nm, v in s.items(): print("  s15", nm, {a: (round(v[a], 1) if isinstance(v[a], float) else v[a]) for a in ("n_moves", "step_median_ms", "step_p95_ms", "step_worst_ms", "settle_calls", "settle_median_ms", "settle_worst_ms", "substeps_per_step_median", "substeps_max", "pops", "worst_jump_mm", "rounds_max", "unfollowed")})
            elif k in ("s16", "s17"):
                for nm, v in (s.items() if k == "s16" else [("flick", s["flick"])]):
                    print(" ", k, nm, {a: (round(v[a], 2) if isinstance(v[a], float) else v[a]) for a in ("pending_when_esc_or_release", "n_ticks", "final_miss_mm", "release_wall_ms", "cancelled", "esc_restores", "unfollowed") if a in v})
                if k == "s17": print("    ctrl_z", s["ctrl_z_returns_to_start"])
            else: print("  ", k, short(s, 1500))
