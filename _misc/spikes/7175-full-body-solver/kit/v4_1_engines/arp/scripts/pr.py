"""Own probe script for the ARP light biped (puppet kit v3 against v4.1).  Not part of the kit.
The kit is used only as the thing under test (Rig, DragSession, solver). Measurements read deform bones, controls and the evaluated mesh from Blender itself.

run:  bforartists -b --factory-startup <rig>.blend --python pr.py -- <section> <map.json> <out dir> [tag]
env:  PUPPET_CODE = folder of puppet.py under test (v3/code or v4_1/code); PUPPET_LIVE_LENGTHS 0/1 (v4.1 only)
sections: loc yaw scale switch reach euler drags
"""
import sys, os, json, math, hashlib
A = sys.argv[sys.argv.index("--") + 1:]
SECTION, MAP, OUT = A[0], A[1], A[2]; TAG = A[3] if len(A) > 3 else SECTION
CODE = os.environ.get("PUPPET_CODE", (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v4_1/code")).replace("\\", "/")
for _p in (CODE + "/solver", CODE):
    if _p not in sys.path: sys.path.insert(0, _p)
import bpy
import numpy as np
from mathutils import Matrix, Quaternion
import puppet as pp
import rigtools as rt

os.makedirs(OUT, exist_ok=True)
TMP = OUT + "/tmp"; os.makedirs(TMP, exist_ok=True)


def log(*a): print(*a, flush=True)


R = pp.Rig(MAP, TMP); S = R.S; ob = R.ob; vl = bpy.context.view_layer; sc = bpy.context.scene
H = R.height; HR = R.height / R.K; up, fwd, lat = R.up, R.fwd, R.lat
SLV = R.make_solver()
mesh = bpy.data.objects[R.map["meshes"][0]]
GRABS = [j for j in range(S.N) if not S.is_end[j]]
CTR = rt.written_controls(R)
POLES = [l["ik"]["pole"]["control"] for l in R.map["limbs"].values() if l.get("ik")]
TARGETS = [l["ik"]["target"]["control"] for l in R.map["limbs"].values() if l.get("ik")]
SW = [(l["switch"]["bone"]) for l in R.map["limbs"].values() if l.get("switch")]
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
INFO = dict(code=CODE, puppet_py_sha256=sha(pp.__file__), map=os.path.basename(MAP), map_sha256=sha(MAP), section=SECTION, height_m=H, live_lengths_env=os.environ.get("PUPPET_LIVE_LENGTHS"),
            blender=bpy.app.version_string)
RES = {}


def dump(name, obj):
    d = dict(obj); d["info"] = INFO; pp.dumpj(os.path.join(OUT, name), d)


def update(): ob.update_tag(); vl.update()


def reset(mode="fk", clear=True):
    for p in ob.pose.bones:
        p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.rotation_axis_angle = (0, 0, 1, 0); p.scale = (1, 1, 1)
    if clear: R.clear_animation()
    R.set_mode(mode); update()


def mesh_pts():
    dg = bpy.context.evaluated_depsgraph_get(); ev = mesh.evaluated_get(dg)
    n = len(ev.data.vertices); a = np.empty(n * 3, np.float32); ev.data.vertices.foreach_get("co", a)
    Mo = np.array(mesh.matrix_world); return a.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3]


def bone_world(n, end="head"):
    Mw = np.array(ob.matrix_world); pb = ob.pose.bones[n]
    return Mw[:3, :3] @ np.array(pb.head if end == "head" else pb.tail) + Mw[:3, 3]


def bone_rot(n):
    Mw = np.array(ob.matrix_world); M = np.array(ob.pose.bones[n].matrix)[:3, :3]; M = M / np.linalg.norm(M, axis=0); return Mw[:3, :3] @ M


def foot_state(side): return dict(ankle=bone_world("foot." + side), toe=bone_world("toes_01." + side, "tail"), rot=bone_rot("foot." + side))


def foot_moved(a, b):
    d = max(np.linalg.norm(a["ankle"] - b["ankle"]), np.linalg.norm(a["toe"] - b["toe"])) * 1e3
    Rd = a["rot"].T @ b["rot"]; ang = math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(Rd) - 1) / 2)))); return float(d), float(ang)


