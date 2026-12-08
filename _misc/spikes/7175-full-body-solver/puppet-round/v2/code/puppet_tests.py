"""Rig tests of puppet mode v2 (headless). Generic: the rig map only. run(test, R, opt, save, with_stretch, map_path, tmpdir) is called by run_headless.py.
tests: fit | roundtrip | hold | heavy | writer | all"""
import os, sys, time, json, math
import numpy as np
import bpy
import puppet as pp
from puppet import stat, rot_angle_deg, DragSession, Pose, SkinProbe, twist_swing_deg, M4
from mathutils import Matrix
from solve_gen import Reference

POSES = ["reach", "crouch", "step", "twist", "knee"]
SIZES = [0.25, 0.5, 1.0]


def joint_summary(R, dist, ang):
    S = R.S; nz = [i for i in range(S.N) if not S.is_end[i]]; H = R.height; d = dist * 1e3
    return dict(dist_mm=dict(max=float(d.max()), median=float(np.median(d))), dist_pct_height=dict(max=float(d.max() / (H * 1e3) * 100)),
                angle_deg=dict(max=float(ang[nz].max()), median=float(np.median(ang[nz]))),
                worst_dist=[(S.names[i], round(float(d[i]), 2)) for i in np.argsort(-d)[:3]], worst_angle=[(S.names[i], round(float(ang[i]), 2)) for i in np.argsort(-ang)[:3]])


def angle_detail(R, pose):
    P, D = R.joint_world(); S = R.S; out = []
    for i in range(S.N):
        if S.is_end[i]: continue
        a = rot_angle_deg(D[i], pose.W[i])
        if a < 0.5: continue
        y0 = R.Rn @ R.R3[R.org[i]][:, 1]; tw, sw = twist_swing_deg(pose.W[i] @ D[i].T, D[i] @ y0)
        out.append(dict(joint=S.names[i], angle=round(a, 2), twist=round(tw, 2), swing=round(sw, 2)))
    return out


def ankle_dorsi(R, pose):
    S = R.S; out = {}
    for j, (A, lo, hi, act, info) in S.rules.items():
        comp = A @ (S.Q[j] @ pose.rv[j]); out[S.names[j]] = round(math.degrees(comp[0]) + info["rest_flex_deg"], 2)
    return out


def fixed_note(R):
    return dict(preset=pp.DEFAULT_PRESET)


