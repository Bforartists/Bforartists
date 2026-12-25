# What it is: does the coarsest-level size change the plain solve time? (issue #7356) Never saves.
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "bench"))
from common import *
import vh_solve
from benchlib import cases as C, skeleton as SK
case = C.load("biped_light")
reset()
arm = SK.build_armature(case["bones"])
ob = mesh("b", case["pieces"][0].co, case["pieces"][0].faces)
s = ring_heat.Session([ob], arm, dict(ring=False))
rows = {}
for size in (300, 1500, 300, 1500):
    vh_solve.COARSEST = size
    t = time.perf_counter(); c = time.process_time()
    f = s.solve_natural()
    rows.setdefault(size, []).append(dict(wall=time.perf_counter() - t, cpu=time.process_time() - c, diff=float(np.abs(f - s.w0).max())))
print(rows)
save_json("speed_coarsest.json", rows)
