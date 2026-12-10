"""V6 items 2 and 3: the waist and the torso twist, through the kit's DragSession (rig write-back included), per rig.
 W1  chest pulled 100 mm forward, hips pinned (position + rotation): chest reach, head movement, bend per spine joint
 W2  chest pulled 100 mm sideways, hips pinned
 W3  bow: head top 350 mm forward / 300 mm down, feet pinned: spine bend vs neck bend, pelvis tilt
 TW  torso twist +-40 deg by grabbing a point on the front of the chest 120 mm off the spine axis, hips pinned (grab point API)
 SH  right shoulder pulled back 120 mm, hips pinned (joint drag, no grab)
 HD  head turned +-40 deg by grabbing the nose
 FR  forearm roll 60 deg by grabbing a point on the forearm surface 40 mm off the axis, elbow and wrist position pinned (ball elbow only)
bforartists -b <blend> --python t_trunk6.py -- <kind> <out json> map=<map> mode=<fk|keep> [only=W1,TW]"""
import sys, os, json, math, time
HERE6 = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/")
CODE = os.environ.get("PUPPET_CODE", HERE6 + "/../code").replace("\\", "/")
for p_ in (HERE6, CODE + "/solver", CODE):
    if p_ not in sys.path: sys.path.insert(0, p_)
import bpy, numpy as np
import puppet as pp
import subj6
from skel_gen import rot_angle_deg
A = sys.argv[sys.argv.index("--") + 1:]
KIND, OUT = A[0], A[1]; OPT = dict(a.split("=", 1) for a in A[2:] if "=" in a)
MODE = OPT.get("mode", "fk"); ONLY = OPT.get("only")
if KIND == "plain":
    import plain5
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
    if OPT.get("automap") == "2": import automap; mj = automap.auto_map(arm, meshes, "A")
    else: mj = plain5.auto_map(arm, meshes)
    mp = os.path.join(os.environ.get("TEMP", "."), "m_%d.json" % os.getpid()); json.dump(mj, open(mp, "w"))
else: mp = OPT["map"]
R = pp.Rig(mp, os.environ.get("TEMP", ".")); S = R.S; K = R.K; MM = K * 1e-3
B = subj6.make(KIND, R); SOLV = R.make_solver("puppet")
FWD, UP, RIGHT, LEFT = B.FWD, B.UP, B.RIGHT, B.LEFT
HAS_GRAB = "grab" in pp.DragSession.press.__code__.co_varnames
def reset(): R.clear_animation(); R.reset_pose(MODE); R.vl.update()
def want(n): return ONLY is None or n in ONLY.split(",")
SPINE = [S.idx[B.n(s)] for s in ("Spine", "Spine1", "Spine2") if B.n(s) in S.idx]
SPINE = sorted(set(SPINE)); CH = B.j("Spine2"); HIPS = B.j("Hips")
def feet_pins(): return [dict(joint=B.n(s + "Foot"), kind="both") for s in ("Left", "Right")] + [dict(joint=B.n(s + "ToeBase"), kind="loc") for s in ("Left", "Right")]
def hips_pin(): return [dict(joint=B.n("Hips"), kind="both")]
def twist_about(Rm, ax): return pp.twist_swing_deg(Rm, ax)[0]
def signed_twist(Rm, ax):
    # signed angle of the twist component of rotation Rm about ax (deg)
    from mathutils import Matrix, Vector
    q = Matrix(Rm.tolist()).to_quaternion(); a = Vector(ax).normalized(); v = Vector(q[1:]); proj = a * v.dot(a)
    return math.degrees(2.0 * math.atan2(proj.dot(a), q[0]))
def run(dj, targets, pins, grab=None, n_hold=3):
    """targets: list of world points (the mouse path, one step() each). returns the session, the per frame data"""
    pose = R.read_pose()[0]; P0, D0 = R.joint_world(); X = None
    sess = pp.DragSession(R, SOLV, MODE, pinned=[]).press(pose.copy(), dj, pin_specs=list(pins), locks=[], authored=False, **({"grab": grab} if grab is not None else {}))
    frames = []; prev = P0.copy(); mx = 0.0; jumps = []
    for t in targets:
        sess.step(R.to_world(t)); P, D = R.joint_world(); mv = np.linalg.norm(P - prev, axis=1); frames.append(mv.max() / MM); prev = P
    for _ in range(n_hold):
        sess.settle(); sess.polish()
    res = sess.release(); P1, D1 = R.joint_world()
    return sess, P0, D0, P1, D1, np.array(frames), res
def smooth(a, b, n):
    t = np.linspace(0, 1, n + 1)[1:]; s = t * t * (3 - 2 * t); return [np.asarray(a, float) + x * (np.asarray(b, float) - np.asarray(a, float)) for x in s]
def rz(v, c, deg):   # rotate point v about the vertical axis through c
    a = math.radians(deg); u = UP; w = v - c; return c + w * math.cos(a) + np.cross(u, w) * math.sin(a) + u * (u @ w) * (1 - math.cos(a))
