# SPDX-License-Identifier: GPL-2.0-or-later
"""Hover cost without a window: the first drop state after a file is opened (pictures read, scene built) and the ones after, over 60 cursor places."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flib import *
register()
out = {}
for n in (512, 1024, 2048):
    firsts, steady = [], []
    for run in range(3):
        T = open_case("perf", "px_%d" % n)
        d = defn("Part Arm")
        J = T["joints"]["arm.L"]
        pts = []
        for i in range(60):
            a, b = list(J.values())[i % 3], list(J.values())[i % 3 + 1]
            pts.append(Vector(a).lerp(Vector(b), 0.2 + 0.6 * ((i * 7) % 10) / 10))
        for i, p in enumerate(pts):
            t0 = time.perf_counter()
            state(d, "arm", *ray(p, T["normal"], T))
            (firsts if i == 0 else steady).append((time.perf_counter() - t0) * 1000)
    out[n] = dict(first_ms=round(float(np.median(firsts)), 1), steady_median_ms=round(float(np.median(steady)), 2), steady_max_ms=round(max(steady), 1))
    print("RES perf %d px: first %s ms, then median %s ms (max %s)" % (n, out[n]["first_ms"], out[n]["steady_median_ms"], out[n]["steady_max_ms"]))
dump("t_perf.json", out)
