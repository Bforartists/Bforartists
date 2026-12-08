"""Solver formulation study (v2). Generic: uses the rig map only. Tests (each returns a JSON-able dict):
  touch   : zero-length drag on every joint after a pose (pose read back from the rig, or the solver's own pose)
  drift   : N cycles of drag out and back, each leg its own drag (press, reference = pose at press)
  quality : normal drags: pins held, target reached, how natural the free joints stay, iterations and time
Formulations are the presets of solve_gen.PRESETS (plus overrides).
"""
import sys, os, time, math
import numpy as np
import puppet as pp
from puppet import DragSession, Pose, rot_angle_deg, stat
from skel_gen import log_b, exp_b

FORMS = ["legacy", "press", "press_a", "press_b", "press_c", "press_bc", "press_abc", "press_d", "press_e", "press_de"]
TRIED = ["press_es", "press_o", "press_eh", "press_er"]
POSES = ["reach", "crouch", "step", "twist", "knee"]


def free_joints(R, drag_joint, pins):
    """dof joints that no task constrains: not an ancestor-or-self of the dragged joint or of a pinned joint"""
    S = R.S; task = set([drag_joint] + [int(i) for i in np.where(S.anc[drag_joint])[0]])
    for j, _ in pins:
        task.add(j); task |= set(int(i) for i in np.where(S.anc[j])[0])
    return [j for j in S.dof_joints if j not in task]


def local_change_deg(S, a, b, joints):
    """rotation change in the joints' own frames (deg) between two poses: angle of L_a^T L_b"""
    return np.array([rot_angle_deg(a.L[j], b.L[j]) for j in joints]) if joints else np.zeros(0)


def naturalness(R, ref_pose, pose, drag_joint, pins):
    """how natural the unconstrained joints stay. N_free = local rotation change (deg) of the joints no task constrains (mean, max);
    pelvis tilt = world rotation change of the root joint; spine unevenness = largest deviation of a share-group joint's change from the group mean"""
    S = R.S; F = free_joints(R, drag_joint, pins)
    ch = local_change_deg(S, ref_pose, pose, F)
    out = dict(n_free_joints=len(F), n_free_mean_deg=float(ch.mean()) if len(ch) else 0.0, n_free_max_deg=float(ch.max()) if len(ch) else 0.0,
               root_tilt_deg=rot_angle_deg(ref_pose.W[0], pose.W[0]))
    sv = R.map.get("solver", {}).get("share_groups", [])
    un = 0.0
    for g in sv:
        js = [S.idx[n] for n in g]
        ang = np.array([rot_angle_deg(ref_pose.L[j], pose.L[j]) for j in js]); un = max(un, float(np.abs(ang - ang.mean()).max()))
    out["share_group_uneven_deg"] = un
    return out


def solver_for(R, name, **kw):
    """preset name, optionally 'preset:key=value,key=value' (numbers and true/false) to override a setting, e.g. press_d:dir_w=0.05;ori_w=0.1"""
    over = {}
    if ":" in name:
        name, rest = name.split(":", 1)
        for kv in rest.split(";"):
            k, v = kv.split("=")
            over[k] = (v == "true") if v in ("true", "false") else float(v)
    over.update(kw)
    return R.make_solver(name, **over)


# ---------------------------------------------------------------------------------------------------- touch
def poses_for_touch(R, mode="fk", size=0.5, use_rig=True, probe_solver=None):
    """five posed starts. use_rig: solve, write to the rig, fit, read back (the window path); else the solver's own pose"""
    out = []; slv = probe_solver or R.make_solver("press")
    for name in POSES:
        R.reset_pose(mode)
        sc = R.scenario(name, size)
        pose, pins, ms, _ = pp.solve_drag(R, slv, sc, mode=mode)
        if use_rig:
            R.reset_pose(mode); R.fit(pose, mode); rb, _, _ = R.read_pose(); P_rig, _ = R.joint_world()
            out.append((name, rb, P_rig))
        else: out.append((name, pose, pose.P.copy()))
    return out


