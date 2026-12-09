"""(1) Knee drag miss: geometry against the solver, pelvis held (default) and free. (2) Euler flips in keys made with the rig's own controls
near 180 degrees, after a drag in keep mode keyed at the drag frame (as rig_tests.keep does)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
from rv import np, bpy, log, pp, math

C = rv.Ctx(); R = C.R; ob = C.ob; S = R.S; H = R.height; sc = bpy.context.scene
out = dict(knee=[], euler=[])
# ---------------- (1) knee
kn = S.idx["shin_L"]; th = S.idx["thigh_L"]; L = float(np.linalg.norm(S.P0[kn] - S.P0[th]))
for size in (0.25, 0.5, 1.0):
    s_ = R.scenario("knee", size); t = s_["targets"][-1]
    geo = abs(np.linalg.norm(t - S.P0[th]) - L)
    r = dict(size=size, target_from_hip_mm=float(np.linalg.norm(t - S.P0[th]) * 1e3), thigh_mm=L * 1e3, miss_if_hip_fixed_mm=float(geo * 1e3))
    for lab, kw in (("default (pelvis held, root_w 3)", {}), ("pelvis free (root_w 0)", dict(root_w=0.0)), ("pelvis free, no hold of hips orientation", dict(root_w=0.0, hold_w=0.0))):
        slv = R.make_solver(**kw); pose, pins, ms, _ = pp.solve_drag(R, slv, s_)
        r[lab] = dict(miss_mm=float(np.linalg.norm(pose.P[kn] - t) * 1e3), pelvis_moved_mm=float(np.linalg.norm(pose.P[0] - S.P0[0]) * 1e3),
                      hip_moved_mm=float(np.linalg.norm(pose.P[th] - S.P0[th]) * 1e3), pins_mm=max(float(np.linalg.norm(pose.P[j] - p) * 1e3) for j, p in pins))
    out["knee"].append(r)
    log("KNEE size %.2f target %.0f mm from hip (thigh %.0f): miss with the hip fixed would be %.1f | " % (size, r["target_from_hip_mm"], L * 1e3, geo * 1e3) +
        " | ".join("%s: miss %.1f pelvis %.1f pins %.2f" % (k, v["miss_mm"], v["pelvis_moved_mm"], v["pins_mm"]) for k, v in r.items() if isinstance(v, dict)))

# ---------------- (2) Euler flips
def ctrl_rot_steps(frames):
    """largest change between neighbouring frames: deform bone rotation (deg) and mesh (mm)"""
    prevR = None; prevM = None; worst_r = 0.0; worst_m = 0.0; at = None
    for f in frames:
        sc.frame_set(f); C.vl.update()
        Rs = [C.bone_rot(n) for n in C.defs]; M = C.mesh_pts()
        if prevR is not None:
            a = max(math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(x.T @ y) - 1) / 2)))) for x, y in zip(prevR, Rs)); m = float(np.linalg.norm(M - prevM, axis=1).max() * 1e3)
            if a > worst_r: worst_r = a; at = f
            worst_m = max(worst_m, m)
        prevR, prevM = Rs, M
    return worst_r, worst_m, at


CASES = [
    ("body control c_root_master.x Z 150 -> 230 deg (turning around), FK", "fk", [("c_root_master.x", 2, 150.0, 230.0)]),
    ("body + both IK feet Z 150 -> 230 deg (turning around), IK", "ik", [("c_root_master.x", 2, 150.0, 230.0), ("c_foot_ik.l", 2, 150.0, 230.0), ("c_foot_ik.r", 2, 150.0, 230.0)]),
    ("FK hand c_hand_fk.r X 160 -> 200 deg", "fk", [("c_hand_fk.r", 0, 160.0, 200.0)]),
    ("FK head c_head.x Z -170 -> -200 deg", "fk", [("c_head.x", 2, -170.0, -200.0)]),
    ("control far from 180: c_root_master.x Z 10 -> 60", "fk", [("c_root_master.x", 2, 10.0, 60.0)]),
]
for label, mode, chans in CASES:
    for kind in ("keys only, key inserted at frame 11", "zero-length drag at 11, keyed", "hand drag 0.06 H at 11, keyed"):
        props = C.snap_props(); R.clear_animation(); C.reset(mode); sc.frame_set(1)
        names = list(dict.fromkeys([it[0] for it in R.plan("keep")] + [c for c, *_ in chans]))
        for f, k in ((1, 2), (21, 3)):
            C.reset(mode)
            for c, ax, a0, a1 in chans:
                e = list(ob.pose.bones[c].rotation_euler); e[ax] = math.radians((a0, a1)[k - 2]); ob.pose.bones[c].rotation_euler = e
            C.update(); R.key_controls(names, f, switch_props=False)
        sc.frame_set(11); C.vl.update()
        before = {c: list(np.degrees(ob.pose.bones[c].rotation_euler)) for c, *_ in chans}
        base_r, base_m, _ = ctrl_rot_steps(range(1, 22)); sc.frame_set(11); C.vl.update()
        if kind.startswith("keys only"):
            R.key_controls(names, 11, switch_props=False); written = names
        else:
            disp = R.fwd * 0.06 * H if kind.startswith("hand") else R.fwd * 0.0
            sess, pose = C.drag(R.role("hand"), disp)
            R.key_controls(sess.controls, 11, switch_props='changed', changed_switches=[]); written = sess.controls
        sc.frame_set(11); C.vl.update()
        after = {c: list(np.degrees(ob.pose.bones[c].rotation_euler)) for c, *_ in chans}
        r_, m_, at = ctrl_rot_steps(range(1, 22))
        row = dict(case=label, kind=kind, euler_at_11_before=before, euler_at_11_after_key=after, baseline_max_step_deg=base_r, baseline_max_step_mesh_mm=base_m, max_step_deg=r_, max_step_mesh_mm=m_, at_frame=at)
        out["euler"].append(row)
        log("EULER %-66s %-38s | at 11 before %s after %s | largest step between frames: before %.1f deg / %.1f mm, after %.1f deg / %.1f mm (frame %s)" % (
            label, kind, {c: [round(x, 1) for x in v] for c, v in before.items()}, {c: [round(x, 1) for x in v] for c, v in after.items()}, base_r, base_m, r_, m_, at))
        R.clear_animation(); C.restore_props(props)
rv.dump("knee_euler.json", out)
log("DONE")
