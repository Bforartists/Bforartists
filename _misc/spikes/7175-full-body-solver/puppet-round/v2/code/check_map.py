"""Map check by posing (run it before the test, see MAP_GUIDE.md). Generic: the rig map only. Returns a dict with a list of problems.
bforartists -b --factory-startup <rig>.blend --python run_headless.py -- check <map.json> <results dir> <tmp dir>
It does not change the file on disk. It poses the rig in memory (the pose channels are zeroed and the limb switches are set to FK/IK explicitly)."""
import math
import numpy as np
import bpy
import puppet as pp
from puppet import Pose, rot_angle_deg


def run(R):
    S = R.S; m = R.map; prob = []; out = dict(problems=prob, notes=[])
    # ---- 1. names exist
    for jn, e in m["joints"].items():
        if e["bone"] not in R.bones: prob.append("joint %s: bone %s not in the armature" % (jn, e["bone"]))
        elif not R.bones[e["bone"]].use_deform: prob.append("joint %s: bone %s is not a deform bone (allowed, but the mesh follows another bone)" % (jn, e["bone"]))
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
    for name, sc in m.get("scenarios", {}).items():
        if sc["joint"] not in S.idx: prob.append("scenario %s: joint %s not in joints" % (name, sc["joint"]))
    if prob: out["stopped"] = "names missing, nothing posed"; return out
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
        rows.append(dict(joint=jn, control=e["control"], gain=e.get("gain", 1.0), worst_mm=worst[0], worst_joint=worst[1]))
        if worst[0] > 1.0: prob.append("FK control %s for joint %s: the deform joint %s ends %.1f mm from the puppet (wrong control, gain or axis)" % (e["control"], jn, worst[1], worst[0]))
    out["fk_single_joint"] = rows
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
                            ratio_min=float(min(rr.values())), control_residual_max_mm=max(v[0] for v in resid.values()), residual_worst=max(resid.items(), key=lambda kv: kv[1][0])[0]))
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
    return out
