"""How many frames does one refill evaluate (invalidate_all, then tick until nothing is pending)? Armature active in Pose Mode. -- <walk|rigify> <tag>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *

kind, tag = args()[0], args()[1]
rows = Rows("s2_refill %s [%s]" % (kind, tag))
sc, arm, pg, sp = launch_like(kind)
fill_all()
for rnd in range(3):
    RT.cache.invalidate_all("probe")
    RT.last_update = 0.0
    s0 = RT.cache.stats["frames_filled"]; t0 = RT.cache.stats["fill_time"]
    ticks = 0
    hist = []
    for _ in range(400):
        RT.tick()
        ticks += 1
        p = RT.cache.pending()
        hist.append(len(p))
        if not p:
            break
    rows("round %d: %d ticks, %d frames evaluated, %.1f ms; pending per tick (first 12) %s; window %s; meshes %s"
         % (rnd, ticks, RT.cache.stats["frames_filled"] - s0, (RT.cache.stats["fill_time"] - t0) * 1e3, hist[:12], RT.cache.window,
            {n: sorted(f for f, v in m.valid.items() if v) for n, m in RT.cache.meshes.items()}), RT.cache.stats["frames_filled"] - s0 <= 2 * (RT.cache.window[1] - RT.cache.window[0] + 1))
rows.done("s2_refill_%s_%s" % (kind, tag))
pg.enabled = False
MV.unregister()