def rot(c, axis, deg):
    p = ob.pose.bones[c]; m = Matrix.Rotation(math.radians(deg), 4, "XYZ"[axis])
    if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = p.rotation_quaternion @ m.to_quaternion()
    elif p.rotation_mode == 'AXIS_ANGLE':
        q = Quaternion(p.rotation_axis_angle[1:], p.rotation_axis_angle[0]) @ m.to_quaternion(); a, ang = q.to_axis_angle(); p.rotation_axis_angle = (ang, *a)
    else: p.rotation_euler = (p.rotation_euler.to_matrix() @ m.to_3x3()).to_euler(p.rotation_mode, p.rotation_euler)
    update()


def move_world(c, dw):
    p = ob.pose.bones[c]; l0 = np.array(p.location); update(); h0 = bone_world(c); J = np.zeros((3, 3))
    for i in range(3):
        v = l0.copy(); v[i] += 0.01; p.location = tuple(v); update(); J[:, i] = (bone_world(c) - h0) / 0.01
    free = [i for i in range(3) if not p.lock_location[i]]; d = np.zeros(3)
    if free: x, *_ = np.linalg.lstsq(J[:, free], np.array(dw, float), rcond=None); d[free] = x
    p.location = tuple(l0 + d); update()


def M(c, v): move_world(c, np.array(v) * HR)
def T(c, a, d): rot(c, a, d)
def P(b, k, v): ob.pose.bones[b][k] = type(ob.pose.bones[b][k])(v); update()


def fk_asym():
    T("c_spine_01.x", 0, 12); T("c_spine_02.x", 2, -10); T("c_neck.x", 0, 10); T("c_head.x", 2, 20)
    T("c_shoulder.l", 2, 10); T("c_arm_fk.l", 0, 40); T("c_arm_fk.l", 2, -20); T("c_forearm_fk.l", 2, -45); T("c_hand_fk.l", 0, 25); T("c_hand_fk.l", 1, 20)
    T("c_arm_fk.r", 0, -30); T("c_forearm_fk.r", 2, 60); T("c_hand_fk.r", 2, -20)
    T("c_thigh_fk.l", 0, -35); T("c_leg_fk.l", 2, 40); T("c_foot_fk.l", 0, 15); T("c_thigh_fk.r", 0, 15); T("c_leg_fk.r", 2, -15)


def ik_pose():
    M("c_root_master.x", -0.04 * up + 0.02 * fwd); M("c_foot_ik.l", 0.06 * fwd + 0.03 * up); T("c_foot_ik.l", 0, 15); M("c_foot_ik.r", -0.04 * fwd)
    M("c_hand_ik.l", 0.1 * fwd + 0.15 * up); T("c_hand_ik.l", 1, 25); M("c_hand_ik.r", 0.05 * lat + 0.05 * fwd + 0.1 * up); M("c_leg_pole.l", 0.05 * lat); M("c_arms_pole.r", -0.05 * up)


def sw_all(v):
    for b in SW: P(b, "ik_fk_switch", v)


def read(): return R.read_pose()[0]


def pose_snapshot(): return rt.snap_all(R)


