"""Headless tests of puppet mode (part 1). Generic: uses the rig map only. Each test returns a JSON-able dict.
Run through run_headless.py."""
import os, sys, time, json, math
import numpy as np
import bpy
import puppet as pp
from puppet import stat, rot_angle_deg

POSES = ["reach", "crouch", "step", "twist", "knee"]
SIZES = [0.25, 0.5, 1.0]

def joint_summary(R, dist, ang):
    S = R.S; nz = [i for i in range(S.N) if not S.is_end[i]]
    H = R.height
    d = dist * 1e3
    out = dict(
        dist_mm=dict(max=float(d.max()), median=float(np.median(d))),
        dist_pct_height=dict(max=float(d.max() / (H * 1e3) * 100), median=float(np.median(d) / (H * 1e3) * 100)),
        angle_deg=dict(max=float(ang[nz].max()), median=float(np.median(ang[nz]))),
        worst_dist=[(S.names[i], round(float(d[i]), 2)) for i in np.argsort(-d)[:3]],
        worst_angle=[(S.names[i], round(float(ang[i]), 2)) for i in np.argsort(-ang)[:3]])
    return out

# ------------------------------------------------------------------ T1 + T2: fit shift and mesh shift
def t_fit_shift(R, probe, solver, poses=POSES, sizes=SIZES):
    res = []
    for name in poses:
        for size in sizes:
            for mode in ("fk", "ik"):
                R.reset_pose(mode)
                sc = pp.scenario(R, name, size)
                pose, pins, ms, plist = pp.solve_drag(R, solver, sc, collect=True)
                rep = pp.solver_report(R, pose, pins, sc)
                R.reset_pose(mode); fit_cold = R.fit(pose, mode)       # cold: the rig is at rest and the whole pose is written at once
                # replay the drag the way the window does it: one write + one update per move, warm; then the state at release against the converged fit
                R.reset_pose(mode); items = R.plan(mode); corr = {}; step_ms = []
                for p_ in plist:
                    w_, u_ = R.step(p_, items, corr); step_ms.append((w_ + u_) * 1e3)
                x_release = probe.coords(); P_rel, D_rel = R.joint_world()
                fit = R.fit(pose, mode, items=items, corr=corr)
                x_end = probe.coords()
                snap_mm = np.concatenate([np.linalg.norm(a - b, axis=1) for a, b in zip(x_release, x_end)]) * 1e3
                P_end, D_end = R.joint_world(); snap_j = np.linalg.norm(P_rel - P_end, axis=1) * 1e3
                ratios = R.limb_ratios()
                dist, ang = R.shift(pose)
                mm = probe.measure(pose)
                row = dict(pose=name, size=size, mode=mode, solver=dict(median_ms=float(np.median(ms)), **rep),
                           fit_after_drag_replay=dict(updates_run=fit["updates"], settled=fit["settled"], updates_to_settle=(fit["updates"] - 1 if fit["settled"] else None), change_mm=fit["change_mm"],
                                    ms_per_update_mean=float(np.mean(fit["ms_update"])), ms_per_update_median=float(np.median(fit["ms_update"])), ms_write_mean=float(np.mean(fit["ms_write"]))),
                           fit_cold=dict(updates_run=fit_cold["updates"], settled=fit_cold["settled"], change_mm=fit_cold["change_mm"], ms_per_update_mean=float(np.mean(fit_cold["ms_update"]))),
                           joints=joint_summary(R, dist, ang),
                           mesh=dict(puppet_vs_rig=mm["puppet_vs_rig"], bone_rigid_vs_rig=mm["bone_rigid_vs_rig"], puppet_vs_bone_rigid=mm["puppet_vs_bone_rigid"],
                                     snap_release_to_converged_mesh_mm=dict(max=float(snap_mm.max()), p95=float(np.percentile(snap_mm, 95)), median=float(np.median(snap_mm))), snap_release_to_converged_joint_mm_max=float(snap_j.max()), drag_move_ms_median=float(np.median(step_ms))),
                           limb_segment_ratio=dict(min=float(min(ratios.values())), max=float(max(ratios.values()))))
                res.append(row)
                print("T1 %-6s %.2f %s | upd(warm) %d | joint max %.2f mm (%.3f%%) ang max %.1f | mesh puppet max %.1f p95 %.1f floor max %.1f | snap(release->converged) mesh max %.1f joint max %.2f" % (
                    name, size, mode, fit["updates"], row["joints"]["dist_mm"]["max"], row["joints"]["dist_pct_height"]["max"], row["joints"]["angle_deg"]["max"],
                    mm["puppet_vs_rig"]["max"], mm["puppet_vs_rig"]["p95"], mm["bone_rigid_vs_rig"]["max"], snap_mm.max(), snap_j.max()), flush=True)
    return dict(height_m=R.height, rows=res)