def bends(P0, D0, P1, D1):
    out = {}
    for j in SPINE + [B.j("Neck"), B.j("Head"), HIPS]:
        p = S.parent[j]; L0 = D0[p].T @ D0[j] if p >= 0 else D0[j]; L1 = D1[p].T @ D1[j] if p >= 0 else D1[j]
        out[S.names[j]] = round(float(rot_angle_deg(L0, L1)), 1)
    return out
def arm_change(D0, D1):
    out = 0.0; ww = None
    for s in ("RightArm", "LeftArm", "RightForeArm", "LeftForeArm", "RightHand", "LeftHand"):
        j = B.j(s); p = S.parent[j]; a = rot_angle_deg(D0[p].T @ D0[j], D1[p].T @ D1[j])
        if a > out: out, ww = a, s
    return round(float(out), 1), ww
rows = {}
def rec(name, **kw): rows[name] = kw; print("ROW", name, json.dumps(kw, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)), flush=True)

if want("W1") or want("W2"):
    for nm, dirv in (("W1", FWD), ("W2", RIGHT)):
        if not want(nm): continue
        reset(); P = R.joint_world()[0]; c0 = P[CH]; tg = smooth(c0, c0 + 0.10 * K * dirv, 30)
        sess, P0, D0, P1, D1, fr, res = run(CH, tg, hips_pin())
        d = lambda s: round(float(np.linalg.norm(P1[B.j(s)] - P0[B.j(s)]) / MM), 1)
        rec(nm, chest_reach_mm=round(float(np.linalg.norm(P1[CH] - c0) / MM), 1), miss_mm=round(float(np.linalg.norm(P1[CH] - tg[-1]) / MM), 1), head_moved_mm=d("HeadTop"), hips_moved_mm=d("Hips"), hand_R_moved_mm=d("RightHandTip"), hand_L_moved_mm=d("LeftHandTip"),
            bends_deg=bends(P0, D0, P1, D1), arm_local_change_deg=arm_change(D0, D1), max_frame_mm=round(float(fr.max()), 1), unfollowed=len(res.get("unfollowed") or []))
if want("W3"):
    reset(); P = R.joint_world()[0]; ht = B.j("HeadTop"); a = P[ht]; tg = smooth(a, a + (0.35 * FWD - 0.30 * UP) * K, 40)
    sess, P0, D0, P1, D1, fr, res = run(ht, tg, feet_pins())
    rec("W3_bow", head_miss_mm=round(float(np.linalg.norm(P1[ht] - tg[-1]) / MM), 1), bends_deg=bends(P0, D0, P1, D1), hips_moved_mm=round(float(np.linalg.norm(P1[HIPS] - P0[HIPS]) / MM), 1), max_frame_mm=round(float(fr.max()), 1))
if want("SH"):
    reset(); P = R.joint_world()[0]; sh = B.j("RightArm"); a = P[sh]; tg = smooth(a, a - 0.12 * K * FWD, 30)
    sess, P0, D0, P1, D1, fr, res = run(sh, tg, hips_pin())
    tws = {S.names[j]: round(signed_twist(D0[S.parent[j]].T @ D0[j] if S.parent[j] >= 0 else D0[j], UP) - signed_twist(D1[S.parent[j]].T @ D1[j] if S.parent[j] >= 0 else D1[j], UP), 1) for j in SPINE}
    rec("SH_shoulder_back120", miss_mm=round(float(np.linalg.norm(P1[sh] - tg[-1]) / MM), 1), spine_twist_deg=tws, chest_twist_total_deg=round(signed_twist(D1[CH], UP) - signed_twist(D0[CH], UP), 1), arm_local_change_deg=arm_change(D0, D1),
        hand_L_moved_mm=round(float(np.linalg.norm(P1[B.j("LeftHandTip")] - P0[B.j("LeftHandTip")]) / MM), 1), hand_R_moved_mm=round(float(np.linalg.norm(P1[B.j("RightHandTip")] - P0[B.j("RightHandTip")]) / MM), 1), max_frame_mm=round(float(fr.max()), 1))
if want("KN"):   # V6 (item 4): the knee dragged up with the other foot pinned: the knee must fold (interior angle of hip-knee-ankle), not the whole straight leg swing
    for side, tag in (("Left", "KN_left_knee_up"), ("Right", "KN_right_knee_up")):
        reset(); P = R.joint_world()[0]; kj = B.j(side + "Leg"); a = P[kj]; other = "Right" if side == "Left" else "Left"
        def knee_angle(Pq):
            u = Pq[B.j(side + "UpLeg")] - Pq[kj]; v = Pq[B.j(side + "Foot")] - Pq[kj]; return math.degrees(math.acos(max(-1, min(1, float(u @ v) / np.linalg.norm(u) / np.linalg.norm(v)))))
        tg = smooth(a, a + (0.30 * UP + 0.20 * FWD) * K, 40)
        sess, P0, D0, P1, D1, fr, res = run(kj, tg, [dict(joint=B.n(other + "Foot"), kind="both"), dict(joint=B.n(other + "ToeBase"), kind="loc")])
        pops = int(sum(1 for q, x in enumerate(fr) if x > 12.0))
        rec(tag, knee_deg_before=round(knee_angle(P0), 1), knee_deg_after=round(knee_angle(P1), 1), miss_mm=round(float(np.linalg.norm(P1[kj] - tg[-1]) / MM), 1), max_frame_mm=round(float(fr.max()), 1), frames_over_12mm=pops, hips_moved_mm=round(float(np.linalg.norm(P1[HIPS] - P0[HIPS]) / MM), 1))