def touch_all(snap, label=""):
    """zero-length drag on every non-tip joint from the start in `snap`: worst mesh / rig change, controls changed, pole world move, body control turn"""
    M0 = mesh_pts(); D0 = rt.def_points(R); B0 = {c: rt.matrix_basis(R, c) for c in CTR}; W0 = {c: bone_world(c) for c in POLES + TARGETS}
    worst = dict(mesh=(0.0, None), rig=(0.0, None)); per = {}; pole = (0.0, None); tgt = (0.0, None)
    for g in GRABS:
        rt.restore_all(R, snap); pose = read(); sess = pp.DragSession(R, SLV, "keep").press(pose.copy(), g)
        p0 = sess.pose0 if hasattr(sess, "pose0") else pose
        sess.move(p0.P[g].copy()); sess.write_step(); sess.release(); update()
        dm = rt.maxd(M0, mesh_pts()); dd = rt.maxd(D0, rt.def_points(R))
        if dm > worst["mesh"][0]: worst["mesh"] = (dm, S.names[g])
        if dd > worst["rig"][0]: worst["rig"] = (dd, S.names[g])
        for c in CTR:
            l_, r_ = rt.basis_change(B0[c], rt.matrix_basis(R, c)); o = per.get(c, [0.0, 0.0]); per[c] = [max(o[0], l_), max(o[1], r_)]
        for c in POLES:
            d = float(np.linalg.norm(bone_world(c) - W0[c]) * 1e3)
            if d > pole[0]: pole = (d, c)
        for c in TARGETS:
            d = float(np.linalg.norm(bone_world(c) - W0[c]) * 1e3)
            if d > tgt[0]: tgt = (d, c)
    rt.restore_all(R, snap)
    changed = {c: [round(v[0], 3), round(v[1], 3)] for c, v in per.items() if v[0] > 0.01 or v[1] > 0.01}
    return dict(touch_mesh_mm=worst["mesh"][0], touch_mesh_grab=worst["mesh"][1], touch_rig_mm=worst["rig"][0], pole_world_move_mm=pole[0], pole_worst=pole[1], ik_target_world_move_mm=tgt[0],
                control_loc_change_max_mm=max([v[0] for v in per.values()] or [0.0]), control_turn_max_deg=max([v[1] for v in per.values()] or [0.0]), controls_changed_mm_deg=changed)


ROLEDEF = {"hand": ("hand.r", fwd * 0.06 * H), "hips": ("root.x", -up * 0.05 * H), "chest": ("spine_02.x", (fwd * 0.05 - up * 0.02) * H), "foot": ("foot.l", (fwd * 0.06 + up * 0.02) * H)}


def real_drag(snap, role, n=20):
    """a real drag of the role's joint (feet pinned; for the foot role the other foot is pinned). Rig-side numbers from deform bones."""
    rt.restore_all(R, snap); bn, disp = ROLEDEF[role]; j = R.role(role); pins = list(R.map["pins"]["default"])
    if role == "foot": pins = [p for p in pins if p != R.part_of(S.names[j])]
    F0 = {s: foot_state(s) for s in "lr"}; x0 = bone_world(bn); M0 = mesh_pts()
    tr0 = R.map.get("translate", {}).get("control"); Bb = rt.matrix_basis(R, tr0) if tr0 else None
    pose = read(); sess = pp.DragSession(R, SLV, "keep", pinned=pins).press(pose.copy(), j); t0 = pose.P[j].copy()
    for k in np.linspace(0, 1, n + 1)[1:]: sess.move(t0 + disp * k); sess.write_step()
    sess.release(); update()
    tr = R.map.get("translate", {}).get("control"); body_turn = rt.basis_change(Bb, rt.matrix_basis(R, tr))[1] if tr else None
    F1 = {s: foot_state(s) for s in "lr"}; pinned_sides = ["r"] if role == "foot" else ["l", "r"]
    mv = [foot_moved(F0[s], F1[s]) for s in pinned_sides]
    miss = float(np.linalg.norm(bone_world(bn) - (x0 + disp / R.K)) * 1e3)
    sk = float(np.linalg.norm(sess.pose.P[j] - (pose.P[j] + disp)) * 1e3)
    u = R.read_pose(clamp=False)[0]; rt.restore_all(R, snap); c_ = R.read_pose(clamp=True)[0]; dd = np.degrees(np.linalg.norm(u.rv - c_.rv, axis=1))
    return dict(role=role, target_miss_mm=miss, skeleton_miss_mm=sk, pinned_foot_moved_mm=max(m[0] for m in mv), pinned_foot_turned_deg=max(m[1] for m in mv), body_control_turned_by_drag_deg=body_turn,
                disp_mm=float(np.linalg.norm(disp) * 1e3))


