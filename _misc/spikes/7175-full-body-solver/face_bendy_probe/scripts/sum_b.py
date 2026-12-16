import json, sys
for w in sys.argv[1:]:
    r = json.load(open("out/bendy_%s/res_%s.json" % (w, w))); print("=====", w, "joints", r["n_joints"], "rest gap", {k: round(v, 2) for k, v in r["rest_gap_mm"].items()})
    for k, v in r.items():
        if not isinstance(v, dict) or k == "rest_gap_mm" or k == "segments": continue
        if "error" in v: print(k, "ERROR", v["error"]); continue
        if v.get("hit_ok") is False: print(k, "NO HIT"); continue
        if "joint" in v and "plan" in v:   # skin
            print("%-34s SKIN j=%s plan=%s asked %.0f moved %.1f miss %.1f gap@v %.1f(rest %.1f) ms %.1f/%.1f/%.1f pins %s others %s" % (k, v["joint"], v["plan"], v["asked_mm"], v["mesh_moved_mm"], v["miss_mm"], v["gap_after_mm"]["at_tracked"], v["gap_after_mm"]["at_tracked_rest"], v["step_ms_med"], v["step_ms_p95"], v["step_ms_max"], {a: round(b, 1) for a, b in v["pins"].items()}, {a: b for a, b in v["what_moved_mm"].items() if b > 1}))
        else:
            print("%-34s JOINT asked %.0f moved %.1f miss %.1f solvermiss %.1f gapmax %.1f p95 %.1f ms %.1f/%.1f/%.1f pins %s moved %s seglen %s" % (k, v["target_offset_mm"], v["moved_mm"], v["miss_mm"], v["solver_miss_mm"], v["gap_after_mm"]["max"], v["gap_after_mm"]["p95"], v["step_ms_med"], v["step_ms_p95"], v["step_ms_max"], {a: round(b, 1) for a, b in v["pins"].items()}, {a: b for a, b in v["what_moved_mm"].items() if b > 1}, v["seg_len_change_mm"]))
            print("      gap@mid", {a: round(b, 1) for a, b in v["gap_after_mm"]["at_mid"].items()}, "rest", {a: round(b, 1) for a, b in v["gap_after_mm"]["at_mid_rest"].items()}, "mid drift", {a: round(b, 1) for a, b in v["mid_vertex_drift_mm"].items()})
