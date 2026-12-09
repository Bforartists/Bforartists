"""Cause of the pinned-foot failures on the hips drag (88 mm after the IK foot target moved down; 43 / 89 mm misses after a foot turn).
Part A: IK foot target moved down by different amounts; gap between the IK target and the foot it drives; the tool's hips drag; the rig alone
with the body control lowered by the same amount; auto_stretch 1; the target snapped onto the foot before the drag (a candidate rule).
Part B: foot turned (FK X, IK Y): the solver alone from the read pose, with map variants (foot box, ankle rule) to find the limit that stops the hips."""
import sys, os, json, copy; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
from rv import np, bpy, log, pp, math
from mathutils import Matrix

C = rv.Ctx(); R = C.R; ob = C.ob; H = R.height; HR = C.HR
hips = R.role("hips"); DISP = -R.up * 0.05 * H
out = dict(partA=[], partB=[])


def leg_geom(side):
    hip = C.bone_world("thigh_twist." + side); knee = C.bone_world("leg_stretch." + side); ank = C.bone_world("foot." + side)
    L = np.linalg.norm(knee - hip) + np.linalg.norm(ank - knee); d = np.linalg.norm(ank - hip)
    return float(L * 1e3), float(d * 1e3)


def ik_gap(side):
    """distance between the ankle the IK target asks for (rest offset carried by the control) and the ankle the rig shows"""
    c = "c_foot_ik." + side; b = ob.data.bones; Mw = np.array(ob.matrix_world)
    off = np.array(b["foot." + side].head_local) - np.array(b[c].head_local)
    Rr = np.array(b[c].matrix_local)[:3, :3]; Mc = np.array(ob.pose.bones[c].matrix); Rc = Mc[:3, :3] / np.linalg.norm(Mc[:3, :3], axis=0)
    want = Mc[:3, 3] + Rc @ Rr.T @ off
    return float(np.linalg.norm(Mw[:3, :3] @ want + Mw[:3, 3] - C.bone_world("foot." + side)) * 1e3)


def snap_target_to_foot(side):
    """move the IK foot control so that the ankle it asks for is where the rig's ankle is now (the pose does not change if the leg was at full reach)"""
    c = "c_foot_ik." + side; b = ob.data.bones; Mw = np.array(ob.matrix_world)
    off = np.array(b["foot." + side].head_local) - np.array(b[c].head_local)
    Rr = np.array(b[c].matrix_local)[:3, :3]; Mc = np.array(ob.pose.bones[c].matrix); Rc = Mc[:3, :3] / np.linalg.norm(Mc[:3, :3], axis=0)
    want_w = Mw[:3, :3] @ (Mc[:3, 3] + Rc @ Rr.T @ off) + Mw[:3, 3]
    C.move_world(c, C.bone_world("foot." + side) - want_w)


def body_lower(d):
    C.move_world("c_root_master.x", -R.up * d)


cases = [("rest", None, 0.0), ("down 0.005 H", "l", 0.005), ("down 0.01 H", "l", 0.01), ("down 0.02 H", "l", 0.02), ("down 0.04 H", "l", 0.04), ("down 0.08 H (kit start)", "l", 0.08), ("down 0.12 H", "l", 0.12)]
for label, side, amt in cases:
    for variant in ("as found", "auto_stretch 1", "target snapped to the foot"):
        if variant != "as found" and amt == 0.0: continue
        props0 = C.snap_props(); C.reset("ik")
        if variant == "auto_stretch 1": C.prop("c_foot_ik.l", "auto_stretch", 1.0)
        if side: C.move_world("c_foot_ik." + side, -R.up * amt * HR)
        gap0 = ik_gap("l"); L, d = leg_geom("l"); M_before = C.mesh_pts()
        if variant == "target snapped to the foot": snap_target_to_foot("l")
        snap_change = float(np.linalg.norm(C.mesh_pts() - M_before, axis=1).max() * 1e3); gap1 = ik_gap("l")
        F0 = {s: C.foot_state(s) for s in "lr"}
        # the tool: hips drag 0.05 H down, feet pinned
        st = {p.name: (tuple(p.location), tuple(p.rotation_euler), tuple(p.rotation_quaternion)) for p in ob.pose.bones}
        sess, pose = C.drag(hips, DISP)
        F1 = {s: C.foot_state(s) for s in "lr"}; tool = {s: C.foot_moved(F0[s], F1[s]) for s in "lr"}
        hips_moved = float(np.linalg.norm(R.joint_world()[0][hips] - pose.P[hips]) * 1e3)
        # the rig alone: restore, lower the body control by the same world amount
        for p in ob.pose.bones: p.location, p.rotation_euler, p.rotation_quaternion = st[p.name]
        C.update(); F0b = {s: C.foot_state(s) for s in "lr"}; body_lower(0.05 * HR)
        F2 = {s: C.foot_state(s) for s in "lr"}; alone = {s: C.foot_moved(F0b[s], F2[s]) for s in "lr"}
        row = dict(start=label, variant=variant, target_down_mm=amt * HR * 1e3, gap_target_to_foot_mm=gap0, gap_after_snap_mm=gap1, snap_changed_mesh_mm=snap_change,
                   leg_length_mm=L, hip_to_ankle_mm=d, tool_hips_moved_mm=hips_moved, tool_foot_moved_mm=tool["l"][0], tool_foot_turned_deg=tool["l"][1],
                   tool_other_foot_mm=tool["r"][0], rig_alone_foot_moved_mm=alone["l"][0], rig_alone_foot_turned_deg=alone["l"][1], rig_alone_other_foot_mm=alone["r"][0])
        out["partA"].append(row)
        log("A %-24s %-26s gap %6.1f mm (after snap %5.2f, mesh changed %5.2f) | leg %.0f hip-ankle %.0f | TOOL hips %.1f, pinned foot %6.2f mm %5.1f deg (other %.2f) | RIG ALONE body -%.0f mm: foot %6.2f mm %5.1f deg" % (
            label, variant, gap0, gap1, snap_change, L, d, hips_moved, tool["l"][0], tool["l"][1], tool["r"][0], 0.05 * HR * 1e3, alone["l"][0], alone["l"][1]))
        C.restore_props(props0)

