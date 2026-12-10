"""V5 stage 2 harness, inside Bforartists (headless). The pins-review scenarios S1..S8, N1..N10 and the lock cases E1..E5 on the plain biped (auto map) or on the Rigify light biped, with
the old solver (press_e, the kit default, through the V5 solver file: same numbers) and the new preset `puppet`, THROUGH THE RIG: every mouse move is solved, written to the controls and
evaluated (DragSession.move + write_step), the release fits, and every number is measured on the rig. Pictures are drawn from the evaluated rig mesh saved here.

bforartists -b --factory-startup <rig>.blend --python s2_run.py -- <plain|rigify> <out dir> <suite: S|N|E|equiv|all> [--pics] [--spring 1.0] [--solvers old,puppet]"""
import sys, os, json, math, time, hashlib
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_3")  # V52
CODE = os.environ.get("PUPPET_CODE", W + "/code").replace("\\", "/")
for p_ in (W + "/scripts", CODE + "/solver", CODE):
    if p_ not in sys.path: sys.path.insert(0, p_)
import bpy
import numpy as np
import puppet as pp
import scen5 as SC
from skel_gen import rot_angle_deg

A = sys.argv[sys.argv.index("--") + 1:]
KIND, OUT, SUITE = A[0], A[1], A[2]
opt = {}; i = 3
while i < len(A):
    if A[i].startswith("--"):
        k = A[i][2:]
        if i + 1 < len(A) and not A[i + 1].startswith("--"): opt[k] = A[i + 1]; i += 2
        else: opt[k] = True; i += 1
    else: i += 1
os.makedirs(OUT, exist_ok=True); os.makedirs(OUT + "/maps", exist_ok=True)
TMP = os.environ.get("TEMP", OUT)
if KIND == "plain":
    import plain5
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
    m = plain5.auto_map(arm, meshes); mp = OUT + "/maps/A_auto_%s.json" % SUITE; json.dump(m, open(mp, "w"), indent=1)
else: mp = CODE + "/maps/rigify__biped_light.json"
R = pp.Rig(mp, TMP); S = R.S; K = R.K; H = R.height
B = SC.Subject(KIND, S, R.fwd, R.up)
SPRING = float(opt.get("spring", 1.0))
SOLVERS = {"old": R.make_solver("press_e+"), "puppet": R.make_solver("puppet", spring=SPRING)}
WANT = opt.get("solvers", "old,puppet").split(",")
MODE = "fk"
allc = [b.name for b in R.bones]
mesh_objs = [bpy.data.objects[n] for n in R.map["meshes"]]
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
INFO = dict(kind=KIND, blender=bpy.app.version_string, code=CODE, puppet_py_sha256=sha(pp.__file__), map=os.path.basename(mp), map_sha256=sha(mp), spring=SPRING, height_m=H / K, K=K, mode=MODE,
            n_moves=40, spec="drag of 40 smooth moves, each solved, written to the controls and evaluated (write_step); release = fit; all numbers measured on the rig")
st_ = pp.SP.derive_stages(S, R.up, R.map.get("solver", {}).get("stages")); TRUNK = st_["trunk_set"]
INFO["trunk"] = sorted(S.names[j] for j in TRUNK); INFO["stages"] = dict(g2=[S.names[j] for j in st_["g2"]], g3=[S.names[j] for j in st_["g3"]], g4=[S.names[j] for j in st_["g4"]])
FACES = None


def mesh_world():
    global FACES
    dg = bpy.context.evaluated_depsgraph_get(); out = []; tris = []; off = 0
    for ob in mesh_objs:
        ev = ob.evaluated_get(dg); me = ev.data; n = len(me.vertices); a = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", a)
        Mo = np.array(ob.matrix_world); out.append(a.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3])
        if FACES is None:
            me.calc_loop_triangles(); tris.append(np.array([t.vertices[:] for t in me.loop_triangles], int) + off)
        off += n
    if FACES is None: FACES = np.concatenate(tris)
    return np.concatenate(out)


def limb_mask(dj):
    m = np.ones(S.N)
    if dj in TRUNK: m[dj] = 0; return m
    for k in range(S.N):
        if k == dj or S.anc[k, dj]: m[k] = 0
    p = int(S.parent[dj])
    while p >= 0 and p not in TRUNK: m[p] = 0; p = int(S.parent[p])
    return m