def touch_study(R, forms=FORMS, mode="fk", sizes=(0.5,), use_rig=True, extra_forms=()):
    S = R.S; res = []
    grabs = [j for j in range(S.N) if not S.is_end[j]]
    for size in sizes:
        starts = poses_for_touch(R, mode, size, use_rig)
        for name, start, _ in starts:
            row = dict(pose=name, size=size, mode=mode, use_rig=use_rig, forms={})
            for f in list(forms) + list(extra_forms):
                slv = solver_for(R, f)
                per = []
                for j in grabs:
                    sess = DragSession(R, slv, mode).press(start.copy(), j)
                    t0 = time.perf_counter(); p = sess.move(start.P[j].copy()); dt = (time.perf_counter() - t0) * 1e3
                    mv = np.linalg.norm(p.P - start.P, axis=1) * 1e3
                    ang = max(rot_angle_deg(start.W[i], p.W[i]) for i in range(S.N) if not S.is_end[i])
                    per.append((S.names[j], float(mv.max()), S.names[int(mv.argmax())], float(ang), p.iters, dt))
                per.sort(key=lambda x: -x[1])
                row["forms"][f] = dict(worst_grab=per[0][0], worst_move_mm=per[0][1], worst_moved_joint=per[0][2], worst_angle_deg=max(x[3] for x in per),
                                       median_move_mm=float(np.median([x[1] for x in per])), iters_median=float(np.median([x[4] for x in per])), iters_max=int(max(x[4] for x in per)),
                                       ms_median=float(np.median([x[5] for x in per])), n_grabs=len(per))
            res.append(row)
            print("TOUCH %-6s %.2f %s rig=%s | " % (name, size, mode, use_rig) + " | ".join("%s %.2f mm (%s) it %.0f" % (f, v["worst_move_mm"], v["worst_grab"], v["iters_median"]) for f, v in row["forms"].items()), flush=True)
    return res


# ---------------------------------------------------------------------------------------------------- drift
def drift_job(R, role, scale=1.0):
    """(dragged joint, pinned parts, displacement (3,)) for a drift role; displacements are in character units"""
    S = R.S; H = R.height; fwd, up = R.fwd, R.up
    j = R.role(role)
    if role == "hand": return j, list(R.map["pins"]["default"]), fwd * 0.06 * H * scale
    if role == "hips": return j, list(R.map["pins"]["default"]), -up * 0.04 * H * scale
    if role == "chest": return j, list(R.map["pins"]["default"]), (fwd * 0.05 - up * 0.02) * H * scale
    if role == "foot":
        part = R.part_of(S.names[j]); return j, [p for p in R.map["pins"]["default"] if p != part], (fwd * 0.06 + up * 0.02) * H * scale
    raise ValueError(role)


def state_dev(S, start, pose):
    """deviation of a pose from the start pose: max joint distance (mm), worst joint, max world rotation (deg), root tilt (deg), max local rotation change (deg)"""
    d = np.linalg.norm(pose.P - start.P, axis=1) * 1e3
    a = max(rot_angle_deg(start.W[i], pose.W[i]) for i in range(S.N) if not S.is_end[i])
    loc = max(rot_angle_deg(start.L[j], pose.L[j]) for j in S.dof_joints)
    return float(d.max()), S.names[int(d.argmax())], float(a), rot_angle_deg(start.W[0], pose.W[0]), float(loc)


def start_pose_for(R, start, mode="fk"):
    """'rest' or 'scenario:size[+scenario:size]' (e.g. crouch:0.5+reach:0.5): a posed start made with the press solver, one drag after the other"""
    pose = R.rest_pose()
    if start == "rest": return pose
    slv = R.make_solver("press")
    for part in start.split("+"):
        name, size = part.split(":"); sc = R.scenario(name, float(size), start=pose)
        pose, _, _, _ = pp.solve_drag(R, slv, sc, pose0=pose, mode=mode)
    return pose