# ------------------------------------------------------------------ helpers for keyed tests
def pose_state(R):
    P, D = R.joint_world(); return P, D

def compare_states(R, P1, D1, P2, D2):
    S = R.S; d = np.linalg.norm(P1 - P2, axis=1) * 1e3
    a = np.array([rot_angle_deg(D1[i], D2[i]) for i in range(S.N)])
    nz = [i for i in range(S.N) if not S.is_end[i]]
    return dict(dist_mm=dict(max=float(d.max()), median=float(np.median(d))), angle_deg=dict(max=float(a[nz].max()), median=float(np.median(a[nz]))),
                worst=[(S.names[i], round(float(d[i]), 3)) for i in np.argsort(-d)[:2]])

def compare_pose(R, pose, P, D):
    S = R.S; d = np.linalg.norm(P - pose.P, axis=1) * 1e3
    nz = [i for i in range(S.N) if not S.is_end[i]]
    a = np.array([rot_angle_deg(D[i], pose.W[i]) for i in nz])
    return dict(dist_mm=dict(max=float(d.max()), median=float(np.median(d))), angle_deg=dict(max=float(a.max()), median=float(np.median(a))))

# ------------------------------------------------------------------ T3: round trip
def t_roundtrip(R, solver, map_path, tmp_dir, poses=POSES, size=0.5):
    res = []
    save_path = os.path.join(tmp_dir, "roundtrip_tmp.blend")
    for name in poses:
        for mode in ("fk", "ik"):
            R.clear_animation(); R.reset_pose(mode)
            items = R.plan(mode); controls = [it[0] for it in items]
            bpy.context.scene.frame_set(1); R.update()
            nk0 = R.key_controls(controls, 1)         # rest on frame 1
            sc = pp.scenario(R, name, size)
            pose, pins, ms, _ = pp.solve_drag(R, solver, sc)
            R.fit(pose, mode)
            P_fit, D_fit = R.joint_world()
            R.key_controls(controls, 10)
            nkeys = R.count_keys()
            bpy.context.scene.frame_set(1); R.update(); P1, D1 = R.joint_world()
            rest_ok = compare_pose(R, R.rest_pose(), P1, D1)
            bpy.context.scene.frame_set(10); R.update()
            P10, D10 = R.joint_world()
            pose_rb, Prb, Drb = R.read_pose()
            row = dict(pose=name, mode=mode, keys=nkeys, frame1_vs_rest=rest_ok,
                       frame10_rig_vs_fitted_rig=compare_states(R, P_fit, D_fit, P10, D10),
                       readback_vs_solved=compare_pose(R, pose, P10, D10),
                       readback_pose_vs_solved_pose_fk=None)
            # read-back puppet pose (rotations only, forward kinematics) vs solved puppet pose
            dpos = np.linalg.norm(pose_rb.P - pose.P, axis=1) * 1e3
            row["readback_puppet_fk_vs_solved"] = dict(dist_mm=dict(max=float(dpos.max()), median=float(np.median(dpos))),
                                                       angle_deg_max=float(max(rot_angle_deg(pose_rb.W[i], pose.W[i]) for i in range(R.S.N) if not R.S.is_end[i])))
            row.pop("readback_pose_vs_solved_pose_fk")
            # save, reload, compare again
            bpy.ops.wm.save_as_mainfile(filepath=save_path, copy=True)
            solved = dict(P=pose.P.copy(), W=pose.W.copy()); ppins = [(j, p.copy()) for j, p in pins]; fitrig = (P_fit.copy(), D_fit.copy())
            bpy.ops.wm.open_mainfile(filepath=save_path, load_ui=False, use_scripts=False)
            R2 = pp.Rig(map_path, tmp_dir)
            bpy.context.scene.frame_set(10); R2.update()
            P10b, D10b = R2.joint_world()
            class PP: pass
            ps = PP(); ps.P = solved["P"]; ps.W = solved["W"]
            row["after_reload"] = dict(rig_vs_fitted_rig=compare_states(R2, fitrig[0], fitrig[1], P10b, D10b), readback_vs_solved=compare_pose(R2, ps, P10b, D10b))
            # zero length drag from the read-back pose with the same pins: (a) on the joint that was dragged, (b) grabbing another joint (the hand, or the hips for the reach pose)
            solver2 = R2.make_solver()
            pose_rb2, _, _ = R2.read_pose()
            touch = {}
            solver_mu0 = R2.make_solver(mu=0.0)      # same solver with the posture prior (pull towards the rest pose) switched off
            for label, dj, slv in (("same_joint", sc["drag_joint"], solver2), ("other_joint", R2.S.idx["hips" if name == "reach" else "hand_R"], solver2), ("other_joint_no_posture_prior", R2.S.idx["hips" if name == "reach" else "hand_R"], solver_mu0)):
                pose_t = slv.solve(pose_rb2, ppins, (dj, pose_rb2.P[dj].copy()))
                move = np.linalg.norm(pose_t.P - P10b, axis=1) * 1e3; moveFK = np.linalg.norm(pose_t.P - pose_rb2.P, axis=1) * 1e3
                ang_move = max(rot_angle_deg(pose_rb2.W[i], pose_t.W[i]) for i in range(R2.S.N) if not R2.S.is_end[i])
                p3 = pose_t
                for _ in range(2): p3 = slv.solve(p3, ppins, (dj, p3.P[dj].copy()))
                move3 = np.linalg.norm(p3.P - P10b, axis=1) * 1e3
                R2.fit(pose_t, mode)
                P_after, D_after = R2.joint_world()
                touch[label] = dict(
                    solver_output_vs_measured_rig_mm=dict(max=float(move.max()), median=float(np.median(move)), worst=[(R2.S.names[i], round(float(move[i]), 3)) for i in np.argsort(-move)[:3]]),
                    solver_output_vs_readback_fk_mm_max=float(moveFK.max()), solver_angle_move_deg_max_vs_readback=float(ang_move),
                    after_three_solves_vs_rig_mm_max=float(move3.max()),
                    rig_after_write_vs_rig_before=compare_states(R2, P10b, D10b, P_after, D_after))
                # put the rig back for the next variant
                R2.reset_pose(mode)
                bpy.context.scene.frame_set(10); R2.update()
            row["touch_zero_drag"] = touch
            move = None
            print("T3 %-6s %s keys %d | f1 vs rest %.4f mm | f10 vs fitted rig %.4f mm | readback vs solved %.4f mm %.2f deg | reload %.4f / %.4f | touch same joint: solver moves %.4f mm (%.3f deg); other joint %.2f mm, without posture prior %.2f mm" % (
                name, mode, nkeys, rest_ok["dist_mm"]["max"], row["frame10_rig_vs_fitted_rig"]["dist_mm"]["max"], row["readback_vs_solved"]["dist_mm"]["max"], row["readback_vs_solved"]["angle_deg"]["max"],
                row["after_reload"]["rig_vs_fitted_rig"]["dist_mm"]["max"], row["after_reload"]["readback_vs_solved"]["dist_mm"]["max"], touch["same_joint"]["solver_output_vs_measured_rig_mm"]["max"], touch["same_joint"]["solver_angle_move_deg_max_vs_readback"], touch["other_joint"]["solver_output_vs_measured_rig_mm"]["max"], touch["other_joint_no_posture_prior"]["solver_output_vs_measured_rig_mm"]["max"]), flush=True)
            res.append(row)
            R = R2; solver = R.make_solver()
            R.clear_animation()
    return dict(rows=res, rig=R)

