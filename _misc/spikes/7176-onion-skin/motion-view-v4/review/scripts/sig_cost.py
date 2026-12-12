import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
kind, tag = args()[0], args()[1]
rows = Rows("sig_cost %s [%s]" % (kind, tag))
sc, arm, pg, sp = launch_like(kind)
import motion_view.mv_runtime as RR
t0 = time.perf_counter()
for _ in range(200):
    RR.motion_sig(arm.name)
dt = (time.perf_counter() - t0) / 200 * 1e3
rows("motion_sig of %s (%d bones): %.3f ms per call" % (arm.name, len(arm.pose.bones), dt), dt < 1.0)
rows.done("sig_cost_%s_%s" % (kind, tag))
pg.enabled = False
MV.unregister()