def start_run(name, mode, fn, roles=("hand", "hips"), do_touch=True, extra=None):
    props = {}
    for p in ob.pose.bones:
        for k in p.keys():
            v = p[k]
            if isinstance(v, (int, float)) and not isinstance(v, bool): props[(p.name, k)] = v
    reset(mode); sc.frame_set(1); fn(); update(); snap = pose_snapshot()
    row = dict(start=name, mode=mode, limb_modes={ln: R.limb_mode_found(ln) for ln in R.limbs})
    u = R.read_pose(clamp=False)[0]; c_ = R.read_pose(clamp=True)[0]; dd = np.degrees(np.linalg.norm(u.rv - c_.rv, axis=1)); k = int(dd.argmax()); row["limit_clamp_deg"] = float(dd[k]); row["limit_clamp_joint"] = S.names[k]
    if do_touch: row.update(touch_all(snap))
    for r in roles: row[r] = real_drag(snap, r)
    if extra: row.update(extra)
    rt.restore_all(R, snap)
    for (b, k), v in props.items(): ob.pose.bones[b][k] = v
    update()
    s = "ROW %-52s %-2s clamp %5.1f" % (name, mode, row["limit_clamp_deg"])
    if do_touch: s += " | touch mesh %8.3f mm rig %8.3f, ctrl move %.3f mm turn %.3f deg, pole %.3f mm" % (row["touch_mesh_mm"], row["touch_rig_mm"], row["control_loc_change_max_mm"], row["control_turn_max_deg"], row["pole_world_move_mm"])
    for r in roles: s += " | %s: miss %.2f mm, pinned foot %.2f mm %.1f deg" % (r, row[r]["target_miss_mm"], row[r]["pinned_foot_moved_mm"], row[r]["pinned_foot_turned_deg"])
    log(s); return row


# =================================================================================================
def sec_loc():
    rows = []
    for c in ("c_root.x", "c_spine_01.x", "c_spine_02.x", "c_neck.x", "c_head.x", "c_shoulder.l"):
        for mode in ("fk", "ik"):
            for mm in (30.0, 54.0):
                rows.append(start_run("loc|%s|fwd|%dmm" % (c, mm), mode, lambda c=c, mm=mm: move_world(c, fwd * mm * 1e-3)))
    for mm in (30.0, 54.0):
        rows.append(start_run("loc|c_arm_fk.l|up|%dmm" % mm, "fk", lambda mm=mm: move_world("c_arm_fk.l", up * mm * 1e-3)))
    dump("probe_loc.json", dict(rows=rows))


def sec_yaw():
    rows = []
    for mode in ("fk", "ik"):
        for deg in (35.0, 90.0):
            rows.append(start_run("bodyyaw|c_root_master.x|Y|%d" % deg, mode, lambda deg=deg: T("c_root_master.x", 1, deg), extra=dict(yaw_deg=deg)))
    dump("probe_yaw.json", dict(rows=rows))


def sec_scale():
    rows = []
    def sc_(c, v): ob.pose.bones[c].scale = (v, v, v); update()
    rows.append(start_run("scale|c_root.x|1.2|fk", "fk", lambda: sc_("c_root.x", 1.2)))
    rows.append(start_run("scale|c_root.x|1.2|ik", "ik", lambda: sc_("c_root.x", 1.2)))
    rows.append(start_run("scale|c_foot_fk.l|1.2|fk", "fk", lambda: sc_("c_foot_fk.l", 1.2)))
    rows.append(start_run("scale|c_root.x|1.2 + fk pose", "fk", lambda: (fk_asym(), sc_("c_root.x", 1.2))))
    dump("probe_scale.json", dict(rows=rows))