# ------------------------------------------------------------------ T4: foot hold over time
def foot_metrics(R, held, frames):
    """sample frames: slip of the pinned foot parts (position mm, rotation deg) against the held world place"""
    S = R.S; scene = bpy.context.scene; out = []
    for f in frames:
        scene.frame_set(f); R.update(); P, D = R.joint_world()
        e = {}
        for pid in R.map["pins"]["default"]:
            for jn in R.map["pins"]["parts"][pid]:
                j = S.idx[jn]; e[jn] = (float(np.linalg.norm(P[j] - held["P"][j]) * 1e3), rot_angle_deg(held["D"][j], D[j]))
        out.append(e)
    return out

def summarize_slip(frames, rows):
    names = list(rows[0].keys()); out = {}
    for n in names:
        pos = np.array([r[n][0] for r in rows]); rot = np.array([r[n][1] for r in rows])
        out[n] = dict(pos_mm_max=float(pos.max()), pos_mm_at_frame=int(frames[int(pos.argmax())]), rot_deg_max=float(rot.max()), rot_deg_at_frame=int(frames[int(rot.argmax())]))
    allpos = max(v["pos_mm_max"] for v in out.values()); allrot = max(v["rot_deg_max"] for v in out.values())
    return dict(parts=out, pos_mm_max=allpos, rot_deg_max=allrot, profile_pos_mm=[round(max(r[n][0] for n in names), 3) for r in rows])

