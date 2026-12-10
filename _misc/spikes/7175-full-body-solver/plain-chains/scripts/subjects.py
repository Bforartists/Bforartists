"""Per-subject choices of the tests (which joint is dragged, which part is pinned). These are choices of the tester, not part of the generated map."""
def _mx(s): return "mixamorig:" + s
CFG = {
 "A": dict(file="A", hips=_mx("Hips"), hand=_mx("LeftHand.tip"), hand2=_mx("RightHand.tip"), mount=_mx("LeftArm"), elbow=_mx("LeftForeArm"), mount2=_mx("RightArm"),
           parts=dict(footL=[_mx(n) for n in ("LeftFoot", "LeftToeBase", "LeftToe_End", "LeftToe_End.tip")],
                      footR=[_mx(n) for n in ("RightFoot", "RightToeBase", "RightToe_End", "RightToe_End.tip")]),
           orient=[_mx("LeftFoot"), _mx("RightFoot")], anchor=["footL", "footR"], pin_one=["footL"], knee=_mx("LeftLeg"), thigh=_mx("LeftUpLeg"), ankle=_mx("LeftFoot"),
           sagittal_fwd=(0, -1, 0)),
 "B": dict(file="B", hips="spine", hand="hand.L.tip", hand2="hand.R.tip", mount="upper_arm.L", elbow="forearm.L", mount2="upper_arm.R",
           parts=dict(footL=["foot.L", "toe.L", "toe.L.tip", "heel.02.L", "heel.02.L.tip"], footR=["foot.R", "toe.R", "toe.R.tip", "heel.02.R", "heel.02.R.tip"]),
           orient=["foot.L", "foot.R"], anchor=["footL", "footR"], pin_one=["footL"], knee="shin.L", thigh="thigh.L", ankle="foot.L", sagittal_fwd=(0, -1, 0)),
 "C1": dict(file="C1", end="hand.tip", mount="upper", mid="fore", root="upper", parts=dict(base=["upper"]), anchor=["base"], orient=[]),
 "C2": dict(file="C2", end="tail6.tip", mount="tail1", mid="tail4", root="tail1", parts=dict(base=["tail1"]), anchor=["base"], orient=[]),
 "C3": dict(file="C3", end="arm2.tip", mount="arm1", mid="arm2", root="arm1", parts=dict(base=["arm1"]), anchor=["base"], orient=[]),
 "C4": dict(file="C4", end="A3.tip", end2="B3.tip", mount="root1", mid="A2", root="root1", parts=dict(base=["root1"], limbB=["B2", "B3", "B3.tip"]), anchor=["base"], orient=[], pin_one=["limbB"]),
}
def path_len(R, a, b):
    S = R.S; i = S.idx[b]; tot = 0.0; ia = S.idx[a]
    while i != ia:
        p = int(S.parent[i]); tot += S.rest_len[(p, i)]; i = p
    return tot
def setup(R, cfg, solver_kw=None):
    """register the parts, orientation pins; return solver"""
    for pid, js in cfg["parts"].items(): R.map["pins"]["parts"][pid] = list(js)
    R.map["pins"]["orient"] = list(cfg.get("orient", []))
    return R.make_solver(**(solver_kw or {}))
