# SPDX-License-Identifier: GPL-2.0-or-later
"""Probe: where does a cold limb search spend its time (cProfile), on the 198k sculpt's proxy. Headless."""
import sys, os, cProfile, pstats, io
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import numpy as np
from bfa_rigging import limb
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "Arm-Sculpt-CC0.blend"))
o = bpy.data.objects[args()[0]]
dg = bpy.context.evaluated_depsgraph_get()
c = limb.LimbCache(dg, o)
p = c.M @ Vector(c.co[1234])
def one():
    c.reset()
    return limb.find_limb(c, 0, p, part="arm", max_radius=0.3)
r = one(); print("search ms", r["ms"], r["ok"], r["patch_verts"])
pr = cProfile.Profile(); pr.enable(); one(); pr.disable()
s = io.StringIO(); pstats.Stats(pr, stream=s).sort_stats("cumtime").print_stats(14); print(s.getvalue()[:3000])
