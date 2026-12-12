# RK1: debug wrapper: prints, per PuppetStaged.solve call, the largest ball/hinge box excess of the returned pose (deg), whether the K1 path ran, a0, and the ref's own excess
import sys, os, numpy as np
CODE = os.environ["PUPPET_CODE"].replace("\\", "/"); sys.path.insert(0, CODE + "/solver"); sys.path.insert(0, CODE)
import solve_puppet as SPm
def exc(S, rv):
    best = (0.0, -1)
    for j in S.dof_joints:
        if S.is_hinge[j]: a = float(rv[j] @ S.hinge_axis_loc[j]); e = max(0.0, a - S.hhi[j], S.hlo[j] - a)
        else: e = float(np.max(np.maximum(rv[j] - S.hi[j], S.lo[j] - rv[j]).clip(0.0)))
        if e > best[0]: best = (e, j)
    return np.degrees(best[0]), (S.names[best[1]].split(":")[-1] if best[1] >= 0 else "")
_s0 = SPm.PuppetStaged.solve; N = [0]
def _s(self, pose, pins, drag, ref=None, **k):
    o = _s0(self, pose, pins, drag, ref=ref, **k); N[0] += 1
    e, j = exc(self.S, o.rv); er = exc(self.S, ref.rv) if ref is not None else (0, "")
    st = self.last.get("stage"); its = self.last.get("iters")
    if e > 0.5 or er[0] > 0.5: print("DBGLIM call %d exc %.2f %s ref_exc %.2f %s stage %s iters %s final %s" % (N[0], e, j, er[0], er[1], st, its, k.get("final")), flush=True)
    return o
SPm.PuppetStaged.solve = _s
exec(compile(open(os.path.dirname(os.path.abspath(__file__)) + "/rp63.py").read(), "rp63.py", "exec"))
