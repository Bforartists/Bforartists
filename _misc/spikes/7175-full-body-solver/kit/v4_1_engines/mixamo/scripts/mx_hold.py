"""(v4.1 engine run; adapted from the earlier review probe of the same name) """
"""Own loops for the headline rows: drift 200 cycles (no magnet), magnet as a cache, FK fit, IK fit as found, foot hold over keys."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mxlib import *
import time

out = {}
SLVp = R.make_solver("press")


def solve_to(pose, dj, pinned, tgt, steps=6, memory=None, slv=None):
    s = pp.DragSession(R, slv or SLV, "fk", pinned=pinned, memory=memory).press(pose, dj); t0 = pose.P[dj].copy()
    for k in np.linspace(0, 1, steps + 1)[1:]: s.move(t0 + (tgt - t0) * k)
    if memory is not None: memory.commit(dj, s)
    return s


def start(name):
    p = R.rest_pose()
    for part in ([] if name == "rest" else name.split("+")):
        sn, size = part.split(":"); sc_ = R.scenario(sn, float(size), start=p)
        s = pp.DragSession(R, SLVp, "fk", pinned=sc_["pinned"]).press(p, sc_["drag_joint"])
        for t in sc_["targets"]: s.move(t)
        p = s.pose
    return p


def dev(a, b): return float(np.linalg.norm(a.P - b.P, axis=1).max() * 1e3)


JOB = dict(hand=(R.role("hand"), ["foot_L", "foot_R"], FWD * 0.06 * H), hips=(R.role("hips"), ["foot_L", "foot_R"], -UP * 0.04 * H),
           foot=(R.role("foot"), ["foot_R"], (FWD * 0.06 + UP * 0.02) * H), chest=(R.role("chest"), ["foot_L", "foot_R"], (FWD * 0.05 - UP * 0.02) * H))
# ---- foot hold over keys: two crouch poses keyed at 1 and 20, foot slip in between (FK and IK)
hd = {}
for mode in ("fk", "ik"):
    sw = 1.0 if mode == "fk" else 0.0; zero(sw); held = R.joint_world()
    R.reset_pose(None); set_sw(sw)
    mk = lambda off: pp.solve_drag(R, SLV, dict(pinned=["foot_L", "foot_R"], drag_joint=0, targets=np.array([S.P0[0] + off * k for k in np.linspace(0, 1, 40)])), mode=mode)[0]
    pA = mk(LAT * 0.07 * H - UP * 0.05 * H + FWD * 0.03 * H); pB = mk(-LAT * 0.07 * H - UP * 0.10 * H - FWD * 0.03 * H)
    ctr = [it[0] for it in R.plan(mode)]
    zero(sw); R.fit(pA, mode); R.key_controls(ctr, 1, switch_props="all"); R.reset_pose(None); set_sw(sw); R.fit(pB, mode); R.key_controls(ctr, 20, switch_props="all")
    worst = 0.0; wf = None
    for f in range(1, 21):
        sc.frame_set(f); R.vl.update(); P, _ = R.joint_world()
        e = max(np.linalg.norm(P[S.idx[n]] - held[0][S.idx[n]]) * 1e3 for n in ("foot_L", "toe_L", "foot_R", "toe_R"))
        if e > worst: worst, wf = float(e), f
    hd[mode] = dict(slip_mm=worst, frame=wf); log("HOLD %s foot slip between keys %.3f mm at frame %s" % (mode, worst, wf))
    R.clear_animation()
out["hold"] = hd
dump("hold.json", out)