# ------------------------------------------------------------------------------------------------ T1 / T2
def t_fit(R, solver, mode, probe, poses=POSES, sizes=SIZES):
    """per pose, size, mode: solve, fit cold, replay warm (one write and one update per move, with the per-move lag against the settled rig), shift, skinned mesh"""
    res = []; S = R.S
    for name in poses:
        for size in sizes:
            R.reset_pose(mode)
            sc = R.scenario(name, size)
            pose, pins, ms, plist = pp.solve_drag(R, solver, sc, collect=True, mode=mode)
            rep = pp.solver_report(R, pose, pins, sc)
            R.reset_pose(mode); fit_cold = R.fit(pose, mode)
            R.reset_pose(mode); items = R.plan(mode); controls = [it[0] for it in items]; corr = {}; step_ms = []; lag_mesh = []; lag_joint = []
            for k, p_ in enumerate(plist):
                w_, u_ = R.step(p_, items, corr); step_ms.append((w_ + u_) * 1e3)
                if k % 4 == 3 or k == len(plist) - 1:           # lag: the rig after one update per move against the same move fully settled
                    x1 = probe.coords(); P1, _ = R.joint_world()
                    snap = R.snapshot(controls); corr_s = {kk: (vv.copy() if hasattr(vv, "copy") else vv) for kk, vv in corr.items()}
                    R.fit(p_, mode, items=items, corr=dict(corr_s)); x2 = probe.coords(); P2, _ = R.joint_world()
                    lag_mesh.append(float(SkinProbe.displacement(x1, x2).max())); lag_joint.append(float(np.linalg.norm(P1 - P2, axis=1).max() * 1e3))
                    R.restore(snap)
            x_rel = probe.coords(); P_rel, _ = R.joint_world()
            fit = R.fit(pose, mode, items=items, corr=corr)
            x_end = probe.coords(); P_end, _ = R.joint_world()
            snap_mm = SkinProbe.displacement(x_rel, x_end); snap_j = np.linalg.norm(P_rel - P_end, axis=1) * 1e3
            dist, ang = R.shift(pose); ratios = R.limb_ratios()
            mm = probe.measure(pose, x_end)
            resid = R.control_residuals()
            row = dict(pose=name, size=size, mode=mode, solver=dict(median_ms=float(np.median(ms)), iters_median=float(np.median([p.iters for p in plist])), **rep),
                       fit_warm=dict(updates_run=fit["updates"], settled=fit["settled"], ms_per_update_median=float(np.median(fit["ms_update"]))),
                       fit_cold=dict(updates_run=fit_cold["updates"], settled=fit_cold["settled"], ms_per_update_mean=float(np.mean(fit_cold["ms_update"]))),
                       joints=joint_summary(R, dist, ang), angles=angle_detail(R, pose),
                       mesh_skinned_puppet_vs_rig=mm, snap_release_mesh_mm=dict(max=float(snap_mm.max()), median=float(np.median(snap_mm))), snap_release_joint_mm_max=float(snap_j.max()),
                       lag_during_drag=dict(mesh_mm_max=float(max(lag_mesh)), joint_mm_max=float(max(lag_joint)), mesh_mm_median=float(np.median(lag_mesh))),
                       limb_segment_ratio=dict(min=float(min(ratios.values())), max=float(max(ratios.values()))), ankle_dorsiflexion_deg=ankle_dorsi(R, pose),
                       drag_move_ms_median=float(np.median(step_ms)), control_residual_max=dict(mm=max(v[0] for v in resid.values()), deg=max(v[1] for v in resid.values())))
            res.append(row)
            print("FIT %-6s %.2f %s | upd %d | joint max %.2f mm ang %.1f | skinned mesh max %.1f p95 %.1f | snap %.1f lag mesh %.1f | ratio %.3f | ankle %s | ctrl resid %.2f mm" % (
                name, size, mode, fit["updates"], row["joints"]["dist_mm"]["max"], row["joints"]["angle_deg"]["max"], mm["max"], mm["p95"], snap_mm.max(), max(lag_mesh), row["limb_segment_ratio"]["min"],
                list(row["ankle_dorsiflexion_deg"].values())[:1], row["control_residual_max"]["mm"]), flush=True)
    return dict(height_m=R.height, rows=res)


# ------------------------------------------------------------------------------------------------ T3
def compare_states(R, P1, D1, P2, D2):
    S = R.S; d = np.linalg.norm(P1 - P2, axis=1) * 1e3; a = np.array([rot_angle_deg(D1[i], D2[i]) for i in range(S.N)]); nz = [i for i in range(S.N) if not S.is_end[i]]
    return dict(dist_mm=dict(max=float(d.max()), median=float(np.median(d))), angle_deg=dict(max=float(a[nz].max()), median=float(np.median(a[nz]))))


def compare_pose(R, pose, P, D):
    S = R.S; d = np.linalg.norm(P - pose.P, axis=1) * 1e3; nz = [i for i in range(S.N) if not S.is_end[i]]
    a = np.array([rot_angle_deg(D[i], pose.W[i]) for i in nz])
    return dict(dist_mm=dict(max=float(d.max()), median=float(np.median(d))), angle_deg=dict(max=float(a.max()), median=float(np.median(a))))


def touch_all(R, solver, start, mode, pins_pose=None):
    """zero-length drag on every non-tip joint from `start`; worst skeleton move (mm) and which grab"""
    S = R.S; worst = (0.0, None, None)
    for j in range(S.N):
        if S.is_end[j]: continue
        sess = DragSession(R, solver, mode).press(start.copy(), j); p = sess.move(start.P[j].copy())
        mv = np.linalg.norm(p.P - start.P, axis=1) * 1e3
        if mv.max() > worst[0]: worst = (float(mv.max()), S.names[j], S.names[int(mv.argmax())])
    return worst


