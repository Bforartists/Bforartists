"""Why does the hips drag from the kit's keyed_fk and combined_fk_* starts not move the hips (miss 72 to 87 mm, the puppet's own skeleton too)?
The kit's starts are rebuilt here with the same random sequence as rig_tests.build_starts (seed 7, same order). Then the hips drag is solved with the
tester's map and with map variants whose puppet limits are opened one group at a time. Rig level and skeleton level."""
import sys; sys.path.insert(0, "<work>/engines/rigcreator/review/scripts")
from rv import *
import copy

HR = R.height / R.K
TR = R.map["translate"]["control"]
FK_CTL = []
for j, e in R.map["fk"].items():
    if e["control"] not in FK_CTL: FK_CTL.append(e["control"])


def combo_fk(rng):
    ops = [("move", TR, tuple(rng.uniform(-1, 1, 3) * 0.05 * HR))]
    for c in FK_CTL:
        for a in rt.free_rot_axes(R, c):
            if rng.rand() < 0.6: ops.append(("rot", c, a, float(rng.uniform(-28, 28))))
    return ops


rng = np.random.RandomState(7)
combos = [combo_fk(rng) for _ in range(3)]
keyed = (combo_fk(rng), combo_fk(rng))


def apply_ops(ops):
    for op in ops:
        if op[0] == "rot": rt.set_rot(R, op[1], op[2], op[3])
        else: rt.move_world(R, op[1], np.array(op[2], float))
        R.vl.update()


def start(name):
    zero()
    if name == "keyed_fk":
        names = list(rt.written_controls(R))
        for ops in keyed:
            for op in ops:
                if op[1] not in names: names.append(op[1])
        apply_ops(keyed[0]); [R.key_controls([c], 1, switch_props=False) for c in names]
        R.reset_pose(None); apply_ops(keyed[1]); [R.key_controls([c], 21, switch_props=False) for c in names]
        sc.frame_set(11)
    else:
        apply_ops(combos[int(name[-1])])
    R.vl.update()


def variant(tweak):
    m = copy.deepcopy(R.map); tweak(m); p = RV + "/tmp/map_diag.json"; json.dump(m, open(p, "w")); return pp.Rig(p, RV + "/tmp")


def open_feet(m):
    for s in "LR":
        m["joints"]["foot_" + s]["box_rad"] = [[-3.0] * 3, [3.0] * 3]; m["joints"]["foot_" + s].pop("rule", None)


def open_toes(m):
    for s in "LR": m["joints"]["toe_" + s]["kind"] = "ball"; m["joints"]["toe_" + s].pop("hinge", None); m["joints"]["toe_" + s]["box_rad"] = [[-3.0] * 3, [3.0] * 3]


def open_knees(m):
    for s in "LR": m["joints"]["shin_" + s]["hinge"]["bend_deg"] = [-30, 179]


def open_thighs(m):
    for s in "LR": m["joints"]["thigh_" + s]["box_rad"] = [[-3.0] * 3, [3.0] * 3]


def open_all(m): open_feet(m); open_toes(m); open_knees(m); open_thighs(m)


VARS = [("tester map", lambda m: None), ("feet opened (box 3 rad, no ankle rule)", open_feet), ("toes ball, opened", open_toes), ("knees -30..179", open_knees),
        ("thighs opened", open_thighs), ("all four opened", open_all)]
out = {}
for name in ("keyed_fk", "combined_fk_0", "combined_fk_1", "combined_fk_2"):
    out[name] = {}
    for vlabel, tw in VARS:
        Rv = variant(tw); slv = Rv.make_solver()
        start(name)
        pose, P, D = Rv.read_pose(); pu = Rv.read_pose(clamp=False)[0]
        cl = np.degrees(np.linalg.norm(pu.rv - pose.rv, axis=1)); clj = {Rv.S.names[i]: round(float(cl[i]), 1) for i in range(Rv.S.N) if cl[i] > 0.5}
        # ankle rule angle at the start (deg), if the joint has a rule: the solver's own function is not public, so report the clamp only
        P0, D0 = Rv.joint_world(); j = Rv.role("hips"); disp = -Rv.up * 0.05 * Rv.height
        sess = pp.DragSession(Rv, slv, "keep").press(pose.copy(), j); t0 = pose.P[j].copy()
        for k in np.linspace(0, 1, 21)[1:]: sess.move(t0 + disp * k); sess.write_step()
        sess.release(); P1, _ = Rv.joint_world()
        firsts = [Rv.S.idx[Rv.map["pins"]["parts"][pid][0]] for pid in Rv.map["pins"]["default"]]
        r = dict(miss_mm=float(np.linalg.norm(P1[j] - (P0[j] + disp)) * 1e3), skel_miss_mm=float(np.linalg.norm(sess.pose.P[j] - (pose.P[j] + disp)) * 1e3),
                 pins_mm=max(float(np.linalg.norm(P1[pj] - P0[pj]) * 1e3) for pj in firsts), clamp=clj)
        out[name][vlabel] = r
        log("%-14s %-40s miss %6.2f skeleton %6.2f pins %6.3f | clamp at read %s" % (name, vlabel, r["miss_mm"], r["skel_miss_mm"], r["pins_mm"], clj))
    # the start pose itself: knee bend and foot angles as the rig has them
    start(name); P0, D0 = R.joint_world()
    for s in "LR":
        th, sh, ft = (S.idx[x + "_" + s] for x in ("thigh", "shin", "foot"))
        a = P0[sh] - P0[th]; b = P0[ft] - P0[sh]
        knee = math.degrees(math.acos(float(a @ b / np.linalg.norm(a) / np.linalg.norm(b))))
        log("   %s start: knee bend %.1f deg, ankle height %.1f mm" % (s, knee, float(P0[ft] @ UP) * 1e3))
        out[name]["knee_bend_" + s] = knee
dump("diag_hips.json", out)