def grab_case(name, joint_j, point_fn, deg, pins):
    for sg in (1, -1):
        reset(); pose = R.read_pose()[0]; pt = point_fn(pose); off = R.grab_from_world(pose, joint_j, R.to_world(pt)); c = pose.P[joint_j]
        tg = smooth(pt, rz(pt, c, sg * deg), 40)
        sess, P0, D0, P1, D1, fr, res = run(joint_j, tg, pins, grab=off)
        gw = R.grab_world(sess.pose, joint_j, off)
        tw = round(signed_twist(D1[joint_j], UP) - signed_twist(D0[joint_j], UP), 1)
        tws = {S.names[j]: round(signed_twist(D1[S.parent[j]].T @ D1[j] if S.parent[j] >= 0 else D1[j], UP) - signed_twist(D0[S.parent[j]].T @ D0[j] if S.parent[j] >= 0 else D0[j], UP), 1) for j in SPINE}
        rec("%s_%+d" % (name, sg * deg), reached_twist_deg=tw, target_deg=sg * deg, grab_miss_mm=round(float(np.linalg.norm(np.asarray(R.grab_world(sess.pose, joint_j, off)) - tg[-1]) / MM), 1), spine_twist_deg=tws,
            arm_local_change_deg=arm_change(D0, D1), hand_moved_mm=round(float(max(np.linalg.norm(P1[B.j("RightHandTip")] - P0[B.j("RightHandTip")]), np.linalg.norm(P1[B.j("LeftHandTip")] - P0[B.j("LeftHandTip")])) / MM), 1),
            hips_moved_mm=round(float(np.linalg.norm(P1[HIPS] - P0[HIPS]) / MM), 1), max_frame_mm=round(float(fr.max()), 1), unfollowed=len(res.get("unfollowed") or []))
if HAS_GRAB:
    if want("TW"): grab_case("TW_chest_front", CH, lambda pose: pose.P[CH] + 0.5 * (pose.P[B.j("Neck")] - pose.P[CH]) + FWD * 0.12 * K, 40, hips_pin())
    if want("HD"): grab_case("HD_nose", B.j("Head"), lambda pose: pose.P[B.j("Head")] + 0.45 * (pose.P[B.j("HeadTop")] - pose.P[B.j("Head")]) + FWD * 0.09 * K, 40, feet_pins() + hips_pin())
    if want("FR"):
        reset(); pose = R.read_pose()[0]; el = B.j("RightForeArm"); wr = B.j("RightHand"); ax = pose.P[wr] - pose.P[el]; L = np.linalg.norm(ax); ax /= L
        side = np.cross(ax, UP); side /= np.linalg.norm(side); pt = pose.P[el] + 0.5 * (pose.P[wr] - pose.P[el]) + side * 0.04 * K
        pins = [dict(joint=B.n("RightHand"), kind="loc"), dict(joint=B.n("RightForeArm"), kind="loc")]
        for sg in (1, -1):
            reset(); pose = R.read_pose()[0]; off = R.grab_from_world(pose, el, R.to_world(pt)); a = math.radians(60 * sg); w = pt - pose.P[el]
            rt = pose.P[el] + w * math.cos(a) + np.cross(ax, w) * math.sin(a) + ax * (ax @ w) * (1 - math.cos(a))
            sess, P0, D0, P1, D1, fr, res = run(el, smooth(pt, rt, 30), pins, grab=off)
            rec("FR_forearm_roll_%+d" % (60 * sg), reached_roll_deg=round(signed_twist(D0[el].T @ D1[el], ax), 1), grab_miss_mm=round(float(np.linalg.norm(np.asarray(R.grab_world(sess.pose, el, off)) - rt) / MM), 1),
                elbow_moved_mm=round(float(np.linalg.norm(P1[el] - P0[el]) / MM), 1), wrist_moved_mm=round(float(np.linalg.norm(P1[wr] - P0[wr]) / MM), 1), max_frame_mm=round(float(fr.max()), 1), elbow_is_hinge=bool(S.is_hinge[el]))
else: print("no grab point in this kit")
json.dump(dict(kind=KIND, code=CODE, rows=rows), open(OUT, "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
print("DONE")
