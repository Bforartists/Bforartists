"""Map check by posing (run it before the test, see MAP_GUIDE.md). Generic: the rig map only. Returns a dict with a list of problems.
bforartists -b --factory-startup <rig>.blend --python run_headless.py -- check <map.json> <results dir> <tmp dir>
It does not change the file on disk. It poses the rig in memory (the pose channels are zeroed and the limb switches are set to FK/IK explicitly)."""
import math
import numpy as np
import bpy
import puppet as pp
from puppet import Pose, rot_angle_deg
import rigtools as rt
from mathutils import Quaternion  # V6 (item 9)

AXIS_TOL_DEG = 2.0      # a hinge axis in the map further than this from the axis the rig's own control turns the joint about is a problem


def written_all(R):  # V5
    return sorted(set(it[0] for it in R.plan("fk") + R.plan("ik")))  # V5


def override_scan(R):  # V5
    """V5 (e): the written controls a constraint replaces right now (replace_info >= 0.999 on a channel the tool writes)"""
    out = []  # V5
    for c in written_all(R):  # V5
        lo, ro = R.replace_info(c)  # V5
        if lo >= pp.FULL_INFL or ro >= pp.FULL_INFL: out.append(dict(control=c, location_replaced=round(lo, 3), rotation_replaced=round(ro, 3)))  # V5
    return out  # V5


def switch_states(R):  # V5
    """V5 (e): every state of every switch the map names: the stored state, all limbs FK, all limbs IK, and each switch (limb switch, pole enable) set to each of its two values
    with the others as stored. Returns [(label, [(bone, prop, value)])]"""  # V5
    st = [("stored", []), ("all_fk", "fk"), ("all_ik", "ik")]  # V5
    for ln, lm in R.limbs.items():  # V5
        sw = lm.get("switch")  # V5
        if sw:  # V5
            st.append(("%s switch=fk" % ln, [(sw["bone"], sw["prop"], sw["fk"])])); st.append(("%s switch=ik" % ln, [(sw["bone"], sw["prop"], sw["ik"])]))  # V5
        pe = ((lm.get("ik") or {}).get("pole") or {}).get("enable")  # V5
        if pe:  # V5
            st.append(("%s pole=on" % ln, [(pe["bone"], pe["prop"], pe["on"])])); st.append(("%s pole=off" % ln, [(pe["bone"], pe["prop"], pe["off"])]))  # V5
    return st  # V5


def shared_control(R, jn, c):  # V5
    """V5 (e): does the control c, turned alone at rest, move joints that are neither the joint jn nor below it? (one control for several joints: spines, twist, shared hips)"""
    S = R.S; j = S.idx[jn]; ax = rt.free_rot_axes(R, c)  # V5
    if not ax: return []  # V5
    R.reset_pose("fk"); R.update(); P0, D0 = R.joint_world()  # V5
    rt.set_rot(R, c, ax[0], math.degrees(0.15)); R.update(); P1, D1 = R.joint_world(); R.reset_pose("fk")  # V5
    below = set([j] + [k for k in range(S.N) if S.anc[k, j]])  # V5
    out = []  # V5
    for k in range(S.N):  # V5
        if k in below or S.is_end[k]: continue  # V5
        if rot_angle_deg(D1[k], D0[k]) > 1.0 or np.linalg.norm(P1[k] - P0[k]) * 1e3 > 1.0: out.append(S.names[k])  # V5
    return out  # V5


def auto_scenarios(R):  # V6 (item 9): a map without a scenarios table (an automatic map, a tentacle, a quadruped): reach / crouch / step are made from the skeleton: the tip farthest from the root forward, the root down, the second farthest tip up. In memory only, the map file is not touched
    S = R.S; m = R.map; sc = m.setdefault("scenarios", {}); tips = [i for i in range(S.N) if S.is_end[i]]
    if not tips: tips = [i for i in range(S.N) if not any(S.parent[k] == i for k in range(S.N))] or [S.N - 1]
    far = sorted(tips, key=lambda i: -float(np.linalg.norm(S.P0[i] - S.P0[0])))
    if "reach" not in sc: sc["reach"] = dict(joint=S.names[far[0]], fwd=0.3, up=0.1, inward=0.0, pins=[])
    if "crouch" not in sc: sc["crouch"] = dict(joint=S.names[0], fwd=0.0, up=-0.15, inward=0.0, pins=[])
    if "step" not in sc: sc["step"] = dict(joint=S.names[far[1] if len(far) > 1 else far[0]], fwd=0.2, up=0.15, inward=0.0, pins=[])