def t_roundtrip(R, solver, solver_legacy, map_path, tmp_dir, mode, poses=POSES, size=0.5):
    res = []; save_path = os.path.join(tmp_dir, "roundtrip_tmp.blend")
    for name in poses:
        R.clear_animation(); R.reset_pose(mode)
        items = R.plan(mode); controls = [it[0] for it in items]
        bpy.context.scene.frame_set(1); R.update()
        R.key_controls(controls, 1, switch_props="all")
        sc = R.scenario(name, size)
        pose, pins, ms, _ = pp.solve_drag(R, solver, sc, mode=mode)
        R.fit(pose, mode); P_fit, D_fit = R.joint_world()
        R.key_controls(controls, 10, switch_props="all"); nkeys = R.count_keys()
        bpy.context.scene.frame_set(1); R.update(); P1, D1 = R.joint_world()
        rest_ok = compare_pose(R, R.rest_pose(), P1, D1)
        bpy.context.scene.frame_set(10); R.update(); P10, D10 = R.joint_world()
        pose_rb, _, _ = R.read_pose()
        row = dict(pose=name, mode=mode, keys=nkeys, frame1_vs_rest=rest_ok, frame10_rig_vs_fitted_rig=compare_states(R, P_fit, D_fit, P10, D10), readback_vs_solved=compare_pose(R, pose, P10, D10))
        dpos = np.linalg.norm(pose_rb.P - pose.P, axis=1) * 1e3
        row["readback_puppet_fk_vs_solved_mm"] = dict(max=float(dpos.max()), median=float(np.median(dpos)))
        bpy.ops.wm.save_as_mainfile(filepath=save_path, copy=True)
        solved = dict(P=pose.P.copy(), W=pose.W.copy()); fitrig = (P_fit.copy(), D_fit.copy())
        bpy.ops.wm.open_mainfile(filepath=save_path, load_ui=False, use_scripts=False)
        R2 = pp.Rig(map_path, tmp_dir); R2.rebind()
        bpy.context.scene.frame_set(10); R2.update(); P10b, D10b = R2.joint_world()
        class PP: pass
        ps = PP(); ps.P = solved["P"]; ps.W = solved["W"]
        row["after_reload"] = dict(rig_vs_fitted_rig=compare_states(R2, fitrig[0], fitrig[1], P10b, D10b), readback_vs_solved=compare_pose(R2, ps, P10b, D10b))
        rb2, _, _ = R2.read_pose()
        row["touch_all_joints_worst"] = {"default": touch_all(R2, R2.make_solver(), rb2, mode), "legacy": touch_all(R2, R2.make_solver("legacy"), rb2, mode)}
        print("ROUNDTRIP %-6s %s keys %d | f1 vs rest %.4f | f10 vs fitted %.4f | readback vs solved %.3f mm | reload %.4f | touch worst default %.2f mm (%s), legacy %.1f mm" % (
            name, mode, nkeys, rest_ok["dist_mm"]["max"], row["frame10_rig_vs_fitted_rig"]["dist_mm"]["max"], row["readback_vs_solved"]["dist_mm"]["max"], row["after_reload"]["rig_vs_fitted_rig"]["dist_mm"]["max"],
            row["touch_all_joints_worst"]["default"][0], row["touch_all_joints_worst"]["default"][1], row["touch_all_joints_worst"]["legacy"][0]), flush=True)
        res.append(row); R = R2; solver = R.make_solver(); R.clear_animation()
    try: os.remove(save_path)
    except Exception: pass
    return dict(rows=res), R


# ------------------------------------------------------------------------------------------------ T4
def foot_metrics(R, held, frames):
    S = R.S; scene = bpy.context.scene; out = []
    for f in frames:
        scene.frame_set(f); R.update(); P, D = R.joint_world(); e = {}
        for pid in R.map["pins"]["default"]:
            for jn in R.map["pins"]["parts"][pid]:
                j = S.idx[jn]; e[jn] = (float(np.linalg.norm(P[j] - held["P"][j]) * 1e3), rot_angle_deg(held["D"][j], D[j]))
        out.append(e)
    return out