if "A" in rv.args():
    rv.dump("c88_A.json", out); log("DONE"); raise SystemExit
# ---------------- Part B: foot turned, hips do not go down
m0 = json.load(open(rv.MAP))
def variant_map(name, fn):
    m = copy.deepcopy(m0); fn(m); p = rv.OUT + "/map_var_%s.json" % name; json.dump(m, open(p, "w"), indent=1); return p
VAR = {"tester": rv.MAP,
       "no ankle rule": variant_map("norule", lambda m: [m["joints"][f].pop("rule") for f in ("foot_L", "foot_R")]),
       "foot box 1.5 rad": variant_map("footbox", lambda m: [m["joints"][f].__setitem__("box_rad", [[-1.5] * 3, [1.5] * 3]) for f in ("foot_L", "foot_R")]),
       "no rule + box 1.5": variant_map("norule_box", lambda m: [(m["joints"][f].pop("rule"), m["joints"][f].__setitem__("box_rad", [[-1.5] * 3, [1.5] * 3])) for f in ("foot_L", "foot_R")]),
       "shin hinge range 0..180 + no rule + box": variant_map("wide", lambda m: [(m["joints"][f].pop("rule"), m["joints"][f].__setitem__("box_rad", [[-1.5] * 3, [1.5] * 3])) for f in ("foot_L", "foot_R")] + [m["joints"][s]["hinge"].__setitem__("bend_deg", [-30, 180]) for s in ("shin_L", "shin_R")]),
       }
starts = [("fk foot X +30", "fk", lambda: C.rot("c_foot_fk.l", 0, 30.0)), ("fk foot X -30", "fk", lambda: C.rot("c_foot_fk.l", 0, -30.0)),
          ("ik foot target Y +30", "ik", lambda: C.rot("c_foot_ik.l", 1, 30.0)), ("ik foot target X +30", "ik", lambda: C.rot("c_foot_ik.l", 0, 30.0)),
          ("ik foot target Z +30", "ik", lambda: C.rot("c_foot_ik.l", 2, 30.0)), ("fk foot Y +30", "fk", lambda: C.rot("c_foot_fk.l", 1, 30.0))]
for vname, mp in VAR.items():
    Rv = pp.Rig(mp, rv.REV + "/tmp"); slv = Rv.make_solver(); hv = Rv.role("hips")
    for sname, mode, fn in starts:
        C.reset(mode); fn()
        for clamp in (True, False):
            pose = Rv.read_pose(clamp=clamp)[0]
            s = pp.DragSession(Rv, slv, "keep").press(pose.copy(), hv); t0 = pose.P[hv].copy()
            for k in np.linspace(0, 1, 21)[1:]: s.move(t0 + DISP * k)
            miss = float(np.linalg.norm(s.pose.P[hv] - (t0 + DISP)) * 1e3)
            pin = max(float(np.linalg.norm(s.pose.P[j] - p) * 1e3) for j, p in s.pins)
            # ankle angle about the lateral axis (rule component), before and after
            rl = {}
            for nm, ps in (("press", pose), ("end", s.pose)):
                j = Rv.S.idx["foot_L"]; Wrel = ps.W[Rv.S.parent[j]].T @ ps.W[j]
                rl[nm] = [round(float(x), 1) for x in np.degrees(np.array(Matrix(Wrel.tolist()).to_euler("XYZ")))]
            u = Rv.read_pose(clamp=False)[0]; c_ = Rv.read_pose(clamp=True)[0]; dd = np.degrees(np.linalg.norm(u.rv - c_.rv, axis=1)); kk = int(dd.argmax())
            out["partB"].append(dict(map=vname, start=sname, clamp=clamp, hips_miss_mm=miss, pins_mm=pin, foot_rel_euler_press=rl["press"], foot_rel_euler_end=rl["end"], clamp_deg=float(dd[kk]), clamp_joint=Rv.S.names[kk]))
            log("B %-40s %-22s clamp %-5s hips miss %6.2f mm pins %.3f | foot vs shin euler press %s end %s | read clamp %.1f deg at %s" % (vname, sname, clamp, miss, pin, rl["press"], rl["end"], dd[kk], Rv.S.names[kk]))
rv.dump("c88.json", out)
log("DONE")