def straight_at_rest(R):  # V6 (item 4): the rig builder's job, the tool does not guess a bend direction: say which limb middle joints are straight at rest
    S = R.S; rows = []
    try: chains = R.make_solver("puppet").limb_chains
    except Exception: chains = []
    for (r, mi, e, L) in chains:
        a = S.P0[mi] - S.P0[r]; b = S.P0[e] - S.P0[mi]
        ang = math.degrees(math.acos(max(-1.0, min(1.0, float(a @ b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12)))))
        rows.append(dict(joint=S.names[mi], limb_root=S.names[r], limb_end=S.names[e], rest_bend_deg=round(ang, 2), straight=bool(ang < STRAIGHT_DEG)))
    return rows


def twist_check(R, deg=20.0, tol=5.0):  # V6 (item 9): the trunk twist check of the CloudRig review (twistchk.py): every control the map writes for a trunk joint is turned about its own bone axis by +-deg and +2 deg and the pose is read as a press reads it; FAIL when the twist adds more than tol mm to the read-back gap
    S = R.S; SPm = pp.SP; st = SPm.derive_stages(S, R.up, R.map.get("solver", {}).get("stages")); trunk = set(int(j) for j in st["trunk_set"]) | {0}
    for g in R.map.get("solver", {}).get("share_groups", []): trunk |= set(S.idx[n] for n in g)
    ctrls = []
    for c, kind, j, g in R.plan("keep"):
        if kind == "pole": continue
        if j in S.idx and S.idx[j] in trunk and c not in [x[0] for x in ctrls]: ctrls.append((c, kind, j))
    def gap():
        P, D = R.joint_world(); pose = R.read_pose(clamp=False)[0]; return float(np.linalg.norm(pose.P - P, axis=1).max() / R.K * 1e3)
    def set_rot(pb, q):
        if pb.rotation_mode == 'QUATERNION': pb.rotation_quaternion = q
        elif pb.rotation_mode == 'AXIS_ANGLE': ax, an = q.to_axis_angle(); pb.rotation_axis_angle = (an, *ax)
        else: pb.rotation_euler = q.to_euler(pb.rotation_mode)
    R.update(); base = gap(); rows = []
    for c, kind, j in ctrls:
        pb = R.pb[c]; lo, ro = R.replace_info(c) if R.has_cons[c] else (0.0, 0.0); row = dict(control=c, joint=j)
        if ro >= 0.999: row["skipped"] = "rotation replaced by a constraint in this state"; rows.append(row); continue
        q0 = (pb.rotation_quaternion.copy() if pb.rotation_mode == 'QUATERNION' else (Quaternion(pb.rotation_axis_angle[1:], pb.rotation_axis_angle[0]) if pb.rotation_mode == 'AXIS_ANGLE' else pb.rotation_euler.to_quaternion()))
        res = {}
        for a in (deg, -deg, 2 * deg):
            set_rot(pb, q0 @ Quaternion((0, 1, 0), math.radians(a))); R.update(); res[a] = gap()
        set_rot(pb, q0); R.update()
        row["added_mm"] = round(max(res[deg], res[-deg]) - base, 2); row["added_2x_mm"] = round(res[2 * deg] - base, 2); row["verdict"] = "FAIL" if row["added_mm"] > tol else "pass"; rows.append(row)
    return dict(base_gap_mm=round(base, 2), rows=rows, fail=[r["control"] for r in rows if r.get("verdict") == "FAIL"], deg=deg, tol_mm=tol)