def drift_study(R, forms, roles=("hand", "hips", "foot", "chest"), cycles=200, steps=6, report_at=(1, 10, 50, 100, 200), scale=1.0, loop="puppet", mode="fk", start="rest", memory=False, magnet=False):
    """loop 'puppet': the solver only, the pose passes from drag to drag. loop 'rig': every press the pose comes from the rig (re-read) or from the
    remembered pose when memory=True and the rig state is unchanged; every release fits the controls."""
    S = R.S; out = {}
    for f in forms:
        for role in roles:
            slv = solver_for(R, f)
            dj, pinned, disp = drift_job(R, role, scale)
            if loop == "rig": R.clear_animation(); R.reset_pose(mode)
            start_p = start_pose_for(R, start, mode)
            if loop == "rig": R.fit(start_p, mode); P_init, D_init = R.joint_world(); start_p, _, _ = R.read_pose()
            drift_job_start = start_p
            pose = start_p.copy(); base_t = start_p.P[dj].copy(); rows = []; mem = None; reread = 0; t_s = []; its = []
            home = pp.HomeMemory(R) if magnet else None
            for c in range(cycles):
                for leg in ("out", "back"):
                    if loop == "rig":
                        ctrls = [it[0] for it in R.plan(mode)]
                        key = R.state_key(ctrls)
                        if memory and mem is not None and mem[1].shape == key.shape and np.abs(mem[1] - key).max() < 1e-9: pose = mem[0].copy()
                        else: pose, _, _ = R.read_pose(); reread += 1
                    key_now = R.state_key(ctrls) if loop == "rig" else None
                    sess = DragSession(R, slv, mode, pinned=pinned, memory=home).press(pose, dj, key=key_now)
                    tg0 = pose.P[dj].copy(); tg1 = (base_t + disp) if leg == "out" else base_t
                    for k in np.linspace(0, 1, steps + 1)[1:]:
                        t0 = time.perf_counter(); sess.move(tg0 + (tg1 - tg0) * k); t_s.append((time.perf_counter() - t0) * 1e3); its.append(sess.pose.iters)
                    pose = sess.pose
                    if loop == "rig":
                        sess.release(); mem = (pose.copy(), R.state_key(ctrls))

                    elif home is not None: home.commit(dj, sess)
                if (c + 1) in report_at:
                    if loop == "rig":
                        P, D = R.joint_world(); dd = np.linalg.norm(P - P_init, axis=1) * 1e3
                        mx, wj = float(dd.max()), S.names[int(dd.argmax())]
                        ang = max(rot_angle_deg(D_init[i], D[i]) for i in range(S.N) if not S.is_end[i]); tilt = rot_angle_deg(D_init[0], D[0])
                    else: mx, wj, ang, tilt, loc = state_dev(S, start_p, pose)
                    if loop == "rig": loc = state_dev(S, start_p, pose)[4]
                    rows.append(dict(cycle=c + 1, mm=mx, worst=wj, deg=ang, root_tilt_deg=tilt, max_local_deg=loc, target_miss_mm=float(np.linalg.norm(pose.P[dj] - base_t) * 1e3)))
            key = "%s|%s" % (f, role)
            out[key] = dict(form=f, role=role, loop=loop, start=start, magnet=magnet, rows=rows, solve_ms_median=float(np.median(t_s)), iters_median=float(np.median(its)), iters_max=int(max(its)), rereads=reread)
            print("DRIFT %-9s %-5s %s%s " % (f, role, loop, "+mem" if memory else "") + " ".join("c%d:%.1fmm/%.1fdeg/loc%.1f/tilt%.1f" % (r["cycle"], r["mm"], r["deg"], r["max_local_deg"], r["root_tilt_deg"]) for r in rows) + " | %.1f ms, %.1f it" % (out[key]["solve_ms_median"], out[key]["iters_median"]), flush=True)
    return out


