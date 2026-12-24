# What it is: how much the "keep a fifth of each core" rule changes the default result (issue #7356). Never saves.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib.util
from realcommon import *
import vh_ring

spec = importlib.util.spec_from_file_location("old", os.path.join(ROOT, "tmp", "vh_ring_before_fix.py"))
old = importlib.util.module_from_spec(spec); spec.loader.exec_module(old)
new = vh_ring.releases
out = {}
for name in ("hand_realistic", "biped_light"):
    c = Case(name)
    rows = []
    for fn in (old.releases, new):
        vh_ring.releases = fn
        arm, meshes = c.build()
        s = ring_heat.Session(meshes, arm, {})
        rows.append(c.ordered(s, s.weights()))
    d = np.abs(rows[0] - rows[1]).sum(1) / 2
    out[name] = dict(max=float(d.max()), mean=float(d.mean()), points_over_5pct=int((d > 0.05).sum()), points=len(d))
    print(name, out[name], flush=True)
save_json("fixcheck.json", out)