def roundtrip_check(R, n=12, seed=1, amp=0.5, tol_deg=2.0, tol_mm=1.0):  # V6 (item 9): the random pose read-back check of the Rig Creator review (rtcheck.py): n random combined poses inside the map's limits are written with fit() and read back with the press read (soft, exact); FAIL when a joint is read more than tol_deg or tol_mm away
    S = R.S; rng = np.random.default_rng(seed); ne = [i for i in range(S.N) if not S.is_end[i]]; per = {S.names[i]: dict(rot=0.0, mm=0.0) for i in ne}; rows = []
    groups = [[S.idx[j] for j in g] for g in R.map.get("solver", {}).get("share_groups", [])]
    for t in range(n):
        rv = np.zeros((S.N, 3))
        for j in S.dof_joints:
            if S.is_hinge[j]: rv[j] = S.hinge_axis_loc[j] * rng.uniform(-1.0, 1.0) * 1.0
            elif j == 0: rv[j] = rng.uniform(-0.15, 0.15, 3)
            else: rv[j] = rng.uniform(-amp, amp, 3)
        rv = S.clamp(rv)
        for g in groups:
            mean = np.mean([S.Q[j] @ rv[j] for j in g], axis=0)
            for j in g: rv[j] = S.Q[j].T @ mean
        rv = S.clamp(rv); pose = Pose(S, S.P0[0].copy(), rv)
        R.reset_pose("fk"); R.fit(pose, "fk"); P, D = R.joint_world(); rd = R.read_pose()[0]
        ang = np.array([rot_angle_deg(D[i], rd.W[i]) if not S.is_end[i] else 0.0 for i in range(S.N)]); dist = np.linalg.norm(rd.P - P, axis=1) / R.K * 1e3
        for i in ne: d_ = per[S.names[i]]; d_["rot"] = max(d_["rot"], float(ang[i])); d_["mm"] = max(d_["mm"], float(dist[i]))
        rows.append(dict(pose=t, rot_max_deg=round(float(ang.max()), 2), mm_max=round(float(dist.max()), 3)))
    bad = {k: dict(rot=round(v["rot"], 2), mm=round(v["mm"], 2)) for k, v in per.items() if v["rot"] > tol_deg or v["mm"] > tol_mm}
    return dict(n=n, seed=seed, rows=rows, per_joint_bad=bad, rot_max_deg=round(max(r["rot_max_deg"] for r in rows), 2), mm_max=round(max(r["mm_max"] for r in rows), 3), verdict="FAIL" if bad else "PASS")


def limb_roll_check(R, amp=0.3, tol_deg=2.0, tol_mm=1.0):  # V61 (item 7): the limb roll read-back test of the Rig Creator review (rtcheck.py part A). Every FK control the map writes is turned alone by 0.3 rad about each axis of its joint (twist = roll included), the pose is WRITTEN with fit() and the rig's joint rotations are compared with the rotations that were written (not with the press read: that reads the same bones it is compared with, a map that reads a bone carrying only part of the roll passes every self-consistent test: Rigify DEF-read map rolls 17.2 deg, Rig Creator rc_spine1 8.6 / 11.2 deg, nothing moves when a straight arm is rolled). FAIL: a joint rotation off by more than tol_deg, or the clamped press read 1 mm off the rig
    S = R.S; rows = []; SPm = pp.SP; st = SPm.derive_stages(S, R.up, R.map.get("solver", {}).get("stages")); trunk = set(int(j) for j in st["trunk_set"]) | {0}
    for g in R.map.get("solver", {}).get("share_groups", []): trunk |= set(S.idx[n] for n in g)
    for jn in R.map["fk"]:
        j = S.idx[jn]
        if j not in S.dof_joints: continue
        axes = [S.hinge_axis_loc[j]] if S.is_hinge[j] else [np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, 1.0])]
        for k, ax in enumerate(axes):
            rv = np.zeros((S.N, 3)); rv[j] = ax * amp; rv = S.clamp(rv)
            if np.linalg.norm(rv[j]) < 1e-6: continue
            pose = Pose(S, S.P0[0].copy(), rv); R.reset_pose("fk"); R.fit(pose, "fk"); P, D = R.joint_world()
            ang = np.array([rot_angle_deg(D[i], pose.W[i]) if not S.is_end[i] else 0.0 for i in range(S.N)])
            pc = R.read_pose(clamp=True)[0]; loss = np.linalg.norm(pc.P - P, axis=1) / R.K * 1e3
            w = int(np.argmax(ang)); rows.append(dict(joint=jn, axis=("hinge" if S.is_hinge[j] else "xyz"[k]), control=R.map["fk"][jn]["control"], rot_err_deg=round(float(ang.max()), 2), rot_worst=S.names[w], rot_worst_in_trunk=bool(w in trunk), press_read_loss_mm=round(float(loss.max()), 2)))
    R.reset_pose("fk")
    bad = [r for r in rows if r["press_read_loss_mm"] > tol_mm or (r["rot_err_deg"] > tol_deg and not r["rot_worst_in_trunk"])]  # a rotation error of the trunk that moves nothing (the half way spine twist of Rigify / Rig Creator, 3 to 17 deg, 0.0 mm) is the trunk twist check's business, not a failure here: the press read loss is the number that matters (Rig Creator review)
    return dict(amp_rad=amp, tol_deg=tol_deg, tol_mm=tol_mm, rows=rows, fail=bad, verdict="FAIL" if bad else "PASS")


