# What it is: for every joint: does a ring at 1.5 or 2 times its size free the last core link of a cube that walls or
#   gaps have cut off from the body? Such a cube has nothing to balance, the solver divides by 0 and stops for every
#   bone at once (#7356 review). No solving of rings, only the balance is looked at. Must never: save files.
import os, sys
REV = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); FINAL = os.path.dirname(REV)
sys.path.insert(0, os.path.join(FINAL, "methods")); import controls, vh_ring, vh_solve, volume_weights as VW
sys.path.insert(1, os.path.join(FINAL, "..", "bench")); sys.path.insert(2, os.path.join(FINAL, "tests"))
import numpy as np
from benchlib import cases as C
import worker_shim
controls.Session.solve_natural = lambda self: (setattr(self, "residual", 0.0), np.zeros((self.cubes.n, len(self.bones)), np.float32))[1]
for case in sys.argv[-1].split(","):
    arm, ms = worker_shim.scene(C.load(case)); s = controls.Session(ms, arm, VW.DEFAULTS); R0 = list(s.radii); links = s.cubes.w.sum(1); out = {}
    for f in (1.5, 2.):
        bad = []
        for J, j in enumerate(s.joints):
            r = list(R0); r[J] = f * j["body"]
            K, _ = vh_ring.core_terms(s.centres, s.h, s.joints, s.ties, vh_ring.releases(s.joints, r))
            if ((links + K)[s.heated] <= 0).any(): bad.append(j["name"])
        out[f] = bad
    print("%-22s joints %3d, cut-off cubes with a core link %3d | broken by one ring at 1.5: %d, at 2: %d %s" % (case, len(s.joints), int((links[s.heated] <= 0).sum()), len(out[1.5]), len(out[2.]), out[2.][:8]), flush=True)
