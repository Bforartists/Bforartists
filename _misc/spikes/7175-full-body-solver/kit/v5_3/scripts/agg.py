"""aggregate r_*.json (rv53r tasks) over all drags: usage agg.py file.json ... ; prints one line per file"""
import sys, json, numpy as np
rows = []
for f in sys.argv[1:]:
    d = json.load(open(f)); G = [(t["task"].split()[0], t["route"], i, g) for t in d["tasks"] for i, g in enumerate(t["drags"])]
    n = len(G)
    pops = [sum(g["pops"] for *_, g in G), sum(g["pops_in_reach"] for *_, g in G), sum(g["pops_out"] for *_, g in G), sum(g["pops_lag"] for *_, g in G)]
    big10 = 0; big30 = 0
    for *_, g in G:
        for p in g["pop_list"]:
            pass
    lag = np.array([g["lag_ms_max"] for *_, g in G]); att = np.array([g["lag_att_ms_max"] for *_, g in G]); lmm = np.array([g["lag_mm_max"] for *_, g in G])
    st = np.array([g["step_ms"]["median"] for *_, g in G]); st95 = np.array([g["step_ms"]["p95"] for *_, g in G]); stm = np.array([g["step_ms"]["max"] for *_, g in G])
    pend = np.mean([g["pending_frac"] for *_, g in G]); o33 = np.mean([g["over33_frac"] for *_, g in G])
    print("%-34s drags %d | pops %3d (in %3d out %3d lag %3d) | lag strict max %5.0f n>100 %2d, att max %5.0f n>100 %2d | lag mm max %5.0f | step med %.1f p95(med of) %.1f worst %.1f | pend %.2f >33 %.2f | worst miss %.0f release_jump max %.2f slip max %.2f" % (
        f.split("/")[-1][:34], n, *pops, lag.max(), (lag > 100).sum(), att.max(), (att > 100).sum(), lmm.max(), np.median(st), np.median(st95), stm.max(), pend, o33,
        max(g["miss_release_mm"] for *_, g in G), max(g["release_jump_mm"] for *_, g in G), max(g["slip_max_mm"] for *_, g in G)))