def summarize_slip(frames, rows):
    names = list(rows[0].keys()); out = {}
    for n in names:
        pos = np.array([r[n][0] for r in rows]); rot = np.array([r[n][1] for r in rows])
        out[n] = dict(pos_mm_max=float(pos.max()), pos_mm_at_frame=int(frames[int(pos.argmax())]), rot_deg_max=float(rot.max()))
    return dict(parts=out, pos_mm_max=max(v["pos_mm_max"] for v in out.values()), rot_deg_max=max(v["rot_deg_max"] for v in out.values()), profile_pos_mm=[round(max(r[n][0] for n in names), 3) for r in rows])


def retime(R, old, new):
    for fc in R._fcurves():
        for kp in fc.keyframe_points:
            if abs(kp.co.x - old) < 1e-6:
                d = new - old; kp.co.x += d; kp.handle_left.x += d; kp.handle_right.x += d
        fc.update()


def t_hold(R, solver, mode, f0=1, f1=20, rounds=3):
    scene = bpy.context.scene; S = R.S; res = {}
    H = R.height; fwd, lat, up = R.fwd, R.lat, R.up; frames = list(range(f0, f1 + 1))
    def make_pose(hip_off):
        sc = dict(pinned=list(R.map["pins"]["default"]), drag_joint=0, targets=np.array([S.P0[0] + hip_off * k for k in np.linspace(0, 1, 40)]))
        pose, pins, ms, _ = pp.solve_drag(R, solver, sc, mode=mode); return pose, pins
    hipsA = lat * 0.07 * H - up * 0.05 * H + fwd * 0.03 * H; hipsB = -lat * 0.07 * H - up * 0.10 * H - fwd * 0.03 * H
    R.clear_animation(); R.reset_pose(mode); scene.frame_set(f0); R.update()
    held = dict(zip(("P", "D"), R.joint_world()))
    poseA, _ = make_pose(hipsA); R.reset_pose(mode); poseB, _ = make_pose(hipsB)
    items = R.plan(mode); controls = [it[0] for it in items]
    def setup():
        R.clear_animation(); R.reset_pose(mode); R.fit(poseA, mode); R.key_controls(controls, f0, switch_props="all")
        R.reset_pose(mode); R.fit(poseB, mode); R.key_controls(controls, f1, switch_props="all")
    setup(); nk = R.count_keys(); rows = foot_metrics(R, held, frames)
    row = dict(mode=mode, keys=nk, hips_move_mm=float(np.linalg.norm(poseA.P[0] - poseB.P[0]) * 1e3), slip=summarize_slip(frames, rows))
    setup(); retime(R, f1, 30); row["retime_B_to_30"] = summarize_slip(list(range(1, 31)), foot_metrics(R, held, range(1, 31)))
    setup()
    print("HOLD %s keys %d | hips move %.0f mm | slip max %.2f mm %.2f deg | after retiming key B to 30: %.2f mm" % (mode, nk, row["hips_move_mm"], row["slip"]["pos_mm_max"], row["slip"]["rot_deg_max"], row["retime_B_to_30"]["pos_mm_max"]), flush=True)
    if mode == "fk":
        leg_controls = set()
        for ln, lm in R.limbs.items():
            if ln.startswith("leg"):
                for jn in lm["joints"]: leg_controls.add(R.map["fk"][jn]["control"])
        leg_items = [it for it in items if it[0] in leg_controls]
        pins_h = []
        for pid in R.map["pins"]["default"]:
            for jn in R.map["pins"]["parts"][pid]: pins_h.append((S.idx[jn], held["P"][S.idx[jn]].copy()))
        held_j = [S.idx[R.map["pins"]["parts"][pid][0]] for pid in R.map["pins"]["default"]]
        nk0 = R.count_keys(); solve_ms = []; upd = []
        for f in frames[1:-1]:
            scene.frame_set(f); R.update(); pose_f, _, _ = R.read_pose()
            Wref = pose_f.W.copy()
            for j in S.dof_joints:
                if S.names[j] in R.map["pins"].get("orient", []): Wref[j] = held["D"][j] @ np.eye(3)       # the held orientation (the foot at frame 1)
            ref = Reference(pose_f.rv.copy(), Wref, pose_f.P.copy())
            pins_c = pins_h + [(0, pose_f.P[0].copy())]; t1 = time.perf_counter(); p = pose_f; tot = 0
            for rnd in range(rounds):
                for _ in range(2): p = solver.solve(p, pins_c, None, ref=ref)
                fr = R.fit(p, "fk", items=leg_items); tot += fr["updates"]
                Pm, _ = R.joint_world(); pins_c = [(j, tq + (held["P"][j] - Pm[j])) for (j, tq) in pins_c[:-1]] + [pins_c[-1]]
            solve_ms.append((time.perf_counter() - t1) * 1e3); upd.append(tot)
            R.key_controls(sorted(leg_controls), f, key_type='GENERATED', switch_props=False)
        rows2 = foot_metrics(R, held, frames)
        row["generated_keys"] = dict(keys_added=R.count_keys() - nk0, slip=summarize_slip(frames, rows2), solve_ms_per_frame_median=float(np.median(solve_ms)), updates_per_frame_mean=float(np.mean(upd)))
        retime(R, f1, 30); row["generated_keys"]["retime_B_to_30"] = summarize_slip(list(range(1, 31)), foot_metrics(R, held, range(1, 31)))
        print("HOLD fk + generated keys: +%d keys | slip %.2f mm | after retiming %.2f mm" % (row["generated_keys"]["keys_added"], row["generated_keys"]["slip"]["pos_mm_max"], row["generated_keys"]["retime_B_to_30"]["pos_mm_max"]), flush=True)
    R.clear_animation(); R.reset_pose(mode); scene.frame_set(1)
    return row


