"""Keys and the tool, add-on off: quaternion sign of written keys, keyed body turn, keyed FK control location, keyed scale.
Each case: keys at 1 and 21 made with the rig's own controls, a hand drag at frame 11 (keep mode, as rig_tests.keep does it), the written controls keyed
at 11. Then every frame 1..21 is compared with before: mesh max, legs, and for every written quaternion control the sign of the key at 11 against its
neighbours (dot product of the key values)."""
import sys; sys.path.insert(0, "<work>/engines/rigcreator/review/scripts")
from rv import *

tag = os.environ.get("RV_TAG", "keep_q")
TR = R.map["translate"]["control"]
legs = [S.idx[j] for ln in ("leg_L", "leg_R") for j in R.limbs[ln]["joints"]]
out = {}
# what Blender's matrix -> quaternion gives for a turn past 180 deg (the writer's _set_basis uses Matrix.to_quaternion)
q240 = Matrix.Rotation(math.radians(240), 3, 'X').to_quaternion()
out["matrix_to_quaternion_240deg_X"] = list(q240)
log("Matrix(240 deg X).to_quaternion() =", tuple(round(x, 4) for x in q240))


def qkey(c, frame, q):
    PB[c].rotation_quaternion = q; PB[c].keyframe_insert("rotation_quaternion", frame=frame, group=c)


def fc_vals(c, path, frame):
    out_ = []
    for fc in R._fcurves():
        if fc.data_path == 'pose.bones["%s"].%s' % (c, path): out_.append((fc.array_index, fc.evaluate(frame)))
    return [v for _, v in sorted(out_)]


def sample():
    o = []
    for f in range(1, 22): sc.frame_set(f); o.append((R.joint_world()[0].copy(), rt.mesh_points(R).copy()))
    return o


def case(label, setup, drag_role="hand", disp=None, watch=None):
    zero(); setup(); sc.frame_set(11); R.vl.update()
    before = sample(); sc.frame_set(11); R.vl.update()
    written = [it[0] for it in R.plan("keep")]
    # key every written control at 1 and 21 too (as the kit's keep test keys all written controls), so the curves exist
    for f in (1, 21):
        sc.frame_set(f); R.vl.update(); R.key_controls(written, f, switch_props=False)
    sc.frame_set(11); R.vl.update()
    base = sample(); sc.frame_set(11); R.vl.update()
    qb = {}
    if watch:
        for f in range(1, 22): qb[f] = Quaternion(fc_vals(watch, "rotation_quaternion", f)).normalized()
    d = drag(drag_role, disp, n=10, keep_state=True)
    sess_ctl = written
    R.key_controls(sess_ctl, 11, switch_props=False)
    after = sample()
    per = []
    for f, ((jb, mb), (ja, ma)) in enumerate(zip(base, after), 1):
        per.append(dict(frame=f, mesh_mm=rt.maxd(mb, ma), legs_mm=float(np.linalg.norm(ja[legs] - jb[legs], axis=1).max() * 1e3)))
    flips = []
    for c in sess_ctl:
        if PB[c].rotation_mode != 'QUATERNION': continue
        k1, k11, k21 = (np.array(fc_vals(c, "rotation_quaternion", f)) for f in (1, 11, 21))
        if len(k11) == 4 and (k1 @ k11 < 0 or k11 @ k21 < 0): flips.append(dict(control=c, key1=k1.round(3).tolist(), key11=k11.round(3).tolist(), key21=k21.round(3).tolist()))
    if watch:
        for p in per:
            qa = Quaternion(fc_vals(watch, "rotation_quaternion", p["frame"])).normalized(); a = qb[p["frame"]].rotation_difference(qa).angle
            p["watch_turn_deg"] = math.degrees(min(a, 2 * math.pi - a))
        log("  keys of", watch, "at 1/11/21:", [tuple(round(x, 3) for x in fc_vals(watch, "rotation_quaternion", f)) for f in (1, 11, 21)], "turn change per frame:", [round(p["watch_turn_deg"], 1) for p in per])
    other = [p for p in per if p["frame"] != 11]
    r = dict(drag_miss_mm=d["miss_mm"], drag_pins_mm=d["pin_max_mm"], frame11_mesh_mm=per[10]["mesh_mm"], other_frames_mesh_max=max(p["mesh_mm"] for p in other),
             other_frames_legs_max=max(p["legs_mm"] for p in other), watch=watch, watch_other_frames_turn_max_deg=max([p.get("watch_turn_deg", 0.0) for p in other]), worst_other_frame=max(other, key=lambda p: p["mesh_mm"])["frame"], flipped_quaternion_keys=flips, per_frame=per)
    out[label] = r
    log("CASE %-58s miss %.2f pins %.3f | frame 11 mesh %.1f | other frames mesh max %.1f (frame %d) legs %.1f | flipped keys %s" % (
        label, d["miss_mm"], d["pin_max_mm"], r["frame11_mesh_mm"], r["other_frames_mesh_max"], r["worst_other_frame"], r["other_frames_legs_max"], [f["control"] for f in flips]))


def spin(c, axis, a1, a21):
    """keys of control c at 1 and 21 as continuous quaternions (the way a turn made in the viewport is stored): angle a1, a21 deg about a local axis"""
    def s():
        ax = [1.0 if axis == k else 0.0 for k in "XYZ"]
        # built by hand: mathutils Quaternion(axis, angle) returns w >= 0 (240 deg comes back as -120 deg), a viewport turn keeps the sign continuous
        mk = lambda a: Quaternion((math.cos(math.radians(a) / 2),) + tuple(math.sin(math.radians(a) / 2) * x for x in ax))
        qkey(c, 1, mk(a1)); qkey(c, 21, mk(a21))
        R.vl.update()
    return s


def keyed_ops(ops1, ops21):
    def s():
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
    return s


case("no extra keys (all written controls keyed at rest)", lambda: None)
case("upper arm R spun about X 160 -> 240 deg (keys continuous)", spin("fk_arm_R.001", "X", 160, 240), watch="fk_arm_R.001")
case("upper arm L spun about X 160 -> 240 deg, hand R dragged", spin("fk_arm_L.001", "X", 160, 240), watch="fk_arm_L.001")
case("head turned about Y 150 -> 210 deg (a look round)", spin("head", "Y", 150, 210), watch="head")
case("upper arm R spun about X 20 -> 100 deg (no flip expected)", spin("fk_arm_R.001", "X", 20, 100), watch="fk_arm_R.001")
case("no extra keys, watch upper arm L", lambda: None, watch="fk_arm_L.001")
case("body control %s turned Z 0 -> 60 deg" % TR, keyed_ops([], [("rot", TR, "Z", 60.0)]), watch=TR)
case("body control %s turned Z 0 -> 400 deg (a spin, continuous keys)" % TR, spin(TR, "Z", 0, 400), watch=TR)
case("neck moved 0 -> 40 mm forward (location key)", keyed_ops([], [("mov", "neck", FWD * 0.04)]))
case("shoulder_R moved 0 -> 40 mm up (shrug, location key)", keyed_ops([], [("mov", "shoulder_R", UP * 0.04)]))
case("Root_hip scale 1.0 -> 1.1 (squash, scale key)", keyed_ops([], [("scale", TR, 1.1)]))
case("fk_arm_R.001 scale 1.0 -> 1.2 (arm stretch, scale key)", keyed_ops([], [("scale", "fk_arm_R.001", 1.2)]))
dump("%s.json" % tag, out)
