"""Own loops for the headline rows: drift 200 cycles (no magnet), magnet as a cache, FK fit, IK fit as found, foot hold over keys."""
import sys; sys.path.insert(0, "<work>/engines/mixamo/review/scripts")
from rv import *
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
# ---- drift, no magnet
dr = {}
for stn in ("rest", "crouch:0.4", "reach:0.4+crouch:0.3"):
    p0 = start(stn)
    for role in ("hand", "hips", "foot", "chest"):
        dj, pins, disp = JOB[role]; base = p0.P[dj].copy(); p = p0.copy(); hist = {}
        for c in range(1, 201):
            p = solve_to(p, dj, pins, base + disp).pose; p = solve_to(p, dj, pins, base).pose
            if c in (1, 10, 200): hist[c] = dev(p, p0)
        dr["%s|%s" % (stn, role)] = hist
        log("DRIFT %-22s %-5s c1 %.2f c10 %.2f c200 %.2f mm" % (stn, role, hist[1], hist[10], hist[200]))
out["drift"] = dr
# ---- magnet: is the return the stored start, bit for bit? and the solver's own answer
mg = {}
for stn in ("rest", "crouch:0.4"):
    p0 = start(stn)
    for role in ("hand", "hips"):
        dj, pins, disp = JOB[role]; base = p0.P[dj].copy(); home = pp.HomeMemory(R); p = p0.copy()
        for c in range(50):
            so = solve_to(p, dj, pins, base + disp, memory=home); sb = solve_to(so.pose, dj, pins, base, memory=home); p = home.last_end
        ident = bool(np.array_equal(p.rv, p0.rv) and np.array_equal(p.root, p0.root)); raw = solve_to(so.pose, dj, pins, base).pose
        # off-path: back target 30 mm beside
        home = pp.HomeMemory(R); q = p0.copy(); side = np.cross(UP, FWD)
        for c in range(200):
            s1 = solve_to(q, dj, pins, base + disp, memory=home); s2 = solve_to(s1.pose, dj, pins, base + side * 0.030, memory=home); q = home.last_end
        mg["%s|%s" % (stn, role)] = dict(bit_for_bit=ident, drift_with_magnet=dev(p, p0), solver_alone_last_leg=dev(raw, p0), offpath30_drift=dev(q, p0))
        log("MAGNET %-12s %-5s bit for bit %s, drift %.4f, solver alone on the last back leg %.2f mm, back target 30 mm beside: drift after 200 cycles %.1f mm" % (stn, role, ident, dev(p, p0), dev(raw, p0), dev(q, p0)))
out["magnet"] = mg
# ---- FK and IK fit (absolute write of solved poses, as the kit's fit test), joints and angles, settle
ft = []
for mode in ("fk", "ik"):
    for name in ("reach", "crouch", "step", "twist", "knee"):
        for size in (0.5, 1.0):
            zero(1.0 if mode == "fk" else 0.0); sc_ = R.scenario(name, size)
            pose = pp.solve_drag(R, SLV, sc_, mode=mode)[0]
            zero(1.0 if mode == "fk" else 0.0); fr = R.fit(pose, mode)
            P, D = R.joint_world(); d = np.linalg.norm(P - pose.P, axis=1) * 1e3
            a = [pp.rot_angle_deg(D[i], pose.W[i]) for i in range(S.N) if not S.is_end[i]]
            ft.append(dict(mode=mode, pose=name, size=size, joint_max=float(d.max()), worst=S.names[int(d.argmax())], angle_max=float(max(a)), updates=fr["updates"], settled=fr["settled"], last_change=fr["change_mm"][-1] if fr["change_mm"] else None))
            log("FIT %s %-6s %.2f joint max %.3f mm (%s) angle %.3f deg, updates %d settled %s last change %s" % (mode, name, size, d.max(), S.names[int(d.argmax())], max(a), fr["updates"], fr["settled"], fr["change_mm"][-1:]))
out["fit"] = ft
# ---- foot hold over keys: two crouch poses keyed at 1 and 20, foot slip in between (FK and IK)
hd = {}
for mode in ("fk", "ik"):
    sw = 1.0 if mode == "fk" else 0.0; zero(sw); held = R.joint_world()
    mk = lambda off: pp.solve_drag(R, SLV, dict(pinned=["foot_L", "foot_R"], drag_joint=0, targets=np.array([S.P0[0] + off * k for k in np.linspace(0, 1, 40)])), mode=mode)[0]
    pA = mk(LAT * 0.07 * H - UP * 0.05 * H + FWD * 0.03 * H); pB = mk(-LAT * 0.07 * H - UP * 0.10 * H - FWD * 0.03 * H)
    ctr = [it[0] for it in R.plan(mode)]
    zero(sw); R.fit(pA, mode); R.key_controls(ctr, 1, switch_props="all"); zero(sw); R.fit(pB, mode); R.key_controls(ctr, 20, switch_props="all")
    worst = 0.0; wf = None
    for f in range(1, 21):
        sc.frame_set(f); R.vl.update(); P, _ = R.joint_world()
        e = max(np.linalg.norm(P[S.idx[n]] - held[0][S.idx[n]]) * 1e3 for n in ("foot_L", "toe_L", "foot_R", "toe_R"))
        if e > worst: worst, wf = float(e), f
    hd[mode] = dict(slip_mm=worst, frame=wf); log("HOLD %s foot slip between keys %.3f mm at frame %s" % (mode, worst, wf))
    R.clear_animation()
out["hold"] = hd
# ---- how far the head moves on a hand drag from rest (solver spreading)
zero(1.0); p0 = R.rest_pose(); s = solve_to(p0, R.role("hand"), ["foot_L", "foot_R"], p0.P[R.role("hand")] + FWD * 0.06 * H, steps=20)
mv = np.linalg.norm(s.pose.P - p0.P, axis=1) * 1e3
out["hand_drag_rest_joint_moves"] = {S.names[i]: round(float(mv[i]), 1) for i in np.argsort(-mv)[:8]}
log("HAND DRAG 111 mm from rest, joints moved most:", out["hand_drag_rest_joint_moves"])
dump("repro.json", out)
