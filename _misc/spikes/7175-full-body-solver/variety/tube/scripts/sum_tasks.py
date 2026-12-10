import json, sys, numpy as np
def load(s, tag="base"): return json.load(open((__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/results/tasks_%s_%s.json") % (s, tag)))
def table(s, tag="base", md=False):
    d = load(s, tag); rows = []
    for t in d["tasks"]:
        dr = t["drags"]
        g = lambda k: [x[k] for x in dr]
        pops = sum(g("pops")); pin = sum(g("pops_in_reach")); pout = sum(g("pops_out")); plag = sum(g("pops_lag"))
        popmax_in = max(g("pop_max_in_reach")); popmax = max(g("pop_max_mm")); popdeg = max(g("pop_max_deg"))
        slip = max(g("slip_max_mm")); sliprel = max(g("slip_release_mm")); miss = [x["miss_release_mm"] for x in dr]
        un = max(g("untouched_moved_mm")); sm = max(x["step_ms"]["median"] for x in dr); sp = max(x["step_ms"]["p95"] for x in dr); sx = max(x["step_ms"]["max"] for x in dr)
        lag95 = max(x["lag_ms"]["p95"] for x in dr); lagmax = max(x["lag_ms"]["max"] for x in dr); beh = max(x["behind_live_mm"]["p95"] for x in dr)
        gap = max(x["rig_gap_frame_max_mm"] for x in dr); rounds = max(x["write_rounds"]["max"] for x in dr); relm = max(g("release_ms"))
        vx = max((x["shown_vs_exact"] or {}).get("max", 0) for x in dr); unf = sum(len(x["unfollowed"] or []) for x in dr)
        rows.append((t["task"], t["route"], len(dr), pops, pin, pout, plag, popmax_in, popmax, popdeg, slip, sliprel, miss, un, sm, sp, sx, lag95, lagmax, beh, gap, rounds, relm, vx, unf))
    return d, rows
if __name__ == "__main__":
    for s in sys.argv[1:]:
        d, rows = table(s)
        print("==", s, "roles", d["roles"])
        print("task                                            rt n pops(in/out/lag) maxIn maxAll deg | slipMax slipRel | miss per drag | untouched | step ms med/p95/max | lag p95/max behind95mm | rigGap rounds rel_ms vsExact unf")
        for r in rows:
            print("%-47s %s %d %3d(%d/%d/%d) %5.0f %5.0f %4.0f | %5.2f %5.2f | %s | %5.0f | %4.1f/%4.1f/%5.1f | %5.0f/%5.0f %5.0f | %.3f %d %4.0f %5.1f %d" % (r[0][:47], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9], r[10], r[11], " ".join("%.0f" % m for m in r[12]), r[13], r[14], r[15], r[16], r[17], r[18], r[19], r[20], r[21], r[22], r[23], r[24]))