def t_foot_hold(R, solver, f0=1, f1=20, rounds=3):
    scene = bpy.context.scene; S = R.S; res = {}
    from drags_gen import character_frame
    fwd, lat, up = character_frame(S); H = R.height
    held = None
    frames = list(range(f0, f1 + 1))
    def make_pose(hip_off):
        tg = S.P0[0] + hip_off
        sc = dict(pinned=list(R.map["pins"]["default"]), drag_joint=0, targets=np.array([S.P0[0] + hip_off * k for k in np.linspace(0, 1, 40)]), name="hold", size=1.0)
        pose, pins, ms, _ = pp.solve_drag(R, solver, sc)
        return pose, pins
    hipsA = lat * 0.07 * H - up * 0.05 * H + fwd * 0.03 * H
    hipsB = -lat * 0.07 * H - up * 0.10 * H - fwd * 0.03 * H
    for mode in ("fk", "ik"):
        R.clear_animation(); R.reset_pose(mode); scene.frame_set(f0); R.update()
        held = dict(zip(("P", "D"), R.joint_world()))
        poseA, pinsA = make_pose(hipsA); R.reset_pose(mode); poseB, pinsB = make_pose(hipsB)
        items = R.plan(mode); controls = [it[0] for it in items]
        R.reset_pose(mode); fA = R.fit(poseA, mode); R.key_controls(controls, f0)
        R.reset_pose(mode); fB = R.fit(poseB, mode); R.key_controls(controls, f1)
        nk = R.count_keys()
        # keyed poses: where are the pinned parts at the two keys
        rows = foot_metrics(R, held, frames)
        row = dict(mode=mode, keys=nk, hips_move_mm=float(np.linalg.norm(poseA.P[0] - poseB.P[0]) * 1e3), at_keys_pos_mm=[max(v[0] for v in rows[0].values()), max(v[0] for v in rows[-1].values())],
                   slip=summarize_slip(frames, rows))
        print("T4 %s keys %d | hips move %.0f mm | foot slip between keys max %.2f mm, %.2f deg | at keys %.3f/%.3f mm" % (mode, nk, row["hips_move_mm"], row["slip"]["pos_mm_max"], row["slip"]["rot_deg_max"], *row["at_keys_pos_mm"]), flush=True)
        if mode == "fk":
            # the proposed fix: for every in-between frame solve the legs to the held feet, write the leg controls, key them as GENERATED
            leg_controls = set()
            for ln, lm in R.map["limbs"].items():
                if ln.startswith("leg"):
                    for jn in lm["joints"]:
                        leg_controls.add(R.map["fk"][jn]["control"])
            leg_items = [it for it in items if it[0] in leg_controls]
            pins_h = []
            for pid in R.map["pins"]["default"]:
                for jn in R.map["pins"]["parts"][pid]: pins_h.append((S.idx[jn], held["P"][S.idx[jn]].copy()))
            # the held foot orientation: the solver's orientation pin keeps the world rotation delta identity (the held foot is at rest orientation)
            nk_before = R.count_keys(); t0 = time.perf_counter(); solve_ms = []; upd = []; per_frame_rounds = []
            for f in frames[1:-1]:
                scene.frame_set(f); R.update()
                pose_f, _, _ = R.read_pose()
                pins_f = pins_h + [(0, pose_f.P[0].copy())]
                t1 = time.perf_counter(); p = pose_f; tot_upd = 0; pins_c = list(pins_f); rnd_err = []
                for rnd in range(rounds):
                    for _ in range(2): p = solver.solve(p, pins_c, None)
                    fr = R.fit(p, "fk", items=leg_items); tot_upd += fr["updates"]
                    # the rig's thigh joints sit a few mm away from where the puppet's hip frame puts them: shift the pin targets by the error the rig shows and solve again
                    Pm, _ = R.joint_world()
                    rnd_err.append(float(max(np.linalg.norm(Pm[j] - held["P"][j]) for j, _t in pins_h) * 1e3))
                    pins_c = [(j, tq + (held["P"][j] - Pm[j])) for (j, tq) in pins_c[:-1]] + [pins_c[-1]]
                solve_ms.append((time.perf_counter() - t1) * 1e3)
                upd.append(tot_upd); per_frame_rounds.append(rnd_err)
                R.key_controls(sorted(leg_controls), f, key_type='GENERATED', switch_props=False)
            nk_after = R.count_keys()
            rows2 = foot_metrics(R, held, frames)
            # which keys were added
            row["fix"] = dict(per_frame_foot_err_mm_after_each_round=per_frame_rounds, correction_rounds=rounds, keys_added=nk_after - nk_before, frames_fixed=len(frames) - 2, controls_keyed_per_frame=len(leg_controls), solve_ms_per_frame_median=float(np.median(solve_ms)), updates_per_frame_mean=float(np.mean(upd)),
                              slip=summarize_slip(frames, rows2), at_keys_pos_mm=[max(v[0] for v in rows2[0].values()), max(v[0] for v in rows2[-1].values())])
            print("T4 fk fix: keys added %d | slip after %.2f mm %.2f deg" % (row["fix"]["keys_added"], row["fix"]["slip"]["pos_mm_max"], row["fix"]["slip"]["rot_deg_max"]), flush=True)
        res[mode] = row
    R.clear_animation(); R.reset_pose("ik"); scene.frame_set(1)
    return res

