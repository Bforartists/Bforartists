"""Review X4: claim 5 (foot hold between keys). Own pose pairs: the tester's, a larger hip move, a hip turn.
For each pair: FK keys only, IK keys only, FK + generated keys (the tester's fix, re-implemented for any frame pair).
Then what the animator does later: retime key B (20 -> 30), interpolation LINEAR, a third key that lifts the foot (with the
default auto-clamped handles and with plain AUTO handles).
args: <out json>"""
import os, sys, json, math, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import bpy
import rv
from rv import pp, rot_angle_deg
from skel import Pose
from drags_gen import character_frame

OUT = sys.argv[sys.argv.index("--") + 1:][0]
R = pp.Rig(rv.MAP, os.path.join(HERE, "tmp")); S = R.S
solver = R.make_solver(); solver0 = R.make_solver(mu=0.0)
fwd, lat, up = character_frame(S); H = R.height
scene = bpy.context.scene

def fcurves():
    ad = R.ob.animation_data
    if not ad or not ad.action: return []
    out = []
    for layer in ad.action.layers:
        for strip in layer.strips:
            for cb in strip.channelbags: out += list(cb.fcurves)
    return out

def make_pose(hip_off, yaw_deg=0.0):
    rest = R.rest_pose()
    start = rest
    if yaw_deg:
        rvv = np.zeros((S.N, 3)); rvv[0] = S.Q[0].T @ (up * math.radians(yaw_deg))
        start = Pose(S, S.P0[0].copy(), rvv)
    pins = R.pins_at(rest)          # feet stay at their rest place
    slv = solver0 if yaw_deg else solver
    pose = start
    for k in np.linspace(0, 1, 40):
        pose = slv.solve(pose, pins, (0, S.P0[0] + hip_off * k))
    for _ in range(5): pose = slv.solve(pose, pins, (0, S.P0[0] + hip_off))
    fwd_h = pose.W[0] @ fwd; yaw = math.degrees(math.atan2(fwd_h @ lat, fwd_h @ fwd))
    return pose, dict(pin_err_mm=max(float(np.linalg.norm(pose.P[j] - p) * 1e3) for j, p in pins), hips_yaw_deg=yaw)

def slip(held, frames):
    rows = []
    for f in frames:
        scene.frame_set(f); R.update(); P, D = R.joint_world(); e = 0.0; a = 0.0
        for pid in R.map["pins"]["default"]:
            for jn in R.map["pins"]["parts"][pid]:
                j = S.idx[jn]; e = max(e, float(np.linalg.norm(P[j] - held["P"][j]) * 1e3)); a = max(a, rot_angle_deg(held["D"][j], D[j]))
        rows.append((round(e, 3), round(a, 3)))
    return dict(pos_mm_max=max(r[0] for r in rows), rot_deg_max=max(r[1] for r in rows), profile=[r[0] for r in rows])

def fk_fix(held, f0, f1, items, rounds=3):
    """the tester's fix (puppet_tests.t_foot_hold), for any key pair: solve the legs to the held feet on each in-between frame, key GENERATED"""
    leg_controls = set()
    for ln, lm in R.map["limbs"].items():
        if ln.startswith("leg"):
            for jn in lm["joints"]: leg_controls.add(R.map["fk"][jn]["control"])
    leg_items = [it for it in items if it[0] in leg_controls]
    pins_h = []
    for pid in R.map["pins"]["default"]:
        for jn in R.map["pins"]["parts"][pid]: pins_h.append((S.idx[jn], held["P"][S.idx[jn]].copy()))
    n0 = R.count_keys()
    for f in range(f0 + 1, f1):
        scene.frame_set(f); R.update()
        pose_f, _, _ = R.read_pose(); p = pose_f; pins_c = pins_h + [(0, pose_f.P[0].copy())]
        for rnd in range(rounds):
            for _ in range(2): p = solver.solve(p, pins_c, None)
            R.fit(p, "fk", items=leg_items)
            Pm, _ = R.joint_world()
            pins_c = [(j, tq + (held["P"][j] - Pm[j])) for (j, tq) in pins_c[:-1]] + [pins_c[-1]]
        R.key_controls(sorted(leg_controls), f, key_type='GENERATED', switch_props=False)
    return R.count_keys() - n0

def retime(old, new):
    for fc in fcurves():
        for kp in fc.keyframe_points:
            if abs(kp.co.x - old) < 1e-6:
                d = new - old; kp.co.x += d; kp.handle_left.x += d; kp.handle_right.x += d
        fc.update()

