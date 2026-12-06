"""Review: where in D2 do M2's pins give way, and does a converged solve (many iterations) hold them?"""
import sys, os
import numpy as np
SP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SP)
from drags import *
from solvers import *
S = Skel(); ix = S.idx
sol = M2DLS(S, vec=True)
pins, dj, tg, info, times, iters, poses = run_drag(S, sol, "D2")
pe = np.array([max(np.linalg.norm(p.P[j] - q) for j, q in pins) for p in poses]) * 1e3
reach = np.linalg.norm(tg - S.P0[ix["uarm_R"]], axis=1)
print("arm_len %.3f; steps with pin err > 1 mm: %d; first at step %s; worst %.1f mm at step %d (target %.2f m from rest shoulder)" % (
    info["arm_len"], (pe > 1).sum(), np.argmax(pe > 1) if (pe > 1).any() else None, pe.max(), pe.argmax(), reach[pe.argmax()]))
for k in (20, 40, 60, 80, 100, 120, 150, 180, 220, 260, 299):
    print("  step %3d target dist %.2f m  pin err %.2f mm  iters %d" % (k, reach[k], pe[k], poses[k].iters))
k = int(pe.argmax())
for mi in (15, 50, 200, 1000):
    s2 = M2DLS(S, vec=True, max_iter=mi, tol=1e-12)
    p = s2.solve(poses[k - 1], pins, (dj, tg[k]))
    e = max(np.linalg.norm(p.P[j] - q) for j, q in pins) * 1e3
    print("re-solve worst step from previous pose, max_iter %4d: pin err %.2f mm, hand-target %.0f mm, iters %d" % (mi, e, np.linalg.norm(p.P[dj] - tg[k]) * 1e3, p.iters))
# which pin, and is the body at its limits?
p = poses[k]
for j, q in pins: print("  pin", S.names[j], "%.1f mm" % (np.linalg.norm(p.P[j] - q) * 1e3))
at = [S.names[j] for j in S.dof_joints if (np.any(np.isclose(p.rv[j], S.lo[j], atol=1e-6)) or np.any(np.isclose(p.rv[j], S.hi[j], atol=1e-6)) or
      (S.is_hinge[j] and (np.isclose(p.rv[j] @ S.hinge_axis_loc[j], S.hlo[j], atol=1e-6) or np.isclose(p.rv[j] @ S.hinge_axis_loc[j], S.hhi[j], atol=1e-6))))]
print("  joints at a limit at the worst step:", at)