def limits_used(pose):
    """fraction of the limit used per limited joint (hinge range or box), the joints at >= 98 %"""
    rv = pose.rv; at = []; fr = {}
    for j in S.dof_joints:
        if S.is_hinge[j]:
            a = float(rv[j] @ S.hinge_axis_loc[j]); u = a / S.hhi[j] if a >= 0 else a / S.hlo[j]; lim = min(S.hhi[j], abs(S.hlo[j])) < 3.0
        else:
            r = rv[j]; u = float(np.max(np.where(r >= 0, r / np.maximum(S.hi[j], 1e-9), r / np.minimum(S.lo[j], -1e-9)))); lim = S.hi[j].max() < 3.0
        if lim: fr[S.names[j]] = round(float(u), 3)
        if lim and u >= 0.98: at.append(S.names[j])
    top = sorted(fr.items(), key=lambda kv: -kv[1])[:3]
    return dict(at_limit=at, max_fraction=(top[0][1] if top else 0.0), top=top, n_limited=len(fr))


def reset():
    R.clear_animation(); R.reset_pose(MODE); R.vl.update()


def run_drag(solver, dname, target, parts, orient, extra_pins=(), locks=(), along=(), capture=False, nmoves=40):
    dj = B.j(dname); target = np.asarray(target, float)
    pose = R.read_pose()[0]; P0r, D0 = R.joint_world(); X0 = mesh_world() if capture else None
    specs = {}
    for pid in parts:
        for sn in SC.PARTS[pid]:
            if B.j(sn) == dj: continue
            kind = "both" if (SC.ORIENT_J.get(pid) == sn and sn in orient) else "loc"
            if specs.get(sn) != "both": specs[sn] = kind
    for sn, kind in extra_pins:
        if B.j(sn) == dj: continue
        old = specs.get(sn)
        specs[sn] = "both" if (old and ((old in ("loc", "both") and kind in ("rot", "both")) or (old in ("rot", "both") and kind in ("loc", "both")))) else kind
    pin_specs = [dict(joint=B.n(sn), kind=k) for sn, k in specs.items()]
    pin_specs += [dict(joint=B.n(sn), kind="loc", along=(B.n(ch), float(t))) for sn, ch, t in along]
    lock_specs = [dict(joint=B.n(sn), stop=bool(st), rot=bool(ro)) for sn, st, ro in locks]
    sess = pp.DragSession(R, solver, MODE, pinned=[]).press(pose.copy(), dj, pin_specs=pin_specs, locks=lock_specs, authored=False)
    path = pose.P[dj][None, :] + (lambda t: (t * t * (3 - 2 * t))[:, None])(np.linspace(0, 1, nmoves)) * (target - pose.P[dj])[None, :]
    ms_s = []; ms_w = []; ms_u = []; pin_solver = 0.0
    pin_j = [x[0] for x in sess.pins]; pin_p = [np.asarray(x[1], float) for x in sess.pins]
    for k in range(nmoves):
        t0 = time.perf_counter(); sess.move(path[k]); t1 = time.perf_counter(); w, u = sess.write_step(); t2 = time.perf_counter()
        ms_s.append((t1 - t0) * 1e3); ms_w.append(w * 1e3); ms_u.append(u * 1e3)
        for pn in sess.pins:
            q = sess.pose.P[pn[0]] if len(pn) < 3 or pn[2] is None else sess.pose.P[pn[0]] + pn[2][1] * (sess.pose.P[pn[2][0]] - sess.pose.P[pn[0]])
            pin_solver = max(pin_solver, float(np.linalg.norm(q - pn[1])))
    fr = sess.release()
    P1r, D1 = R.joint_world(); Pp = sess.pose.P
    def ptr(P, pn): return P[pn[0]] if len(pn) < 3 or pn[2] is None else P[pn[0]] + pn[2][1] * (P[pn[2][0]] - P[pn[0]])
    pins_rig = [float(np.linalg.norm(ptr(P1r, pn) - ptr(P0r, pn))) / K * 1e3 for pn in sess.pins]
    rot_pins = [S.names[j] for j in sess.extra.get("pin_rot", [])]
    rot_move = [float(rot_angle_deg(D1[j], D0[j])) for j in sess.extra.get("pin_rot", [])]
    mask = limb_mask(dj); pinset = set(x[0] for x in sess.pins) | set(sess.extra.get("pin_rot", [])); frz = set(sess.extra.get("frozen", []))
    free = [k for k in range(S.N) if mask[k] > 0 and k != dj and k not in pinset]
    fmove = np.linalg.norm(P1r - P0r, axis=1) / K * 1e3
    other = "LeftHandTip" if dname.startswith("Right") else "RightHandTip"
    nm = lambda s_: float(fmove[B.j(s_)])
    rec = dict(dragged=dname, target_mm_from_start=float(np.linalg.norm(target - pose.P[dj]) / K * 1e3),
               miss_rig_mm=float(np.linalg.norm(P1r[dj] - target) / K * 1e3), miss_solver_mm=float(np.linalg.norm(Pp[dj] - target) / K * 1e3),
               pin_rig_max_mm=max(pins_rig, default=0.0), pin_solver_max_mm=pin_solver / K * 1e3, pin_rot_rig_max_deg=max(rot_move, default=0.0), n_pins=len(sess.pins), n_rot_pins=len(rot_pins),
               free_move_max_mm=float(max([fmove[k] for k in free], default=0.0)), free_worst=(S.names[max(free, key=lambda k: fmove[k])] if free else None),
               head_mm=nm("HeadTop"), chest_mm=nm("Spine2"), hips_mm=nm("Hips"), other_hand_mm=nm("LeftHandTip" if dname.startswith("Right") else "RightHandTip"),
               foot_L_mm=nm("LeftFoot"), foot_R_mm=nm("RightFoot"), body_move_mm=float(fmove[0]),
               ms_solve_median=float(np.median(ms_s)), ms_solve_max=float(np.max(ms_s)), ms_step_median=float(np.median(np.array(ms_s) + np.array(ms_w) + np.array(ms_u))),
               ms_step_max=float(np.max(np.array(ms_s) + np.array(ms_w) + np.array(ms_u))), ms_write_median=float(np.median(ms_w)), ms_update_median=float(np.median(ms_u)),
               stage_max=int(max(getattr(solver, "stage_used", [0])[-nmoves:] or [0])) if hasattr(solver, "stage_used") else None,
               limits=limits_used(sess.pose), fit_updates=fr["updates"], fit_settled=bool(fr["settled"]), rig_vs_solver_joints_mm=float(np.linalg.norm(P1r - Pp, axis=1).max() / K * 1e3),
               overridden=fr.get("overridden"), frozen=[S.names[j] for j in sorted(frz)], frozen_root=bool(sess.extra.get("frozen_root")), joint_P1_mm=(P1r / K * 1e3).tolist() if opt.get("joints") else None)
    cap = None
    if capture:
        cap = dict(X0=X0.astype(np.float32), X1=mesh_world().astype(np.float32), P0=(P0r / K).astype(np.float32), P1=(P1r / K).astype(np.float32), dj=dj, target=(target / K).astype(np.float32),
                   pins=[(int(pn[0]), (None if len(pn) < 3 or pn[2] is None else [int(pn[2][0]), float(pn[2][1])])) for pn in sess.pins], pin_rot=[int(j) for j in sess.extra.get("pin_rot", [])],
                   frozen=[int(j) for j in sorted(frz)], locks=lock_specs, pin_kinds=specs)
    return rec, cap, sess


