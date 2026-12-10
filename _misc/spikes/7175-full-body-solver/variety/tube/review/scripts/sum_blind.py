"""REVIEW: summary of the blind task runs (out/rv_<S>_blind_<tag>.json). usage: python sum_blind.py T12:base T12:sw1 ..."""
import sys, json, numpy as np
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/review/out/")
rows = []
for a in sys.argv[1:]:
    s, t = a.split(":"); r = json.load(open(RV + "rv_%s_blind_%s.json" % (s, t)))
    D = [d for tk in r["tests"]["blind"] for d in tk["drags"]]
    miss = np.array([d["miss_release_mm"] for d in D])
    per_task = {}
    for tk in r["tests"]["blind"]:
        k = tk["task"].split()[0]; per_task.setdefault(k, []).append(tk)
    print("== %s %s  map=%s solver=%s" % (s, t, r["map"], r["solver_section"]))
    print("drags %d | pops %d (in reach %d, out %d, lag %d) | worst in reach %.0f mm, worst any %.0f mm / %.0f deg | miss median %.1f p75 %.1f max %.0f | slip max %.2f | untouched max %.0f | lag p95 max %.0f ms | step med %.1f worst %.0f ms | gap max %.3f | unfollowed %d | first-frame jump max %.1f | twist end max %.1f"
          % (len(D), sum(d["pops"] for d in D), sum(d["pops_in_reach"] for d in D), sum(d["pops_out"] for d in D), sum(d["pops_lag"] for d in D), max(d["pop_max_in_reach"] for d in D), max(d["pop_max_mm"] for d in D), max(d["pop_max_deg"] for d in D),
             np.median(miss), np.percentile(miss, 75), miss.max(), max(d["slip_max_mm"] for d in D), max(d["untouched_moved_mm"] for d in D), max(d["lag_ms"]["p95"] for d in D), np.median([d["step_ms"]["median"] for d in D]), max(d["step_ms"]["max"] for d in D),
             max(d["rig_gap_frame_max_mm"] for d in D), sum(len(d["unfollowed"] or []) for d in D), max(d["first_frame_jump_mm"] for d in D), max(d["twist_local_max_end"] for d in D)))
    for k, tks in per_task.items():
        line = []
        for tk in tks:
            line.append("%s: miss %s | pops %d (in %d, worst in %.0f) | slip %.2f" % (tk["route"], "/".join("%.0f" % d["miss_release_mm"] for d in tk["drags"]), sum(d["pops"] for d in tk["drags"]), sum(d["pops_in_reach"] for d in tk["drags"]),
                                                                                   max(d["pop_max_in_reach"] for d in tk["drags"]), max(d["slip_max_mm"] for d in tk["drags"])))
        print("  %s  %s" % (k, "   ".join(line)))
