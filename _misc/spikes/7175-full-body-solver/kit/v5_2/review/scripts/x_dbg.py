# extra tests (exec'd into rv52r.py with extra=...): solver traces
import solve_puppet as SPm


def t_dbg_s4():
    """elbow pinned, hand placed around it (T09 drag 2 / S4): per move the solver's shortfalls and trunk share, and what moves"""
    m = MM * 1000; p, sh, tip, L, el, fl, floor = geo(); feet = [("footL", "both"), ("footR", "both")]
    for lab, pins, tgt in [("elbow pinned (rest pose), hand fwd", [("RightForeArm", "loc")] + feet, el + 0.9 * fl * unit(FWD + 0.2 * RIGHT)),
                           ("elbow pinned, hand up", [("RightForeArm", "loc")] + feet, el + 0.9 * fl * unit(UP + 0.3 * RIGHT)),
                           ("no elbow pin, hand fwd same target", feet, el + 0.9 * fl * unit(FWD + 0.2 * RIGHT))]:
        reset(); dj = B.j("RightHandTip"); a = R.joint_world()[0][dj]
        SPm.DEBUG_LOG = [] if hasattr(SPm, "DEBUG_LOG") else None
        rec = run_drag("RightHandTip", evs(smooth(a, tgt, 30)), pins=pinspec(pins))
        dl = getattr(SPm, "DEBUG_LOG", None) or []; SPm.DEBUG_LOG = None
        sm = summarize(rec, pin_shorts(pinspec(pins)))
        log("DBGS4", lab, json.dumps(dict(miss=sm["miss_release_mm"], free=sm["free_moved_mm"], worst=sm["free_worst"], chest=sm["chest_moved_mm"], hips=sm["hips_moved_mm"], slip=sm["slip_max_mm"])))
        for x in dl[::max(1, len(dl) // 12)]: log("   ", json.dumps(x))
        last = getattr(SOL["puppet"], "last", {}); log("   last", json.dumps({k: (v if not hasattr(v, "tolist") else v.tolist()) for k, v in last.items()}, default=str)[:400])


def t_dbg_knee():
    m = MM * 1000
    for lab, off in [("knee up150 fwd150", 0.15 * UP + 0.15 * FWD)]:
        reset(); dj = B.j("LeftLeg"); a = R.joint_world()[0][dj]
        SPm.DEBUG_LOG = []
        rec = run_drag("LeftLeg", evs(smooth(a, a + off * m, 30)), pins=pinspec([("footR", "both")]))
        dl = SPm.DEBUG_LOG; SPm.DEBUG_LOG = None
        for x in dl[::max(1, len(dl) // 10)]: log("   KNEE", json.dumps(x))


T.update(dbg_s4=t_dbg_s4, dbg_knee=t_dbg_knee)