def pins_kinds_for_picture(cap):
    return cap


results = {}; caps = {}
def save_caps(name):
    if not caps: return
    arr = {}
    for key, c in caps.items():
        for f in ("X0", "X1", "P0", "P1", "target"): arr["%s|%s" % (key, f)] = c[f]
    arr["FACES"] = FACES; arr["names"] = np.array(S.names); arr["parent"] = S.parent
    np.savez_compressed(os.path.join(OUT, "caps_%s.npz" % name), **arr)
    json.dump({k: dict(dj=c["dj"], pins=c["pins"], pin_rot=c["pin_rot"], frozen=c["frozen"], locks=c["locks"], pin_kinds=c["pin_kinds"]) for k, c in caps.items()}, open(os.path.join(OUT, "caps_%s.json" % name), "w"))
    caps.clear()


def line(tag, sol, lab, r):
    print("%-5s %-6s %-26s miss %7.2f | pins rig %5.2f solver %5.2f rotpin %5.2f deg | free %6.1f (head %5.0f chest %5.0f hand2 %5.0f body %5.0f) | limit %.2f | solve %5.1f/%5.1f ms step %5.1f/%5.1f stage %s" % (
        tag, sol, lab, r["miss_rig_mm"], r["pin_rig_max_mm"], r["pin_solver_max_mm"], r["pin_rot_rig_max_deg"], r["free_move_max_mm"], r["head_mm"], r["chest_mm"], r["other_hand_mm"], r["body_move_mm"],
        r["limits"]["max_fraction"], r["ms_solve_median"], r["ms_solve_max"], r["ms_step_median"], r["ms_step_max"], r["stage_max"]), flush=True)