# ---------------------------------------------------------------------------------------------------- quality
def quality_study(R, forms=FORMS, sizes=(0.5, 1.0), mode="fk"):
    """normal drags. (1) the five scenarios from the rest pose; (2) from a posed start: reach 1.0 held, then crouch / knee / twist at 0.5"""
    S = R.S; rows = []
    for f in forms:
        slv = solver_for(R, f)
        for name in POSES:
            for size in sizes:
                sc = R.scenario(name, size)
                sess = DragSession(R, slv, mode, pinned=sc["pinned"]).press(R.rest_pose(), sc["drag_joint"])
                ms = []; its = []
                for tg in sc["targets"]:
                    t0 = time.perf_counter(); sess.move(tg); ms.append((time.perf_counter() - t0) * 1e3); its.append(sess.pose.iters)
                pose = sess.pose
                rep = pp.solver_report(R, pose, sess.pins, sc, ref=sess.ref)
                nat = naturalness(R, sess.pose0, pose, sc["drag_joint"], sess.pins)
                # back along the same drag
                for tg in sc["targets"][::-1]: sess.move(tg)
                ret = float(np.linalg.norm(sess.pose.P - sess.pose0.P, axis=1).max() * 1e3)
                rows.append(dict(form=f, start="rest", pose=name, size=size, **rep, **nat, out_and_back_mm=ret, ms_median=float(np.median(ms)), ms_p95=float(np.percentile(ms, 95)), iters_median=float(np.median(its)), iters_max=int(max(its))))
        # posed start
        slv_ = slv
        reach_sc = R.scenario("reach", 1.0); first, _, _, _ = pp.solve_drag(R, solver_for(R, "press"), reach_sc, mode=mode)
        for second in ("crouch", "knee", "twist"):
            sc2 = R.scenario(second, 0.5, start=first)
            sess = DragSession(R, slv_, mode, pinned=sc2["pinned"]).press(first.copy(), sc2["drag_joint"])
            ms = []; its = []
            for tg in sc2["targets"]:
                t0 = time.perf_counter(); sess.move(tg); ms.append((time.perf_counter() - t0) * 1e3); its.append(sess.pose.iters)
            pose = sess.pose
            rep = pp.solver_report(R, pose, sess.pins, sc2, ref=sess.ref); nat = naturalness(R, sess.pose0, pose, sc2["drag_joint"], sess.pins)
            hand = R.role("hand"); arm_local = lambda p: p.W[0].T @ (p.P[hand] - p.P[0])
            arm_change = float(np.linalg.norm(arm_local(pose) - arm_local(first)) * 1e3)
            for tg in sc2["targets"][::-1]: sess.move(tg)
            ret = float(np.linalg.norm(sess.pose.P - first.P, axis=1).max() * 1e3)
            rows.append(dict(form=f, start="reach1.0", pose=second, size=0.5, **rep, **nat, out_and_back_mm=ret, earlier_arm_change_mm=arm_change, ms_median=float(np.median(ms)), ms_p95=float(np.percentile(ms, 95)), iters_median=float(np.median(its)), iters_max=int(max(its))))
        sel = [r for r in rows if r["form"] == f]
        print("QUALITY %-9s miss max %.2f mm | pins max %.4f mm, orient %.3f deg | N_free mean %.2f max %.2f deg | tilt max %.2f | uneven max %.2f | out&back max %.2f mm | %.1f ms, it %.1f" % (
            f, max(r["drag_miss_mm"] for r in sel), max(r["pin_err_mm_max"] for r in sel), max(r["pinned_orient_change_deg_max"] for r in sel), np.mean([r["n_free_mean_deg"] for r in sel]),
            max(r["n_free_max_deg"] for r in sel), max(r["root_tilt_deg"] for r in sel), max(r["share_group_uneven_deg"] for r in sel), max(r["out_and_back_mm"] for r in sel),
            np.median([r["ms_median"] for r in sel]), np.median([r["iters_median"] for r in sel])), flush=True)
    return rows


