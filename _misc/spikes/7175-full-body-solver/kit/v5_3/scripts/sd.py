"""short per-drag summary of r_*.json from rv53r.py tasks. usage: python sd.py file.json [file2.json ...]"""
import sys, json
for f in sys.argv[1:]:
    d = json.load(open(f)); print("==", f.split("/")[-1], d["kind"], d["ver"])
    tot = dict(pops=0, lag=0, att=0, mm=0, ev=0, over=0.0, pend=0.0)
    for t in d["tasks"]:
        for i, g in enumerate(t["drags"]):
            sm = g["step_ms"]
            print("%-4s %s %d %-13s lag %6.0f/%5.0f ms (att %6.0f) lagmm %5.1f | pops %2d (%d/%d/%d) max %4.0f | miss %5.1f free %5.1f chest %5.1f hips %5.1f | step %5.1f/%5.1f/%5.1f pend %.2f >33 %.2f slip %.2f rj %.2f" % (
                t["task"].split()[0], t["route"], i, g["dragged"][:13], g["lag_ms_max"], g["lag_ms_p95"], g["lag_att_ms_max"], g["lag_mm_max"], g["pops"], g["pops_in_reach"], g["pops_out"], g["pops_lag"], g["pop_max_mm"], g["miss_release_mm"], g["free_moved_mm"], g["chest_moved_mm"], g["hips_moved_mm"], sm["median"], sm["p95"], sm["max"], g["pending_frac"], g["over33_frac"], g["slip_max_mm"], g["release_jump_mm"]))
