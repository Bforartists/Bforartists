"""Aggregate numbers per task and per variant from the r_*_tasks.json files. usage: python aggq.py <variant dir>[,<dir>...]   -> markdown tables on stdout"""
import sys, json, numpy as np
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/quadruped/out/")
for v in sys.argv[1].split(","):
    import glob
    f = glob.glob(W + v + "/r_*_tasks.json")[0]; d = json.load(open(f))
    print("\n### variant %s (%s)\n" % (v, d["map"].split("/")[-1]))
    print("| task | drags | pops (in reach / out / lagging) | worst pop mm / deg | slip max mm | miss at release mm (drag1..n, route A) | untouched body max mm | step ms 50/95/max | lag ms median (>100 ms) | behind mouse mm | rig-vs-solver gap max mm | rounds | bend flips |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    tasks = {}
    for t in d["tasks"]: tasks.setdefault(t["task"], []).append(t)
    allstep = []; allpops = 0
    for name, ts in tasks.items():
        G = [g for t in ts for g in t["drags"]]
        pops = sum(g["pops"] for g in G); inr = sum(g["pops_in_reach"] for g in G); out = sum(g["pops_out"] for g in G); lag = sum(g["pops_lag"] for g in G)
        wmm = max(g["pop_max_mm"] for g in G); wdeg = max(g["pop_max_deg"] for g in G); slip = max(g["slip_max_mm"] for g in G)
        A = [g for g in ts[0]["drags"]]; miss = "/".join("%.0f" % g["miss_release_mm"] if g["miss_release_mm"] >= 10 else "%.1f" % g["miss_release_mm"] for g in A)
        unt = max(g["free_moved_mm"] for g in G); st = [g["step_ms"] for g in G]
        s50 = np.median([s["median"] for s in st]); s95 = np.median([s["p95"] for s in st]); smax = max(s["max"] for s in st)
        lg = np.median([g["lag_ms"]["median"] for g in G]); l100 = sum(g["lag_over100"] for g in G); bl = max(g["behind_live_mm"]["median"] for g in G)
        gap = max(g["gap_frames_mm"]["max"] for g in G); rnd = max(g["rounds"]["max"] for g in G)
        flips = {}
        for g in G:
            for k, b in g["bend"].items():
                if b["opposite_frames"]: flips[k] = flips.get(k, 0) + b["opposite_frames"]
        unf = [g["unfollowed"] for g in G if g["unfollowed"]]
        print("| %s | %d | %d (%d / %d / %d) | %.0f / %.1f | %.2f | %s | %.0f | %.1f / %.1f / %.1f | %.0f (%d) | %.1f | %.2f | %d | %s%s |" % (name, len(G), pops, inr, out, lag, wmm, wdeg, slip, miss, unt, s50, s95, smax, lg, l100, bl, gap, rnd, ",".join("%s:%d" % kv for kv in flips.items()) or "-", (" UNFOLLOWED" if unf else "")))
        allstep += [x for g in G for x in [g["step_ms"]["median"]]]; allpops += pops
    print("\nall drags: step median of medians %.1f ms, total pops %d" % (np.median(allstep), allpops))