# ------------------------------------------------------------------ T5: repeat drag stability
def t_repeat(R, solver, cycles=50):
    S = R.S; out = {}
    for mode in ("fk", "ik"):
        for variant in ("memory", "reread"):
            for what in ("hand", "hips"):
                R.clear_animation(); R.reset_pose(mode)
                P_init, D_init = R.joint_world()
                rest = R.rest_pose(); pins = R.pins_at(rest)
                H = R.height
                from drags_gen import character_frame
                fwd, lat, up = character_frame(S)
                if what == "hand":
                    dj = S.idx["hand_R"]; disp = fwd * 0.06 * H
                else:
                    dj = 0; disp = -up * 0.04 * H
                base_t = S.P0[dj].copy()
                pose = rest; drift = []; step_ms = []
                for c in range(cycles):
                    for leg in ("out", "back"):
                        tg0 = pose.P[dj].copy(); tg1 = (base_t + disp) if leg == "out" else base_t
                        if variant == "reread": pose, _, _ = R.read_pose()
                        for k in np.linspace(0, 1, 6)[1:]:
                            t0 = time.perf_counter(); pose = solver.solve(pose, pins, (dj, tg0 + (tg1 - tg0) * k)); step_ms.append((time.perf_counter() - t0) * 1e3)
                        R.fit(pose, mode)
                    if (c + 1) % 10 == 0 or c == 0:
                        P, D = R.joint_world()
                        cs = compare_states(R, P_init, D_init, P, D)
                        drift.append(dict(cycle=c + 1, rig_dist_mm_max=cs["dist_mm"]["max"], rig_angle_deg_max=cs["angle_deg"]["max"], puppet_dist_mm_max=float(np.linalg.norm(pose.P - S.P0, axis=1).max() * 1e3)))
                key = "%s_%s_%s" % (mode, variant, what)
                out[key] = dict(drift=drift, final=drift[-1])
                print("T5 %-22s after %d cycles: rig drift %.3f mm %.3f deg (puppet %.3f mm)" % (key, cycles, drift[-1]["rig_dist_mm_max"], drift[-1]["rig_angle_deg_max"], drift[-1]["puppet_dist_mm_max"]), flush=True)
    R.reset_pose("ik")
    return out
