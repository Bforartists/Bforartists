"""Keys and a real drag (port of the version 3 review's keys test, adapted): keys at frames 1 and 21 made with the rig's own controls, a hand drag at frame 11 (keep mode, 10 moves), then the
tool's key step at 11 (R.key_controls on the controls of the session), then every frame 1..21 against the same frames before the drag. Mesh max, legs max, and the largest turn of
the watched control against its own value before, per frame. Rotation modes: quaternion (as the rig stores them), Euler XYZ and axis-angle (the watched control switched in memory).
usage: run_one.sh <tag> <v3|v4_1> keys.py"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv4 import *

legs = [S.idx[j] for ln in ("leg_L", "leg_R") for j in R.limbs[ln]["joints"]]
out = {}


def sample():
    o = []
    for f in range(1, 22): sc.frame_set(f); o.append((R.joint_world()[0].copy(), rt.mesh_points(R).copy()))
    return o


def spin_keys(c, axis, a1, a21, mode):
    """keys of control c at 1 and 21, angle a1 and a21 deg about a local axis, continuous (the way a turn made in the viewport is stored)"""
    pb = PB[c]; pb.rotation_mode = mode; ax = [1.0 if axis == k else 0.0 for k in "XYZ"]
    for f, a in ((1, a1), (21, a21)):
        r = math.radians(a)
        if mode == "QUATERNION":
            pb.rotation_quaternion = Quaternion((math.cos(r / 2),) + tuple(math.sin(r / 2) * x for x in ax)); dp = "rotation_quaternion"
        elif mode == "AXIS_ANGLE": pb.rotation_axis_angle = (r, *ax); dp = "rotation_axis_angle"
        else:
            e = [0.0, 0.0, 0.0]; e["XYZ".index(axis)] = r; pb.rotation_euler = e; dp = "rotation_euler"
        pb.keyframe_insert(dp, frame=f, group=c)
    R.vl.update()


def keyed_ops(ops1, ops21):
    names = list(set(op[1] for op in ops1 + ops21))
    for f, ops in ((1, ops1), (21, ops21)):
        R.reset_pose(None); sc.frame_set(f)
        for op in ops:
            if op[0] == "rot": rot(op[1], op[2], op[3])
            elif op[0] == "mov": mov(op[1], op[2])
            elif op[0] == "scale": PB[op[1]].scale = (op[2],) * 3
        R.vl.update()
        for c in names: R.key_controls([c], f, switch_props=False)
    R.vl.update()


def case(label, setup, watch=None, role="hand"):
    zero(); setup(); sc.frame_set(11); R.vl.update()
    written = [it[0] for it in R.plan("keep")]
    for f in (1, 21):          # all written controls keyed at 1 and 21 so every curve exists (as the kit's keep test does)
        sc.frame_set(f); R.vl.update(); R.key_controls(written, f, switch_props=False)
    sc.frame_set(11); R.vl.update()
    base = sample(); WB = {}
    if watch:
        for f in range(1, 22): sc.frame_set(f); WB[f] = rt.matrix_basis(R, watch)
    sc.frame_set(11); R.vl.update()
    d = drag(role, n=10, keep_state=True); sess = d["_sess"]
    R.key_controls(sess.controls, 11, switch_props=False)
    after = sample(); per = []
    for f, ((jb, mb), (ja, ma)) in enumerate(zip(base, after), 1):
        p = dict(frame=f, mesh_mm=rt.maxd(mb, ma), legs_mm=float(np.linalg.norm(ja[legs] - jb[legs], axis=1).max() * 1e3))
        if watch: sc.frame_set(f); p["watch_turn_deg"] = rt.basis_change(WB[f], rt.matrix_basis(R, watch))[1]; p["watch_move_mm"] = rt.basis_change(WB[f], rt.matrix_basis(R, watch))[0]
        per.append(p)
    other = [p for p in per if p["frame"] != 11]
    # step between neighbouring frames of the watched control after (a spin shows as tens of degrees)
    r = dict(drag_miss_mm=d["miss_mm"], drag_pins_mm=d["pin_max_mm"], frame11_mesh_mm=per[10]["mesh_mm"], other_frames_mesh_max=max(p["mesh_mm"] for p in other), other_frames_legs_max=max(p["legs_mm"] for p in other),
             watch=watch, watch_other_frames_turn_max_deg=max([p.get("watch_turn_deg", 0.0) for p in other]), worst_other_frame=max(other, key=lambda p: p["mesh_mm"])["frame"], per_frame=per)
    out[label] = r
    log("CASE %-64s miss %.2f pins %.3f | frame 11 mesh %.1f | other frames mesh max %.1f (frame %d) legs %.1f | watch turn max %.1f deg" % (
        label, d["miss_mm"], d["pin_max_mm"], r["frame11_mesh_mm"], r["other_frames_mesh_max"], r["worst_other_frame"], r["other_frames_legs_max"], r["watch_other_frames_turn_max_deg"]))
    restore_modes()


case("no extra keys (all written controls keyed at rest)", lambda: None)
for mode in ("QUATERNION", "XYZ", "AXIS_ANGLE"):
    case("upper arm R spun about X 160 -> 240 deg, %s keys, hand R dragged" % mode, lambda m=mode: spin_keys("fk_arm_R.001", "X", 160, 240, m), watch="fk_arm_R.001")
    case("upper arm L spun about X 160 -> 240 deg, %s keys, hand R dragged (L only rewritten)" % mode, lambda m=mode: spin_keys("fk_arm_L.001", "X", 160, 240, m), watch="fk_arm_L.001")
    case("head turned about Y 150 -> 210 deg, %s keys, hand R dragged" % mode, lambda m=mode: spin_keys("head", "Y", 150, 210, m), watch="head")
    case("body control turned about Z 0 -> 400 deg (a spin), %s keys" % mode, lambda m=mode: spin_keys(TR, "Z", 0, 400, m), watch=TR)
case("upper arm R spun about X 20 -> 100 deg (no key past 180), quaternion", lambda: spin_keys("fk_arm_R.001", "X", 20, 100, "QUATERNION"), watch="fk_arm_R.001")
case("body control %s turned Z 0 -> 60 deg (keyed with the rig's own control)" % TR, lambda: keyed_ops([], [("rot", TR, "Z", 60.0)]), watch=TR)
case("shoulder_R moved 0 -> 40 mm up (shrug, location key)", lambda: keyed_ops([], [("mov", "shoulder_R", UP * 0.04)]), watch="shoulder_R")
case("%s scale 1.0 -> 1.1 (squash, scale key)" % TR, lambda: keyed_ops([], [("scale", TR, 1.1)]))
case("fk_arm_R.001 scale 1.0 -> 1.2 (arm stretch, scale key)", lambda: keyed_ops([], [("scale", "fk_arm_R.001", 1.2)]))
zero()
dump("keys.json", out)