STRAIGHT_DEG = 3.0   # V6 (item 4): a limb middle joint with less rest bend than this is "straight at rest"


def run(R):  # V6 (item 9): never leaves the rig changed: every pose channel and numeric property of the pose bones is restored (in memory; the file on disk is never written)
    snap = rt.snap_all(R)
    try: out = _run(R)
    finally:
        rt.restore_all(R, snap)
    after = rt.snap_all(R); out["restored"] = bool(after == snap)  # V6 (item 9)
    if not out["restored"]: out.setdefault("warnings", []).append("the rig pose could not be restored exactly after the check")
    return out


def _run(R):
    S = R.S; m = R.map; prob = []; out = dict(problems=prob, notes=[], warnings=[])  # V5
    # V5 (e): the stored state first (before anything is posed): a mapped control a constraint overrides there is not written by the tool
    ov = override_scan(R); out["overridden_in_stored_state"] = ov  # V5
    for o in ov: out["warnings"].append("control %s is overridden by a constraint in the rig's stored state (location replaced %.2f, rotation replaced %.2f): the tool will not write it there" % (o["control"], o["location_replaced"], o["rotation_replaced"]))  # V5
    # ---- 1. names exist
    for jn, e in m["joints"].items():
        if e["bone"] not in R.bones: prob.append("joint %s: bone %s not in the armature" % (jn, e["bone"]))
        elif e.get("read"):     # V4 (5.10): a joint with a "read" bone may use bones that are not deform bones; the read bone must exist and the rest check below must hold
            if e["read"] not in R.bones: prob.append("joint %s: read bone %s not in the armature" % (jn, e["read"]))
            elif not R.bones[e["read"]].use_deform: out["notes"].append("joint %s: read bone %s is not a deform bone (allowed with a read bone)" % (jn, e["read"]))
        elif not R.bones[e["bone"]].use_deform: prob.append("joint %s: bone %s is not a deform bone (allowed with a \"read\" bone in the map, or the mesh follows another bone)" % (jn, e["bone"]))
    for jn, e in m["fk"].items():
        if jn not in m["joints"]: prob.append("fk joint %s is not in joints" % jn)
        if e["control"] not in R.bones: prob.append("fk control %s not in the armature" % e["control"])
    for ln, lm in m["limbs"].items():
        for j in lm["joints"]:
            if j not in m["joints"]: prob.append("limb %s: joint %s not in joints" % (ln, j))
        sw = lm.get("switch")
        if sw:
            if sw["bone"] not in R.pb or sw["prop"] not in R.pb[sw["bone"]].keys(): prob.append("limb %s: switch property %s on %s not found" % (ln, sw["prop"], sw["bone"]))
        ik = lm.get("ik") or {}
        if ik.get("target") and ik["target"]["control"] not in R.bones: prob.append("limb %s: IK target %s not found" % (ln, ik["target"]["control"]))
        if ik.get("pole") and ik["pole"].get("control") and ik["pole"]["control"] not in R.bones: prob.append("limb %s: pole %s not found" % (ln, ik["pole"]["control"]))
        pe = (ik.get("pole") or {}).get("enable")
        if pe and (pe["bone"] not in R.pb or pe["prop"] not in R.pb[pe["bone"]].keys()): prob.append("limb %s: pole enable %s on %s not found" % (ln, pe["prop"], pe["bone"]))
    tr = m.get("translate")
    if tr and tr["control"] not in R.bones: prob.append("translate control %s not found" % tr["control"])
    for pid, js in m["pins"]["parts"].items():
        for j in js:
            if j not in S.idx: prob.append("pin part %s: joint %s not in joints" % (pid, j))
    for r in m.get("roles", {}).values():
        if r not in S.idx: prob.append("role joint %s not in joints" % r)
    for e in m["pins"].get("authored", []):        # V5 (stage 2): authored pins (off by default): joint, kind and an optional point along a bone
        if e.get("joint") not in S.idx: prob.append("authored pin %s: joint %s not in joints" % (e.get("id"), e.get("joint")))  # V5
        if e.get("kind", "loc") not in ("loc", "rot", "both"): prob.append("authored pin %s: kind %s is not loc, rot or both" % (e.get("id"), e.get("kind")))  # V5
        if e.get("along") and (e["along"][0] not in S.idx or not (0.0 <= float(e["along"][1]) <= 1.0)): prob.append("authored pin %s: along %s needs a joint and a fraction 0..1" % (e.get("id"), e["along"]))  # V5
    for e in m.get("locks", []):                   # V5 (stage 2): authored locks (off by default)
        if e.get("joint") not in S.idx: prob.append("authored lock %s: joint %s not in joints" % (e.get("id"), e.get("joint")))  # V5
    tr_ = m.get("translate")  # V5
    if tr_ and tr_.get("rotates") and tr_["control"] in [e["control"] for e in m["fk"].values()]: out["notes"].append("translate.rotates is true and the control %s is also listed in fk: it is written once, by the translate entry" % tr_["control"])  # V5
    for name, sc in m.get("scenarios", {}).items():
        if sc["joint"] not in S.idx: prob.append("scenario %s: joint %s not in joints" % (name, sc["joint"]))
    if prob: out["stopped"] = "names missing, nothing posed"; return out
    if not all(n in m.get("scenarios", {}) for n in ("reach", "crouch", "step")): auto_scenarios(R); out["notes"].append("the map has no scenarios table (or not reach / crouch / step): made from the skeleton in memory (V6)")  # V6 (item 9)
    if m.get("solver", {}).get("stiffness"): out["warnings"].append("solver.stiffness (per joint) is not used by the puppet preset (the staged solver multiplies the prior of whole groups): use solver.group_stiffness [g2 neck+clavicles, g3 spine, g4 hips, body position]")  # V6 (item 2)
    # ---- 2. the skeleton
    out["skeleton"] = dict(n_joints=S.N, dof=S.total_dof, height_m=R.height, scale=R.scale, K=R.K, forward=R.fwd.tolist(), lateral=R.lat.tolist(),
                           tips=[S.names[i] for i in range(S.N) if S.is_end[i]], hinges=[S.names[j] for j in S.dof_joints if S.is_hinge[j]])
    if not (1.0 <= R.height * 1.0 <= 2.6) and R.K == 1.0: out["notes"].append("character height %.2f m is outside 1.0 to 2.6 m and was not rescaled" % R.height)
    # side check: the joint ids ending in _L must be on the lateral (+) side if the map uses L/R names (informational)
    # ---- 3. rest: the puppet joints against the deform bones
    R.reset_pose("fk"); P, D = R.joint_world(); d = np.linalg.norm(P - S.P0, axis=1) * 1e3
    out["rest_vs_deform_mm"] = dict(max=float(d.max()), worst=S.names[int(d.argmax())])
    if d.max() > 0.5: prob.append("rest pose: puppet joint %s is %.2f mm from its deform bone (expected 0)" % (S.names[int(d.argmax())], d.max()))
    # ---- 4. each FK control alone: one joint turned 0.3 rad (ball: about the joint's own x, y and z; hinge: about its axis)
    rows = []
    for jn, e in m["fk"].items():
        j = S.idx[jn]
        if j not in S.dof_joints: continue
        worst = (0.0, None)
        axes = [S.hinge_axis_loc[j]] if S.is_hinge[j] else [np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, 1.0])]
        for ax in axes:
            rv = np.zeros((S.N, 3)); rv[j] = ax * 0.3
            rv = S.clamp(rv); pose = Pose(S, S.P0[0].copy(), rv)
            R.reset_pose("fk"); R.fit(pose, "fk"); dist, ang = R.shift(pose)
            if dist.max() * 1e3 > worst[0]: worst = (float(dist.max() * 1e3), S.names[int(dist.argmax())])
        row = dict(joint=jn, control=e["control"], gain=e.get("gain", 1.0), worst_mm=worst[0], worst_joint=worst[1])  # V5
        if worst[0] > 1.0:  # V5
            sh = shared_control(R, jn, e["control"]); row["control_also_turns"] = sh  # V5
            if sh: out["notes"].append("FK control %s for joint %s also turns %s (one control for several joints): the single-joint row cannot be met by this control (%.1f mm at %s); check it with a drag, not with this row" % (e["control"], jn, sh, worst[0], worst[1]))  # V5
            else: prob.append("FK control %s for joint %s: the deform joint %s ends %.1f mm from the puppet (wrong control, gain or axis)" % (e["control"], jn, worst[1], worst[0]))  # V5
        rows.append(row)  # V5
    out["fk_single_joint"] = rows
    # ---- 4b. (v3) hinge axes against the axis the rig's own control turns the joint about; fixed joints whose control does turn them
    # Each FK control is turned by 0.2 rad about each of its own free axes (rest pose, one control at a time) and the rotation of the
    # joint's deform bone is read. The measured rotation axis is compared with the axis the map gives the puppet. The angle is reported.
    hrows, frows = [], []
    for jn, e in m["fk"].items():
        j = S.idx[jn]
        if S.kind[j] not in ("hinge", "fixed"): continue
        c = e["control"]; per = []
        for a in range(3):
            if a not in rt.free_rot_axes(R, c): per.append(dict(control_axis="XYZ"[a], locked=True)); continue
            R.reset_pose("fk"); R.update(); _, D0 = R.joint_world()
            rt.set_rot(R, c, a, math.degrees(0.2)); R.update(); _, D1 = R.joint_world()
            ax, ang = rt.rot_axis_angle(D1[j] @ D0[j].T)
            per.append(dict(control_axis="XYZ"[a], joint_turn_deg=math.degrees(ang), world_axis=[round(float(v), 5) for v in ax]))
        R.reset_pose("fk")
        turns = [p for p in per if not p.get("locked")]
        best = max(turns, key=lambda p: p["joint_turn_deg"]) if turns else None
        if S.kind[j] == "fixed":
            worst = best["joint_turn_deg"] if best else 0.0
            frows.append(dict(joint=jn, control=c, turned_by_control_deg=worst, per_axis=per))
            if worst > 1.0: prob.append("joint %s is 'fixed' but its control %s turns it by %.1f deg for a 0.2 rad (%.1f deg) turn: make it a ball joint" % (jn, c, worst, math.degrees(0.2)))
            continue
        if best is None or best["joint_turn_deg"] < 1.0:
            hrows.append(dict(joint=jn, control=c, per_axis=per, note="the control does not turn this joint (shared or wrong control)")); out["notes"].append("hinge joint %s: its control %s does not turn it" % (jn, c)); continue
        mapax = S.Q[j] @ S.hinge_axis_loc[j]; mapax = mapax / np.linalg.norm(mapax)
        # the control axis the hinge belongs to is the one nearest to the map axis (a roll axis along the bone is never near a hinge axis)
        for p_ in turns: p_["angle_to_map_axis_deg"] = math.degrees(math.acos(min(1.0, abs(float(mapax @ np.array(p_["world_axis"]))))))
        best = min(turns, key=lambda p_: p_["angle_to_map_axis_deg"]); meas = np.array(best["world_axis"]); ang = best["angle_to_map_axis_deg"]
        sug = meas * (1.0 if float(mapax @ meas) >= 0 else -1.0)
        row = dict(joint=jn, control=c, control_axis=best["control_axis"], axis_angle_deg=ang, map_axis_world=[round(float(v), 5) for v in mapax], measured_axis_world=[round(float(v), 5) for v in meas],
                   suggested_axis=[round(float(v), 6) for v in sug], per_axis=per)
        hrows.append(row)
        if ang > AXIS_TOL_DEG: prob.append("hinge joint %s: the map axis is %.1f deg from the axis its control %s turns it about (tolerance %.1f); put \"axis\": %s in the map" % (jn, ang, c, AXIS_TOL_DEG, row["suggested_axis"]))
    out["hinge_axes"] = hrows; out["fixed_joints_with_control"] = frows
    # ---- 5. limb switches
    sw_rows = []
    for ln, lm in m["limbs"].items():
        if not lm.get("switch"): continue
        R.set_mode("fk"); a = R.limb_mode_found(ln); R.set_mode("ik"); b = R.limb_mode_found(ln) if (lm.get("ik") or {}).get("target") else "n/a"
        sw_rows.append(dict(limb=ln, fk_value_reads_as=a, ik_value_reads_as=b))
        if a != "fk" or b not in ("ik", "n/a"): prob.append("limb %s: switch values fk/ik do not read back as fk/ik (%s/%s)" % (ln, a, b))
    out["switches"] = sw_rows
    # ---- 6. poses: fit shift in FK and IK (as found and stretch off)
    def pose_rows(mode):
        res = []
        for name in ("reach", "crouch", "step"):
            R.reset_pose(mode); sc = R.scenario(name, 0.5); pose, pins, _, _ = pp.solve_drag(R, R.make_solver(), sc, mode=mode)
            R.reset_pose(mode); fit = R.fit(pose, mode); dist, ang = R.shift(pose); resid = R.control_residuals(); rr = R.limb_ratios()
            res.append(dict(pose=name, joint_max_mm=float(dist.max() * 1e3), worst=S.names[int(dist.argmax())], angle_max=float(max(ang[i] for i in range(S.N) if not S.is_end[i])), updates=fit["updates"], settled=fit["settled"],
                            ratio_min=float(min(rr.values())) if rr else 1.0, control_residual_max_mm=max([v[0] for v in resid.values()] or [0.0]), residual_worst=(max(resid.items(), key=lambda kv: kv[1][0])[0] if resid else None)))  # V6 (item 9): a map without limbs has no limb ratios
        return res
    out["fit_fk"] = pose_rows("fk")
    for r in out["fit_fk"]:
        if r["joint_max_mm"] > 1.0: prob.append("FK fit %s: %.1f mm at %s (expect < 1 mm)" % (r["pose"], r["joint_max_mm"], r["worst"]))
        if r["control_residual_max_mm"] > 0.5: prob.append("FK fit %s: control %s is %.1f mm from where it was written (a constraint overrides it)" % (r["pose"], r["residual_worst"], r["control_residual_max_mm"]))
    if any((lm.get("ik") or {}).get("target") for lm in m["limbs"].values()):
        out["fit_ik_found"] = pose_rows("ik")
        rep = R.ik_stretch_report(); out["ik_stretch"] = rep
        tok = R.stretch_off(); out["fit_ik_stretch_off"] = pose_rows("ik"); R.stretch_restore(tok)
        for a, b in zip(out["fit_ik_found"], out["fit_ik_stretch_off"]):
            if b["joint_max_mm"] > 5.0: prob.append("IK fit %s with stretch off: %.1f mm at %s (check the target joint, the pole and Local Location)" % (b["pose"], b["joint_max_mm"], b["worst"]))
            if a["joint_max_mm"] > b["joint_max_mm"] + 3.0 and rep["any_can_change_length"]: out["notes"].append("IK fit %s: %.1f mm as found, %.1f mm with stretch off: IK stretch changes the chain length" % (a["pose"], a["joint_max_mm"], b["joint_max_mm"]))
    # ---- 6b. (V5) every state of every switch the map names: which written controls are overridden there, and the FK / IK fit as found
    sweep = []; base_fit = max([r_["joint_max_mm"] for r_ in out.get("fit_fk", [])] or [0.0])      # a state is a new problem only when its fit is clearly worse than the FK fit already reported above  # V5
    for label, setting in switch_states(R):  # V5
        R.reset_pose("fk")  # V5
        if isinstance(setting, str): R.set_mode(setting)  # V5
        else:  # V5
            for b, pr, v in setting: R.setprop(b, pr, v)  # V5
        R.update(); ovs = override_scan(R); modes = R.resolve_modes("keep"); fits = []  # V5
        for name in ("reach", "crouch"):  # V5
            sc_ = R.scenario(name, 0.5); pose, _, _, _ = pp.solve_drag(R, R.make_solver(), sc_, mode="keep"); R.clear_base()  # V5
            R.reset_pose("fk")  # V5
            if isinstance(setting, str): R.set_mode(setting)  # V5
            else:  # V5
                for b, pr, v in setting: R.setprop(b, pr, v)  # V5
            R.update(); R.fit(pose, "keep"); dist, ang = R.shift(pose); fits.append(dict(pose=name, joint_max_mm=float(dist.max() * 1e3), worst=S.names[int(dist.argmax())]))  # V5
        sweep.append(dict(state=label, limb_modes=modes, overridden_controls=[o["control"] for o in ovs], fit=fits))  # V5
        if any(f_["joint_max_mm"] > 5.0 for f_ in fits) and "ik" in modes.values(): out["notes"].append("switch state %s: the fit is %.1f mm off with an IK limb as found (IK stretch can change the chain length; the stretch-off numbers are in fit_ik_stretch_off)" % (label, max(f_["joint_max_mm"] for f_ in fits)))  # V5
        elif any(f_["joint_max_mm"] > max(5.0, base_fit + 2.0) for f_ in fits): prob.append("switch state %s: the fit is %.1f mm off (%s) with the limbs as found there" % (label, max(f_["joint_max_mm"] for f_ in fits), max(fits, key=lambda f_: f_["joint_max_mm"])["worst"]))  # V5
        if ovs and label not in ("stored",): out["notes"].append("switch state %s: %d written control(s) overridden by a constraint: %s" % (label, len(ovs), [o["control"] for o in ovs][:6]))  # V5
    out["switch_states"] = sweep  # V5
    R.reset_pose("fk")  # V5
    # ---- 7. constrained controls and their parents
    cons = []
    plan_all = R.plan("fk") + R.plan("ik")
    for c in sorted(set(it[0] for it in plan_all)):
        pb = R.pb[c]; kinds = [k.type for k in pb.constraints if not k.mute]
        if kinds or R.bones[c].parent is None:
            cons.append(dict(control=c, parent=R.bones[c].parent.name if R.bones[c].parent else None, constraints=kinds, local_location=bool(R.bones[c].use_local_location),
                             parent_like=[t for t in kinds if t in pp.PARENT_LIKE]))
    out["written_controls_without_parent_or_with_constraints"] = cons
    for c in cons:
        other = [t for t in c["constraints"] if t not in pp.PARENT_LIKE and t != "IK"]
        if other: out["notes"].append("control %s has constraints of type %s that the writer does not model" % (c["control"], other))
    for ln, lm in m["limbs"].items():
        if not (lm.get("ik") or {}).get("pole", {}).get("enable"): out["notes"].append("limb %s: no pole enable property in the map (optional)" % ln)
    R.reset_pose("fk")
    sar = straight_at_rest(R); out["straight_at_rest"] = sar  # V6 (item 4)
    for r_ in sar:
        if r_["straight"]: out["warnings"].append("joint %s is straight at rest (%.1f deg bend between %s and %s): give it a small bend in the rig, the tool does not guess which way it folds" % (r_["joint"], r_["rest_bend_deg"], r_["limb_root"], r_["limb_end"]))  # V6 (item 4)
    try:
        R.reset_pose("fk"); R.update(); tc = twist_check(R); out["trunk_twist"] = tc  # V6 (item 9)
        for c in tc["fail"]: out["warnings"].append("trunk control %s: turned 20 deg about its own axis it adds more than %.0f mm to the read-back gap: the press will not read a twist made by hand with it correctly (read it from a bone that shows the twist, the CloudRig review)" % (c, tc["tol_mm"]))
        R.reset_pose("fk"); out["roundtrip"] = rtc = roundtrip_check(R)  # V6 (item 9)
        if rtc["verdict"] == "FAIL": out["warnings"].append("random pose read-back: joints %s are read more than 2 deg or 1 mm away from the rig (written pose vs press read)" % sorted(rtc["per_joint_bad"])[:8])
    except Exception as ex: out["notes"].append("V6 checks (trunk twist, round trip) failed to run: %r" % ex)
    try:  # V61 (item 7)
        R.reset_pose("fk"); out["limb_roll"] = lr = limb_roll_check(R)
        nt_ = sorted(set(r_["control"] for r_ in lr["rows"] if r_["rot_err_deg"] > lr["tol_deg"] and r_["rot_worst_in_trunk"] and r_["press_read_loss_mm"] <= lr["tol_mm"]))
        if nt_: out["notes"].append("trunk controls %s: the rig's joint rotation ends more than %.0f deg off the rotation written, but no joint moves (a half way spine twist, 0 mm press read loss): not a failure, the trunk twist check above is the one that counts" % (nt_[:6], lr["tol_deg"]))  # V61 (item 7)
        for r_ in lr["fail"]: prob.append("write/read-back of control %s (joint %s, axis %s): the rig's joint %s ends %.1f deg off the rotation written, the clamped press read %.1f mm off the rig: the joint is read from a bone that does not carry the whole rotation of its control (a limb roll, a half twist), read it from a bone that does (the ORG or rot bone)" % (r_["control"], r_["joint"], r_["axis"], r_["rot_worst"], r_["rot_err_deg"], r_["press_read_loss_mm"]))
    except Exception as ex: out["notes"].append("V61 limb roll read-back check failed to run: %r" % ex)
    R.reset_pose("fk")
    return out
