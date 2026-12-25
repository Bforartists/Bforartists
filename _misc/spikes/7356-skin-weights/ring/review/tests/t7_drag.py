# What it is: time and truth of a ring drag on a character (issue #7356 review). Must never: save files.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from realcommon import *
c = Case(sys.argv[-1]); arm, ms = c.build(); t = time.perf_counter(); s = ring_heat.Session(ms, arm, {}); s.write(s.weights()); print("%s: open %.0f s, cubes %d, points %d" % (sys.argv[-1], time.perf_counter()-t, s.cubes.n, len(s.points)))
base, F0 = list(s.radii), s.field.copy()
for name in ("DEF-forearm.L", "DEF-shin.L", "DEF-f_index.02.L", "DEF-upper_arm.L", "DEF-thigh.L", "DEF-spine.003"):
    J = next((i for i, j in enumerate(s.joints) if j["name"] == name), None)
    if J is None: continue
    for f in (.5, 2):
        s.radii, s.field = list(base), F0.copy(); moves = [s.drag(name, base[J]*x)["total_s"] for x in np.linspace(1, f, 7)[1:]]; q, qf = s.weights(), s.field.copy()
        s.radii, s.field = list(base), F0.copy(); s.radii[J] = f*base[J]; t = time.perf_counter(); s.resolve(warm=False); full = time.perf_counter()-t; w = s.weights(); d = np.abs(q-w).sum(1)/2
        print("  %-18s to x%-3g six mouse moves: %.2f to %.2f s, everything cold %.0f s; field differs max %.4f, weights max %.3f, points > 0.05: %d" % (name, f, min(moves), max(moves), full, np.abs(qf-s.field).max(), d.max(), (d > .05).sum()), flush=True)