# ------------------------------------------------------------------------------------------------ R6 heavy meshes, headless update cost
def t_heavy(R, solver, mode="fk"):
    mesh = bpy.data.objects[R.map["meshes"][0]]; res = dict(existing_modifiers=[(m.name, m.type, m.show_viewport) for m in mesh.modifiers])
    sc = R.scenario("reach", 1.0); pose, pins, _, plist = pp.solve_drag(R, solver, sc, collect=True, mode=mode); items = R.plan(mode)
    def per_update(label):
        R.reset_pose(mode); corr = {}; t = []; w = []
        for p_ in plist:
            w_, u = R.step(p_, items, corr); t.append(u * 1e3); w.append(w_ * 1e3)
        dg = bpy.context.evaluated_depsgraph_get(); nv = len(mesh.evaluated_get(dg).data.vertices)
        r = dict(verts=nv, update_ms_median=float(np.median(t)), update_ms_p95=float(np.percentile(t, 95)), write_ms_median=float(np.median(w)),
                 modifiers=[(m.name, m.type) for m in mesh.modifiers])
        print("HEAVY %-12s verts %7d | one update per move: median %.1f ms p95 %.1f ms | modifiers %s" % (label, nv, r["update_ms_median"], r["update_ms_p95"], r["modifiers"]), flush=True); return r
    for m in mesh.modifiers:
        if m.type == 'SUBSURF': m.show_viewport = False
    res["light"] = per_update("light")
    for lv in (4, 5):
        new, old, removed, nv = pp.bake_dense_mesh(mesh, lv)
        res["dense_L%d" % lv] = per_update("dense L%d" % lv); res["dense_L%d" % lv]["removed_modifiers"] = removed
        mesh.data = old; bpy.data.meshes.remove(new)
        for name, typ in removed: pass
    return res