def sec_switch():
    rows = []
    rows.append(start_run("switch 0.5 all limbs, rest", "ik", lambda: sw_all(0.5)))
    rows.append(start_run("switch 0.5 all limbs, FK and IK posed differently", "ik", lambda: (ik_pose(), fk_asym(), sw_all(0.5))))
    rows.append(start_run("switch 0.3 legs, IK pose", "ik", lambda: (ik_pose(), [P(b, "ik_fk_switch", 0.3) for b in ("c_foot_ik.l", "c_foot_ik.r")])))
    rows.append(start_run("switch 0.7 legs, IK pose", "ik", lambda: (ik_pose(), [P(b, "ik_fk_switch", 0.7) for b in ("c_foot_ik.l", "c_foot_ik.r")])))
    rows.append(start_run("switch 0.5 arms only, IK pose", "ik", lambda: (ik_pose(), [P(b, "ik_fk_switch", 0.5) for b in ("c_hand_ik.l", "c_hand_ik.r")])))
    dump("probe_switch.json", dict(rows=rows))


def sec_reach():
    """IK foot target below the straight leg's reach; hips drag; the rig alone lowering the body by the same amount; also an IK hand target pushed out"""
    rows = []
    dispH = -up * 0.05 * H
    for variant in ("as found", "auto_stretch 1"):
        for amt in (0.0, 0.005, 0.01, 0.02, 0.04, 0.08, 0.12):
            props = {(p.name, k): p[k] for p in ob.pose.bones for k in p.keys() if isinstance(p[k], (int, float)) and not isinstance(p[k], bool)}
            reset("ik")
            if variant == "auto_stretch 1": P("c_foot_ik.l", "auto_stretch", 1.0)
            if amt > 0: M("c_foot_ik.l", -up * amt)
            snap = pose_snapshot(); F0 = {s: foot_state(s) for s in "lr"}
            row = real_drag(snap, "hips"); row.update(variant=variant, target_down_mm=amt * HR * 1e3)
            rt.restore_all(R, snap); update(); F0b = {s: foot_state(s) for s in "lr"}
            move_world("c_root_master.x", -up * 0.05 * HR); F2 = {s: foot_state(s) for s in "lr"}
            row["rig_alone_body_lowered_foot_moved_mm"] = foot_moved(F0b["l"], F2["l"])[0]
            rows.append(row)
            log("REACH %-15s target down %6.1f mm: hips drag miss %.2f mm, pinned foot moved %.2f mm %.1f deg | rig alone (body lowered %.0f mm, no tool): foot %.2f mm" % (variant, amt * HR * 1e3, row["target_miss_mm"], row["pinned_foot_moved_mm"], row["pinned_foot_turned_deg"], 0.05 * HR * 1e3, row["rig_alone_body_lowered_foot_moved_mm"]))
            rt.restore_all(R, snap)
            for (b, k), v in props.items(): ob.pose.bones[b][k] = v
            update()
    hand_rows = []
    for amt in (0.0, 0.04, 0.08, 0.12):
        hand_rows.append(start_run("ik hand target pushed out %.2f H" % amt, "ik", lambda amt=amt: M("c_hand_ik.r", -lat * amt) if amt else None, roles=("hand", "hips"), do_touch=False))
    dump("probe_reach.json", dict(rows=rows, hand_rows=hand_rows))


def sec_drags():
    rows = []
    starts = [("rest fk", "fk", lambda: None), ("rest ik", "ik", lambda: None), ("fk asymmetric", "fk", fk_asym), ("ik pose", "ik", ik_pose),
              ("c_root.x moved fwd 54 mm", "fk", lambda: move_world("c_root.x", fwd * 0.054)), ("c_head.x moved fwd 54 mm", "fk", lambda: move_world("c_head.x", fwd * 0.054)),
              ("body yaw 35 (fk)", "fk", lambda: T("c_root_master.x", 1, 35.0)), ("body yaw 35 (ik)", "ik", lambda: T("c_root_master.x", 1, 35.0)),
              ("c_root.x scaled 1.2", "fk", lambda: (setattr(ob.pose.bones["c_root.x"], "scale", (1.2, 1.2, 1.2)), update())),
              ("ik foot target down 0.08 H", "ik", lambda: M("c_foot_ik.l", -up * 0.08))]
    for n, m, f in starts: rows.append(start_run(n, m, f, roles=("hand", "hips", "chest", "foot"), do_touch=False))
    dump("probe_drags.json", dict(rows=rows))