# ---------------------------------------------------------------------------------------------------- tour
def tour_study(R, forms, roles=("hand", "hips", "foot", "chest"), ndrags=200, start="rest", magnet=False, spread=0.05, seed=1, steps=6):
    """a tour: every second drag goes to a random place within `spread` x height of the base place, the others come back to the base place.
    Reported: the deviation from the start pose after each return to base (puppet only)."""
    S = R.S; out = {}
    for f in forms:
        for role in roles:
            slv = solver_for(R, f); dj, pinned, _ = drift_job(R, role)
            rng = np.random.RandomState(seed); start_p = start_pose_for(R, start); pose = start_p.copy(); base = start_p.P[dj].copy()
            home = pp.HomeMemory(R) if magnet else None; rows = []; nret = 0
            for i in range(ndrags):
                back = (i % 2 == 1)
                if back: tgt = base
                else:
                    v = rng.randn(3); v = v / np.linalg.norm(v) * spread * R.height * rng.uniform(0.3, 1.0); tgt = base + v
                sess = DragSession(R, slv, "fk", pinned=pinned, memory=home).press(pose, dj)
                tg0 = pose.P[dj].copy()
                for k in np.linspace(0, 1, steps + 1)[1:]: sess.move(tg0 + (tgt - tg0) * k)
                pose = sess.pose
                if home is not None: home.commit(dj, sess)
                if back:
                    nret += 1
                    if nret in (1, 10, 50, 100):
                        mx, wj, ang, tilt, loc = state_dev(S, start_p, pose)
                        rows.append(dict(returns=nret, mm=mx, worst=wj, deg=ang, root_tilt_deg=tilt, max_local_deg=loc, target_miss_mm=float(np.linalg.norm(pose.P[dj] - base) * 1e3)))
            key = "%s|%s" % (f, role); out[key] = dict(form=f, role=role, magnet=magnet, start=start, rows=rows)
            print("TOUR %-10s %-5s magnet=%s " % (f, role, magnet) + " ".join("r%d:%.1fmm/loc%.1f" % (r["returns"], r["mm"], r["max_local_deg"]) for r in rows), flush=True)
    return out


# ---------------------------------------------------------------------------------------------------- smoothness
def smooth_study(R, forms, mode="fk", n_moves=200, magnet=False):
    """smoothness of long drags: the change of the whole skeleton per mouse move (mm of the largest joint move), for a drag out and back along a
    smooth path (reach, crouch, knee 0.5). max/median near 1 = smooth. With magnet=True the second leg passes through the return magnet."""
    S = R.S; rows = []
    for f in forms:
        for name in ("reach", "crouch", "knee"):
            slv = solver_for(R, f); sc = R.scenario(name, 0.5, steps=n_moves)
            home = pp.HomeMemory(R) if magnet else None
            pose = R.rest_pose(); steps = []; its = []; ms = []
            for leg in (0, 1):
                sess = DragSession(R, slv, mode, pinned=sc["pinned"], memory=home).press(pose, sc["drag_joint"])
                prev = sess.pose.P.copy(); tgs = sc["targets"] if leg == 0 else sc["targets"][::-1]
                for tg in tgs:
                    t0 = time.perf_counter(); p = sess.move(tg); ms.append((time.perf_counter() - t0) * 1e3); its.append(p.iters)
                    steps.append(float(np.linalg.norm(p.P - prev, axis=1).max() * 1e3)); prev = p.P.copy()
                pose = sess.pose
                if home is not None: home.commit(sc["drag_joint"], sess)
            st = np.array(steps); st_nz = st[st > 1e-9]
            rows.append(dict(form=f, pose=name, magnet=magnet, step_mm_median=float(np.median(st)), step_mm_p95=float(np.percentile(st, 95)), step_mm_max=float(st.max()),
                             max_over_median=float(st.max() / max(np.median(st), 1e-9)), iters_median=float(np.median(its)), iters_max=int(max(its)), ms_median=float(np.median(ms)), ms_p95=float(np.percentile(ms, 95))))
        sel = [r for r in rows if r["form"] == f]
        print("SMOOTH %-9s magnet=%s step median %.2f mm, max %.2f mm, max/median %.1f | iters median %.0f max %d | %.1f ms (p95 %.1f)" % (
            f, magnet, np.median([r["step_mm_median"] for r in sel]), max(r["step_mm_max"] for r in sel), max(r["max_over_median"] for r in sel), np.median([r["iters_median"] for r in sel]), max(r["iters_max"] for r in sel),
            np.median([r["ms_median"] for r in sel]), max(r["ms_p95"] for r in sel)), flush=True)
    return rows