def set_interp(kind=None, handle=None):
    for fc in fcurves():
        for kp in fc.keyframe_points:
            if kind: kp.interpolation = kind
            if handle: kp.handle_left_type = handle; kp.handle_right_type = handle
        fc.update()

pairs = {
    "tester": (lat * 0.07 * H - up * 0.05 * H + fwd * 0.03 * H, 0.0, -lat * 0.07 * H - up * 0.10 * H - fwd * 0.03 * H, 0.0),
    "large": (lat * 0.10 * H - up * 0.04 * H + fwd * 0.05 * H, 0.0, -lat * 0.10 * H - up * 0.14 * H - fwd * 0.05 * H, 0.0),
    "turn": (-up * 0.06 * H, 25.0, -up * 0.06 * H, -25.0),
}
res = {}
for pname, (offA, yawA, offB, yawB) in pairs.items():
    poseA, infoA = make_pose(offA, yawA); poseB, infoB = make_pose(offB, yawB)
    hip_move = float(np.linalg.norm(poseA.P[0] - poseB.P[0]) * 1e3)
    print("PAIR %s hips move %.0f mm, yaw %.1f -> %.1f deg, pin err %.3f / %.3f mm" % (pname, hip_move, infoA["hips_yaw_deg"], infoB["hips_yaw_deg"], infoA["pin_err_mm"], infoB["pin_err_mm"]), flush=True)
    for case in ("ik", "fk", "fk_gen"):
        mode = "fk" if case.startswith("fk") else "ik"
        R.clear_animation(); R.reset_pose(mode); scene.frame_set(1); R.update()
        held = dict(zip(("P", "D"), R.joint_world()))
        items = R.plan(mode); controls = [it[0] for it in items]
        R.reset_pose(mode); R.fit(poseA, mode); R.key_controls(controls, 1)
        R.reset_pose(mode); R.fit(poseB, mode); R.key_controls(controls, 20)
        added = fk_fix(held, 1, 20, items) if case == "fk_gen" else 0
        r = dict(keys=R.count_keys(), added=added, base=slip(held, range(1, 21)))
        # later edits by the animator (each from a fresh copy of the keys: re-run the setup)
        def setup():
            R.clear_animation(); R.reset_pose(mode)
            R.fit(poseA, mode); R.key_controls(controls, 1)
            R.reset_pose(mode); R.fit(poseB, mode); R.key_controls(controls, 20)
            if case == "fk_gen": fk_fix(held, 1, 20, items)
        setup(); retime(20, 30); r["retime_B_to_30"] = slip(held, range(1, 31))
        setup(); set_interp("LINEAR"); r["linear"] = slip(held, range(1, 21))
        # a third key on frame 30 with the left foot lifted 0.08 H and forward: does the hold between 1 and 20 survive?
        setup()
        sc = dict(pinned=["foot_R"], drag_joint=S.idx["foot_L"], targets=np.array([poseB.P[S.idx["foot_L"]] + (up * 0.08 + fwd * 0.10) * H * k for k in np.linspace(0, 1, 40)]))
        pins_l = R.pins_at(poseB, ["foot_R"]); pc = poseB
        for tg in sc["targets"]: pc = solver.solve(pc, pins_l, (sc["drag_joint"], tg))
        R.reset_pose(mode); R.fit(pc, mode); R.key_controls(controls, 30)
        r["third_key_lift_auto_clamped"] = slip(held, range(1, 21))
        set_interp(handle="AUTO"); r["third_key_lift_auto"] = slip(held, range(1, 21))
        res["%s_%s" % (pname, case)] = dict(hip_move_mm=hip_move, yaw=(infoA["hips_yaw_deg"], infoB["hips_yaw_deg"]), **r)
        print("HOLD %-7s %-7s keys %d (+%d) | slip %.2f mm %.2f deg | retime 20->30 %.2f mm | linear %.2f mm | lift key @30: clamped %.2f mm, auto %.2f mm" % (
            pname, case, r["keys"], added, r["base"]["pos_mm_max"], r["base"]["rot_deg_max"], r["retime_B_to_30"]["pos_mm_max"], r["linear"]["pos_mm_max"],
            r["third_key_lift_auto_clamped"]["pos_mm_max"], r["third_key_lift_auto"]["pos_mm_max"]), flush=True)
R.clear_animation(); R.reset_pose("ik"); scene.frame_set(1)
rv.dump(OUT, res)