# ------------------------------------------------------------------------------------------------ R3 writer with constrained, parentless controls
def t_writer(R, solver, mode="ik"):
    """Synthetic check, in memory only. The IK target control of the first limb that has one is unparented and made to follow the translate
    control through (a) a Child Of constraint, (b) an Armature constraint. Pose, fit, compare with the same pose on the unchanged rig. Also the
    v1 behaviour (base frame from the rest matrix) for comparison. Needs the map to have a translate control and an IK limb."""
    tr = R.map.get("translate")
    if not tr: return dict(skipped="map has no translate control")
    ln = next(l for l, lm in R.limbs.items() if (lm.get("ik") or {}).get("target"))
    follower = R.limbs[ln]["ik"]["target"]["control"]; leader = tr["control"]
    out = dict(limb=ln, follower=follower, leader=leader, rows=[])
    R.reset_pose(mode)
    cases = []
    for name in ("reach", "crouch", "twist"):
        sc = R.scenario(name, 0.5); pose, _, _, _ = pp.solve_drag(R, solver, sc, mode=mode); cases.append((name, pose))
    def run_cases(tag, legacy=False):
        R.use_constraint_effect = not legacy
        for name, pose in cases:
            R.reset_pose(mode); fit = R.fit(pose, mode); dist, ang = R.shift(pose); resid = R.control_residuals()
            out["rows"].append(dict(variant=tag, pose=name, joint_max_mm=float(dist.max() * 1e3), angle_max_deg=float(max(ang[i] for i in range(R.S.N) if not R.S.is_end[i])), updates=fit["updates"], settled=fit["settled"], control_residual_mm=resid.get(follower, (None, None))[0]))
            print("WRITER %-26s %-6s joint max %.2f mm | updates %d settled %s | follower residual %.2f mm" % (tag, name, dist.max() * 1e3, fit["updates"], fit["settled"], resid.get(follower, (0, 0))[0]), flush=True)
        R.use_constraint_effect = True
    run_cases("as built (parented)")
    ob = R.ob; bpy.context.view_layer.objects.active = ob
    prev_mode = ob.mode
    bpy.ops.object.mode_set(mode='EDIT'); eb = ob.data.edit_bones[follower]; eb.parent = None; bpy.ops.object.mode_set(mode='POSE'); R.rebind()
    R.has_cons = {b.name: any(c.type != 'IK' for c in R.pb[b.name].constraints) for b in R.bones}; R.depth = R._dep_depth()
    R.reset_pose(mode); R.update()
    Mt = M4(R.pb[leader].matrix)
    for kind in ("CHILD_OF", "ARMATURE"):
        for c in list(R.pb[follower].constraints):
            if c.type in ("CHILD_OF", "ARMATURE"): R.pb[follower].constraints.remove(c)
        if kind == "CHILD_OF":
            c = R.pb[follower].constraints.new('CHILD_OF'); c.target = ob; c.subtarget = leader
            c.inverse_matrix = Matrix((R.Mw @ Mt).tolist()).inverted()
        else:
            c = R.pb[follower].constraints.new('ARMATURE'); t = c.targets.new(); t.target = ob; t.subtarget = leader; t.weight = 1.0
        R.has_cons = {b.name: any(cc.type != 'IK' for cc in R.pb[b.name].constraints) for b in R.bones}; R.depth = R._dep_depth(); R.update()
        run_cases("unparented + %s (v2 writer)" % kind)
        run_cases("unparented + %s (v1 writer)" % kind, legacy=True)
    return out


def run(test, R, opt, save, with_stretch, map_path, tmpdir):
    forms_default = pp.DEFAULT_PRESET
    solver = R.make_solver(opt.get("preset"))
    if test in ("fit", "all"):
        probe = SkinProbe(R); R.reset_pose("fk"); probe.set_rest()
        res = {"fk": t_fit(R, solver, "fk", probe)}
        rep = R.ik_stretch_report(); res["ik_stretch_report"] = rep
        res["ik"] = with_stretch("ik", lambda sm: t_fit(R, solver, "ik", probe))
        res["skin_unlisted_weight_share"] = [it["unlisted"] for it in probe.items]
        save("t1_t2_fit_shift_mesh.json", res)
    if test in ("hold", "all"):
        res = {}
        res["fk"] = t_hold(R, solver, "fk")
        res["ik"] = with_stretch("ik", lambda sm: t_hold(R, solver, "ik"))
        save("t4_foot_hold.json", res)
    if test in ("heavy", "all"):
        save("heavy_update_cost.json", t_heavy(R, solver))
    if test in ("writer", "all"):
        save("r3_writer.json", t_writer(R, solver))
    if test in ("roundtrip", "all"):
        res = {}
        r, R2 = t_roundtrip(R, solver, None, map_path, tmpdir, "fk"); res["fk"] = r
        R = R2
        for sm in (["found", "off"] if opt.get("stretch", "found") == "both" else [opt.get("stretch", "found")]):
            tok = R.stretch_off() if sm == "off" else None
            r, R = t_roundtrip(R, R.make_solver(opt.get("preset")), None, map_path, tmpdir, "ik"); res["ik_stretch_" + sm] = r
        save("t3_roundtrip.json", res)