def sec_euler():
    """keys made with the rig's own controls (Euler) near and past 180 deg, then a touch / hand drag at frame 11 with the tool's key step; largest step between neighbouring frames"""
    out = []
    def steps(frames):
        prevR = prevM = None; wr = wm = 0.0; at = None
        defs = [b.name for b in ob.data.bones if b.use_deform]
        for f in frames:
            sc.frame_set(f); vl.update(); Rs = [bone_rot(n) for n in defs]; Mx = mesh_pts()
            if prevR is not None:
                a = max(math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(x.T @ y) - 1) / 2)))) for x, y in zip(prevR, Rs)); m = float(np.linalg.norm(Mx - prevM, axis=1).max() * 1e3)
                if a > wr: wr, at = a, f
                wm = max(wm, m)
            prevR, prevM = Rs, Mx
        return wr, wm, at
    CASES = [("turning around: c_root_master.x yaw 150 -> 230 deg, FK", "fk", [("c_root_master.x", 1, 150.0, 230.0)]),
             ("turning around: c_root_master.x yaw and both c_foot_ik yaw 150 -> 230, IK", "ik", [("c_root_master.x", 1, 150.0, 230.0), ("c_foot_ik.l", 2, 150.0, 230.0), ("c_foot_ik.r", 2, 150.0, 230.0)]),
             ("small turn: c_root_master.x yaw 10 -> 60, FK", "fk", [("c_root_master.x", 1, 10.0, 60.0)]),
             ("head turn: c_head.x yaw 60 -> 100, FK", "fk", [("c_head.x", 1, 60.0, 100.0)])]
    for label, mode, chans in CASES:
        for kind in ("keys only", "touch (zero-length drag)", "hand drag 0.06 H"):
            reset(mode); sc.frame_set(1)
            names = list(dict.fromkeys([it[0] for it in R.plan("keep")] + [c for c, *_ in chans]))
            for f, k in ((1, 0), (21, 1)):
                reset(mode, clear=False)
                for c, ax, a0, a1 in chans:
                    e = list(ob.pose.bones[c].rotation_euler); e[ax] = math.radians((a0, a1)[k]); ob.pose.bones[c].rotation_euler = e
                update(); R.key_controls(names, f, switch_props=False)
            sc.frame_set(11); vl.update(); b_r, b_m, _ = steps(range(1, 22)); sc.frame_set(11); vl.update()
            if kind == "keys only": R.key_controls(names, 11, switch_props=False)
            else:
                j = R.role("hand"); disp = fwd * (0.06 * H if kind.startswith("hand") else 0.0)
                pose = read(); sess = pp.DragSession(R, SLV, "keep").press(pose.copy(), j); t0 = pose.P[j].copy()
                for kk in np.linspace(0, 1, 21)[1:]: sess.move(t0 + disp * kk); sess.write_step()
                if kind.startswith("touch"): sess.move(t0.copy() if not hasattr(sess, "pose0") else sess.pose0.P[j].copy()); sess.write_step()
                sess.release(); R.key_controls(sess.controls, 11, switch_props='changed', changed_switches=[])
            sc.frame_set(11); vl.update(); r_, m_, at = steps(range(1, 22))
            out.append(dict(case=label, kind=kind, baseline_step_deg=b_r, baseline_step_mm=b_m, step_deg=r_, step_mm=m_, frame=at))
            log("EULER %-72s %-26s step before %.1f deg %.1f mm | after %.1f deg %.1f mm (frame %s)" % (label, kind, b_r, b_m, r_, m_, at))
            R.clear_animation()
    dump("probe_euler.json", dict(rows=out))


{"loc": sec_loc, "yaw": sec_yaw, "scale": sec_scale, "switch": sec_switch, "reach": sec_reach, "drags": sec_drags, "euler": sec_euler}[SECTION]()
log("DONE", SECTION)