def suite_SN(names, pics):
    scs = SC.scenarios(B)
    for sn in names:
        if sn == "S8": continue
        sc = scs[sn]
        for sol in WANT:
            for lab, dname, tgt in sc["drags"]:
                reset(); rec, cap, _ = run_drag(SOLVERS[sol], dname, tgt, sc["parts"], sc["orient"], capture=pics)
                rec.update(scenario=sn, solver=sol, label=lab, parts=sc["parts"]); results.setdefault(sn, []).append(rec); line(sn, sol, lab, rec)
                if cap: caps["%s|%s|%s" % (sn, sol, lab)] = cap
        if pics: save_caps(sn)


def suite_S8(pics):
    steps = SC.s8_steps(B)
    for sol in WANT:
        reset()
        for k, stp in enumerate(steps):
            ps = R.read_pose()[0]; lab, dname, tgt, parts, orient = stp(ps)
            rec, cap, _ = run_drag(SOLVERS[sol], dname, tgt, parts, orient, capture=pics)
            rec.update(scenario="S8", solver=sol, label=lab, parts=parts); results.setdefault("S8", []).append(rec); line("S8", sol, lab, rec)
            if cap: caps["S8|%s|%s" % (sol, lab)] = cap
    if pics: save_caps("S8")


def suite_E(pics):
    cases = SC.lock_cases(B); out = results.setdefault("E", [])
    for cn, cs in cases.items():
        jn = cs["joint"]
        for sol in WANT:
            for kind in SC.KINDS:
                for lab, dname, tgt in cs["drags"]:
                    parts, orient, extra, locks = SC.kind_specs(kind, jn, *cs["base"])
                    reset(); cap_on = pics and ((kind in ("none", "PIN_both", "LOCK_both", "LOCK_stop", "PIN_rot", "PIN_loc")) and lab == cs["drags"][-1 if cn in ("E3",) else 0][0])
                    rec, cap, _ = run_drag(SOLVERS[sol], dname, tgt, parts, orient, extra_pins=extra, locks=locks, capture=cap_on)
                    S_ = S; j = B.j(jn); rec.update(case=cn, solver=sol, kind=kind, label=lab, joint=jn, joint_move_mm=float(0))
                    out.append(rec)
                    if cap: caps["%s|%s|%s|%s" % (cn, sol, kind, lab)] = cap
                    print("%-4s %-6s %-9s %-26s miss %7.1f pin %5.2f free %6.1f head %5.0f chest %5.0f hips %5.0f hand2 %5.0f footR %5.0f frozen %d" % (cn, sol, kind, lab, rec["miss_rig_mm"], rec["pin_rig_max_mm"],
                          rec["free_move_max_mm"], rec["head_mm"], rec["chest_mm"], rec["hips_mm"], rec["other_hand_mm"], rec["foot_R_mm"], len(rec["frozen"])), flush=True)
        if pics: save_caps(cn)
    # along-bone pin: the ball of the foot as a point on the ankle bone (t = 1) against the toe joint pinned by location, and the middle of the foot (t = 0.5)
    cs = cases["E4b"]; lab, dname, tgt = cs["drags"][0]; rows = []
    for sol in WANT:
        reset(); r_ball, _, _ = run_drag(SOLVERS[sol], dname, tgt, cs["base"][0], cs["base"][1], extra_pins=[("RightToeBase", "loc")], capture=False)
        reset(); r_along1, _, _ = run_drag(SOLVERS[sol], dname, tgt, cs["base"][0], cs["base"][1], along=[("RightFoot", "RightToeBase", 1.0)], capture=False)
        reset(); r_along5, _, _ = run_drag(SOLVERS[sol], dname, tgt, cs["base"][0], cs["base"][1], along=[("RightFoot", "RightToeBase", 0.5)], capture=False)
        rows.append(dict(solver=sol, toe_joint_pin_miss=r_ball["miss_rig_mm"], along_t1_miss=r_along1["miss_rig_mm"], along_t05_miss=r_along5["miss_rig_mm"],
                         toe_pin_foot_moved=r_ball["foot_R_mm"], along_t1_pin_rig_mm=r_along1["pin_rig_max_mm"], along_t05_pin_rig_mm=r_along5["pin_rig_max_mm"],
                         hips_move=[r_ball["hips_mm"], r_along1["hips_mm"], r_along5["hips_mm"]]))
        print("ALONG", sol, rows[-1], flush=True)
    results["E_along"] = rows



def suite_api():
    """pins and locks as part of the map and of the session API: authored entries (off by default), switched on in the map, toggled at press, toggled in the middle of a drag; each against the same
    pins and locks given explicitly. Same drag as E4b (hips down 150 with the left foot pinned) with the ball of the right foot (pin) and the neck (LOCK stop) as the authored entries."""
    cs = SC.lock_cases(B)["E4b"]; lab, dname, tgt = cs["drags"][0]; rows = []
    R.map["pins"]["authored"] = [dict(id="ball_R", joint=B.n("RightToeBase"), kind="loc", on=False), dict(id="foot_R_rot", joint=B.n("RightFoot"), kind="rot", on=False)]
    R.map["locks"] = [dict(id="neck_stop", joint=B.n("Neck"), stop=True, rot=False, on=False)]
    for sol in WANT:
        solver = SOLVERS[sol]
        def drag_api(mid_toggle=None, authored=True, pre_toggle=(), map_on=()):
            for e in R.map["pins"]["authored"] + R.map["locks"]: e["on"] = e["id"] in map_on
            reset(); pose = R.read_pose()[0]; dj = B.j(dname)
            specs = [dict(joint=B.n(sn), kind="both" if SC.ORIENT_J.get(pid) == sn else "loc") for pid in cs["base"][0] for sn in SC.PARTS[pid] if B.j(sn) != dj]
            sess = pp.DragSession(R, solver, MODE, pinned=[]).press(pose.copy(), dj, pin_specs=specs, authored=authored)
            for t_ in pre_toggle: sess.toggle_authored(t_, True)
            path = pose.P[dj][None, :] + (lambda t: (t * t * (3 - 2 * t))[:, None])(np.linspace(0, 1, 40)) * (np.asarray(tgt) - pose.P[dj])[None, :]
            for k in range(40):
                if mid_toggle and k == 20: sess.toggle_authored(mid_toggle, True)
                sess.move(path[k]); sess.write_step()
            sess.release(); P1 = R.joint_world()[0]; return P1, sess
        P_none, _ = drag_api(); P_exp, _ = drag_api(authored=False, pre_toggle=())
        # explicit: the same pins and locks through the session API without the map
        def drag_expl(pins_, locks_):
            for e in R.map["pins"]["authored"] + R.map["locks"]: e["on"] = False
            reset(); pose = R.read_pose()[0]; dj = B.j(dname)
            specs = [dict(joint=B.n(sn), kind="both" if SC.ORIENT_J.get(pid) == sn else "loc") for pid in cs["base"][0] for sn in SC.PARTS[pid] if B.j(sn) != dj] + pins_
            sess = pp.DragSession(R, solver, MODE, pinned=[]).press(pose.copy(), dj, pin_specs=specs, locks=locks_, authored=False)
            path = pose.P[dj][None, :] + (lambda t: (t * t * (3 - 2 * t))[:, None])(np.linspace(0, 1, 40)) * (np.asarray(tgt) - pose.P[dj])[None, :]
            for k in range(40): sess.move(path[k]); sess.write_step()
            sess.release(); return R.joint_world()[0], sess
        P_e, _ = drag_expl([dict(joint=B.n("RightToeBase"), kind="loc"), dict(joint=B.n("RightFoot"), kind="rot")], [dict(joint=B.n("Neck"), stop=True)])
        P_on, s_on = drag_api(map_on=("ball_R", "foot_R_rot", "neck_stop"))
        P_pre, s_pre = drag_api(pre_toggle=("ball_R", "foot_R_rot", "neck_stop"))
        P_mid, s_mid = drag_api(mid_toggle="neck_stop")
        d = lambda a, b: float(np.linalg.norm(a - b, axis=1).max() / K * 1e3)
        rows.append(dict(solver=sol, authored_all_off_vs_no_authored_mm=d(P_none, P_exp), map_on_vs_explicit_mm=d(P_on, P_e), toggled_at_press_vs_explicit_mm=d(P_pre, P_e),
                         explicit_vs_none_mm=d(P_e, P_none), toggled_mid_drag_vs_none_mm=d(P_mid, P_none), toggled_mid_drag_neck_frozen=sorted(s_mid.extra.get("frozen", [])) and [S.names[j] for j in s_mid.extra["frozen"]],
                         pins_in_session=len(s_on.pins), extra_keys=sorted(s_on.extra.keys())))
        print("API", sol, rows[-1], flush=True)
    results["api"] = rows


if SUITE == "api": suite_api()
if SUITE in ("S", "all"): suite_SN(["S1", "S2", "S3", "S4", "S5", "S6", "S7"], bool(opt.get("pics"))); suite_S8(bool(opt.get("pics")))
if SUITE in ("N", "all"): suite_SN(["N%d" % i for i in range(1, 11)], bool(opt.get("pics")))
if SUITE in ("E", "all"): suite_E(bool(opt.get("pics")))
json.dump(dict(info=INFO, results=results), open(os.path.join(OUT, "s2_%s_%s.json" % (KIND, SUITE)), "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
print("DONE", flush=True)
