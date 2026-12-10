"""V51 additions to the review harness (tests lag, units, n10, speed, trace); the rest is rvp.py unchanged. Independent review harness for puppet kit v5 (inside Bforartists, headless). Own code; imports the kit under test (v5/code, read only) and the builder's scenario
names (scen5.py, plain5.py) only for joint names and the plain auto map. Every number is measured on the evaluated rig (joint_world) or on the evaluated mesh.

bforartists -b --factory-startup <copy.blend> --python rvp.py -- <plain|rigify> <out dir> <test[,test]> [k=v ...]
tests: harm, split, pins, smooth, scale, keyed
"""
import sys, os, json, math, time
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_1")
CODE = os.environ.get("PUPPET_CODE", W + "/code").replace("\\", "/")
for p_ in (W + "/scripts", CODE + "/solver", CODE):
    if p_ not in sys.path: sys.path.insert(0, p_)
import bpy
import numpy as np
import puppet as pp
import scen5 as SC
from skel_gen import rot_angle_deg

A = sys.argv[sys.argv.index("--") + 1:]
KIND, OUT, TESTS = A[0], A[1], A[2].split(",")
OPT = dict(a.split("=", 1) for a in A[3:] if "=" in a)
os.makedirs(OUT, exist_ok=True)
TMP = os.environ.get("TEMP", OUT)
SCALE = float(OPT.get("objscale", "1"))


def log(*a): print(*a, flush=True)


if KIND == "plain":
    import plain5
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
    if SCALE != 1.0:
        # scale the whole character about the world origin (armature and every mesh that is not its child)
        for o in [arm] + [bpy.data.objects[n] for n in meshes]:
            if o.parent is None: o.scale = tuple(s * SCALE for s in o.scale); o.location = tuple(x * SCALE for x in o.location)
        bpy.context.view_layer.update()
    m = plain5.auto_map(arm, meshes)
    if "objscale" in OPT:
        m["size"]["normalise"] = dict(height_m=1.75, accept=[1.0, 2.6])     # solver on a 1.75 puppet (K units), as the Rigify map does; scale_m stays the unscaled value (K units)
    mp = OUT + "/map_plain_%s_%d.json" % ("s%g" % SCALE, os.getpid()); json.dump(m, open(mp, "w"), indent=1)
else:
    mp = CODE + "/maps/rigify__biped_light.json"
R = pp.Rig(mp, TMP); S = R.S; K = R.K
B = SC.Subject(KIND, S, R.fwd, R.up)
FWD, UP, RIGHT, LEFT = B.FWD, B.UP, B.RIGHT, B.LEFT
SOL = {"old": R.make_solver("press_e+"), "puppet": R.make_solver("puppet", spring=float(OPT.get("spring", "1")))}
MODE = "fk"
mesh_objs = [bpy.data.objects[n] for n in R.map["meshes"]]
RES = dict(kind=KIND, K=K, height_world_m=R.height / K, objscale=SCALE, code=CODE, puppet_sha=__import__("hashlib").sha256(open(pp.__file__, "rb").read()).hexdigest()[:16])
FACES = None
CAPS = {}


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


def mmax(a, b):
    """largest distance (mm, world) between two vertex arrays"""
    return float(np.linalg.norm(a - b, axis=1).max() * 1e3)


def jd(P1, P0, j=None):
    """joint distance in mm (world). P in K units."""
    d = np.linalg.norm(P1 - P0, axis=-1) / K * 1e3
    return float(d if j is None else d[j]) if np.ndim(d) == 0 or j is not None else d


def reset():
    R.clear_animation(); R.reset_pose(MODE); R.vl.update()


def rel_rot(D, a, b):
    """rotation of joint a relative to joint b (world rotations)"""
    return D[b].T @ D[a]


def limit_viol():
    """largest share of a joint limit used in the pose read back from the rig WITHOUT clamping (>1 = violated)"""
    pose = R.read_pose(clamp=False)[0]; rv = pose.rv; worst = 0.0; wj = None
    for j in S.dof_joints:
        if S.is_hinge[j]:
            a = float(rv[j] @ S.hinge_axis_loc[j]); lim = min(S.hhi[j], abs(S.hlo[j])) < 3.0
            if not lim: continue
            u = a / S.hhi[j] if a >= 0 else a / S.hlo[j]
        else:
            if not S.hi[j].max() < 3.0: continue
            r = rv[j]; u = float(np.max(np.where(r >= 0, r / np.maximum(S.hi[j], 1e-9), r / np.minimum(S.lo[j], -1e-9))))
        if u > worst: worst, wj = float(u), S.names[j]
    return worst, wj


def specs_from_parts(parts, orient, dj):
    specs = {}
    for pid in parts:
        for sn in SC.PARTS[pid]:
            if B.j(sn) == dj: continue
            kind = "both" if (SC.ORIENT_J.get(pid) == sn and sn in orient) else "loc"
            if specs.get(sn) != "both": specs[sn] = kind
    return [dict(joint=B.n(sn), kind=k) for sn, k in specs.items()]


def smooth_path(a, b, n):
    t = np.linspace(0, 1, n + 1)[1:]; s = t * t * (3 - 2 * t)
    return [a + x * (b - a) for x in s]


def lin_path(pts, n_each):
    out = []
    for a, b in zip(pts[:-1], pts[1:]):
        for t in np.linspace(0, 1, n_each + 1)[1:]: out.append(a + t * (b - a))
    return out


def pin_pt(P, pn):
    return P[pn[0]] if len(pn) < 3 or pn[2] is None else P[pn[0]] + pn[2][1] * (P[pn[2][0]] - P[pn[0]])


def drag(sol, dname, path, pins=(), locks=(), events=None, per_move=True, mesh_moves=False, capture=None, release=True, sess_out=None):
    """one drag through the rig. path: list of absolute targets (K units). events: {move index: fn(sess)} run before that move.
    Returns a record with per-move monitoring (rig joints after every write + update)."""
    solver = SOL[sol]; dj = B.j(dname) if isinstance(dname, str) else dname
    pose = R.read_pose()[0]; P0, D0 = R.joint_world(); X0 = mesh_world()
    sess = pp.DragSession(R, solver, MODE, pinned=[]).press(pose.copy(), dj, pin_specs=list(pins), locks=list(locks), authored=False)
    if sess_out is not None: sess_out.append(sess)
    pins0 = [(pn, pin_pt(P0, pn)) for pn in sess.pins]
    Pprev, Dprev = P0, D0; tprev = pose.P[dj].copy()
    ms = []; jump_deg = []; jump_mm = []; mouse_mm = []; jump_joint = []; pin_err = []; miss = []; stage = []; Xm = []; Plist = []
    for k, t in enumerate(path):
        if events and k in events: events[k](sess)
        t0 = time.perf_counter(); sess.move(np.asarray(t, float)); t1 = time.perf_counter(); w, u = sess.write_step(); t2 = time.perf_counter()
        ms.append((t2 - t0) * 1e3)
        if hasattr(solver, "stage_used") and solver.stage_used: stage.append(int(solver.stage_used[-1]))
        if per_move:
            P, D = R.joint_world()
            ang = [rot_angle_deg(D[i], Dprev[i]) if not S.is_end[i] else 0.0 for i in range(S.N)]
            dmm = np.linalg.norm(P - Pprev, axis=1) / K * 1e3; dmm[dj] = 0.0
            jump_deg.append(float(max(ang))); jump_joint.append(S.names[int(np.argmax(ang))]); jump_mm.append(float(dmm.max()))
            mouse_mm.append(float(np.linalg.norm(np.asarray(t) - tprev) / K * 1e3)); tprev = np.asarray(t, float)
            pe = [float(np.linalg.norm(pin_pt(P, pn) - p0) / K * 1e3) for pn, p0 in [(pn, pin_pt(P0, pn)) for pn in sess.pins]]
            pin_err.append(max(pe, default=0.0)); miss.append(float(np.linalg.norm(P[dj] - np.asarray(t)) / K * 1e3))
            Plist.append(P.copy())
            Pprev, Dprev = P, D
        if mesh_moves: Xm.append(mesh_world())
    Xlast = mesh_world(); Plast, Dlast = R.joint_world()
    rec = dict(dragged=S.names[dj], n_moves=len(path))
    if release:
        fr = sess.release()
        rec.update(fit_updates=fr["updates"], session=dict((k_, v_) for k_, v_ in fr.get("session", {}).items() if k_ in ("touch", "dragged_target_travel_mm")),
                   kept=len(fr.get("session", {}).get("kept", [])), restored=len(fr.get("session", {}).get("restored", [])))
    P1, D1 = R.joint_world(); X1 = mesh_world()
    tgt = np.asarray(path[-1], float)
    rec.update(miss_mm=float(np.linalg.norm(P1[dj] - tgt) / K * 1e3), mesh_vs_start_mm=mmax(X1, X0), release_jump_mesh_mm=mmax(X1, Xlast),
               pins_moved_mm=[float(np.linalg.norm(pin_pt(P1, pn) - pin_pt(P0, pn)) / K * 1e3) for pn in sess.pins],
               pins_rot_deg=[float(rot_angle_deg(D1[j], D0[j])) for j in sess.extra.get("pin_rot", [])],
               frozen=[S.names[j] for j in sess.extra.get("frozen", [])], frozen_root=bool(sess.extra.get("frozen_root")))
    if per_move and ms:
        a = np.array(ms)
        rec.update(ms_median=float(np.median(a)), ms_p95=float(np.percentile(a, 95)), ms_max=float(a.max()),
                   max_jump_deg=float(max(jump_deg)), max_jump_deg_move=int(np.argmax(jump_deg)), max_jump_joint=jump_joint[int(np.argmax(jump_deg))],
                   max_jump_mm=float(max(jump_mm)), max_jump_mm_move=int(np.argmax(jump_mm)), mouse_step_mm_median=float(np.median(mouse_mm)),
                   max_pin_err_during_mm=float(max(pin_err, default=0.0)), stages=({int(a_): int(b_) for a_, b_ in zip(*np.unique(stage, return_counts=True))} if stage else None))
        rec["series"] = dict(ms=[round(x, 2) for x in ms], jump_deg=[round(x, 3) for x in jump_deg], jump_mm=[round(x, 3) for x in jump_mm], mouse_mm=[round(x, 3) for x in mouse_mm],
                             miss=[round(x, 2) for x in miss], pin_err=[round(x, 3) for x in pin_err], stage=stage)
    rec["_P0"] = P0; rec["_P1"] = P1; rec["_D0"] = D0; rec["_D1"] = D1; rec["_X0"] = X0; rec["_X1"] = X1; rec["_Xlast"] = Xlast; rec["_Plist"] = Plist; rec["_Xm"] = Xm; rec["_sess"] = sess
    if capture: CAPS[capture] = dict(X0=X0, X1=X1, P0=P0 / K, P1=P1 / K, target=tgt / K, dj=dj, pins=[int(pn[0]) for pn in sess.pins])
    return rec


def pub(rec):
    return {k: v for k, v in rec.items() if not k.startswith("_")}


def named_moves(rec, names):
    P0, P1 = rec["_P0"], rec["_P1"]
    return {n: round(float(np.linalg.norm(P1[B.j(n)] - P0[B.j(n)]) / K * 1e3), 2) for n in names}


def tip(): return B.p("RightHandTip")


# ------------------------------------------------------------------------------------------------------------------------------------
def t_harm():
    out = {}
    starts = ["rest", "posed"]
    def make_start(st):
        reset()
        if st == "posed":      # a pose made with the old solver (as an animator's earlier work): right hand up, left foot forward, hips down
            drag("old", "RightHandTip", smooth_path(tip(), tip() + 0.25 * UP + 0.2 * FWD, 20), per_move=False)
            p = R.read_pose()[0]; j = B.j("LeftFoot"); drag("old", "LeftFoot", smooth_path(p.P[j], p.P[j] + 0.15 * FWD + 0.1 * UP, 20), per_move=False)
            p = R.read_pose()[0]; j = B.j("Hips"); drag("old", "Hips", smooth_path(p.P[j], p.P[j] - 0.06 * UP, 20), pins=specs_from_parts(["footR"], ["RightFoot"], j), per_move=False)
    # (1) touch: press and moves that stay where the joint is
    rows = []
    for st in starts:
        for sol in ("puppet", "old"):
            for dname, parts, orient in [("RightHandTip", [], []), ("RightHandTip", ["hips"], ["Hips"]), ("Hips", ["footL", "footR"], ["LeftFoot", "RightFoot"]), ("HeadTop", ["footL", "footR"], ["LeftFoot", "RightFoot"]), ("LeftFoot", [], [])]:
                make_start(st); p = R.read_pose()[0]; dj = B.j(dname); Xs = mesh_world()
                r = drag(sol, dname, [p.P[dj].copy()] * 6, pins=specs_from_parts(parts, orient, dj), mesh_moves=True)
                during = max(mmax(x, Xs) for x in r["_Xm"])
                rows.append(dict(start=st, solver=sol, dragged=dname, parts=parts, mesh_during_mm=during, mesh_after_mm=r["mesh_vs_start_mm"], kept=r.get("kept"), restored=r.get("restored")))
                log("TOUCH", rows[-1])
    out["touch"] = rows
    # (2) tiny drags
    rows = []
    for st in starts:
        for sol in ("puppet", "old"):
            for dname, d in [("RightHandTip", FWD), ("Hips", -UP)]:
                for mm in (0.001, 0.004, 0.006, 0.01, 0.1, 1.0):
                    make_start(st); p = R.read_pose()[0]; dj = B.j(dname); a = p.P[dj].copy(); b = a + d * mm * 1e-3 * K
                    pins = specs_from_parts(["footL", "footR"], ["LeftFoot", "RightFoot"], dj) if dname == "Hips" else []
                    r = drag(sol, dname, smooth_path(a, b, 5), pins=pins)
                    rows.append(dict(start=st, solver=sol, dragged=dname, size_mm=mm, kept=r.get("kept"), restored=r.get("restored"), mesh_after_mm=r["mesh_vs_start_mm"], miss_mm=r["miss_mm"]))
                    log("TINY", rows[-1])
    out["tiny"] = rows
    # (3) put back: cancel (snapshot restore, as drag_op does on Esc), and out-and-back in one drag then release
    rows = []
    for st in starts:
        for sol in ("puppet", "old"):
            for dname, parts, orient, off in [("RightHandTip", ["hips"], ["Hips"], 0.3 * UP + 0.3 * FWD), ("RightHandTip", [], [], 0.6 * FWD + 0.2 * UP), ("Hips", ["footL", "footR"], ["LeftFoot", "RightFoot"], -0.12 * UP + 0.06 * FWD)]:
                make_start(st); p = R.read_pose()[0]; dj = B.j(dname); a = p.P[dj].copy(); Xs = mesh_world(); Ps = R.joint_world()[0]
                items = R.plan(MODE); snap = R.snapshot([it[0] for it in items])
                r = drag(sol, dname, smooth_path(a, a + off * K, 40), pins=specs_from_parts(parts, orient, dj), release=False)
                R.restore(snap); R.clear_base(); cancel = mmax(mesh_world(), Xs)
                make_start(st); p = R.read_pose()[0]; Xs = mesh_world()
                path = smooth_path(a, a + off * K, 40) + smooth_path(a + off * K, a, 40)
                r2 = drag(sol, dname, path, pins=specs_from_parts(parts, orient, dj))
                before_release = mmax(r2["_Xlast"], Xs)
                make_start(st); Xs = mesh_world()
                path3 = smooth_path(a, a + off * K, 40) + smooth_path(a + off * K, a + FWD * 0.02 * K, 40)     # back to 20 mm from the start: no touch rule
                r3 = drag(sol, dname, path3, pins=specs_from_parts(parts, orient, dj))
                # same 20 mm drag done directly
                make_start(st); r4 = drag(sol, dname, smooth_path(a, a + FWD * 0.02 * K, 40), pins=specs_from_parts(parts, orient, dj))
                rows.append(dict(start=st, solver=sol, dragged=dname, parts=parts, cancel_mesh_mm=cancel, out_back_before_release_mm=before_release, out_back_after_release_mm=r2["mesh_vs_start_mm"],
                                 out_back_kept=r2.get("kept"), out_near_vs_direct_mm=mmax(r3["_X1"], r4["_X1"]), out_near_miss=r3["miss_mm"], direct_miss=r4["miss_mm"]))
                if st == "rest" and dname == "RightHandTip" and not parts:
                    CAPS["hyst_%s" % sol] = dict(X0=r4["_X1"], X1=r3["_X1"], P0=r4["_P1"] / K, P1=r3["_P1"] / K, target=np.asarray(path3[-1]) / K, dj=dj, pins=[])
                log("PUTBACK", rows[-1])
    out["putback"] = rows
    # (4) repeat: the same drag twice from the same start
    rows = []
    for st in starts:
        for sol in ("puppet", "old"):
            res = []
            for rep in range(3):
                make_start(st); p = R.read_pose()[0]; dj = B.j("RightHandTip")
                r = drag(sol, "RightHandTip", smooth_path(p.P[dj], p.P[dj] + (0.3 * UP + 0.3 * FWD) * K, 40), pins=specs_from_parts(["hips"], ["Hips"], dj), per_move=False); res.append(r["_X1"])
            rows.append(dict(start=st, solver=sol, rep2_vs_1_mm=mmax(res[1], res[0]), rep3_vs_1_mm=mmax(res[2], res[0])))
            log("REPEAT", rows[-1])
    out["repeat"] = rows
    RES["harm"] = out


def t_split():
    rows = []
    cases = [("S1T1 hips pinned, hand up+fwd", "RightHandTip", ["hips"], ["Hips"], 0.3 * UP + 0.3 * FWD),
             ("S6T2 nothing pinned, hand out+up+fwd", "RightHandTip", [], [], 0.212 * RIGHT + 0.212 * UP + 0.3 * FWD),
             ("N1 feet pinned, hand low+in", "RightHandTip", ["footL", "footR"], ["LeftFoot", "RightFoot"], 0.35 * FWD - 0.70 * UP + 0.25 * LEFT),
             ("E2 feet pinned, hips down120 fwd60", "Hips", ["footL", "footR"], ["LeftFoot", "RightFoot"], -0.12 * UP + 0.06 * FWD),
             ("S7 left foot pinned, right foot up+fwd", "RightFoot", ["footL"], ["LeftFoot"], 0.25 * UP + 0.4 * FWD),
             ("out of reach, nothing pinned, hand fwd 1.0 m", "RightHandTip", [], [], 1.0 * FWD + 0.2 * UP)]
    NS = [int(x) for x in OPT.get("ns", "1,2,5,10,20,40,100,200").split(",")]
    for lab, dname, parts, orient, off in cases:
        for sol in ("puppet", "old"):
            Xs = {}; Ps = {}; miss = {}
            for n in NS:
                reset(); p = R.read_pose()[0]; dj = B.j(dname); a = p.P[dj].copy()
                r = drag(sol, dname, smooth_path(a, a + off * K, n), pins=specs_from_parts(parts, orient, dj), per_move=False)
                Xs[n] = r["_X1"]; Ps[n] = r["_P1"]; miss[n] = round(r["miss_mm"], 2)
            ref = 40 if 40 in Xs else NS[-1]
            vs = {n: round(mmax(Xs[n], Xs[ref]), 2) for n in NS}
            worst_pair = max(mmax(Xs[a], Xs[b]) for a in NS for b in NS)
            rows.append(dict(case=lab, solver=sol, mesh_vs_40_mm=vs, worst_pair_mm=worst_pair, miss_mm=miss))
            log("SPLIT", rows[-1])
            if lab.startswith("S6T2") or lab.startswith("N1") or lab.startswith("E2"):
                n1, n2 = (min(vs, key=lambda n: vs[n] if n != ref else 1e9), ref)
                worst_n = max(vs, key=lambda n: vs[n])
                CAPS["split_%s_%s" % (lab.split()[0], sol)] = dict(X0=Xs[ref], X1=Xs[worst_n], P0=Ps[ref] / K, P1=Ps[worst_n] / K, target=(a + off * K) / K, dj=dj, pins=[], note="n=%d vs n=%d" % (worst_n, ref))
    RES["split"] = rows


def t_pins():
    out = []
    feet = specs_from_parts(["footL", "footR"], ["LeftFoot", "RightFoot"], -1)
    def run(lab, sol, dname, path_fn, pins, locks=(), events=None, extra=None, cap=None):
        reset(); p = R.read_pose()[0]; dj = B.j(dname); path = path_fn(p.P[dj].copy())
        r = drag(sol, dname, path, pins=pins, locks=locks, events=events, capture=cap)
        lv, lj = limit_viol()
        rec = dict(case=lab, solver=sol, miss_mm=round(r["miss_mm"], 2), pins_moved_max_mm=round(max(r["pins_moved_mm"], default=0.0), 3), pins_moved_mm=[round(x, 3) for x in r["pins_moved_mm"]],
                   pin_rot_deg=[round(x, 3) for x in r["pins_rot_deg"]], max_pin_err_during_mm=round(r["max_pin_err_during_mm"], 3), max_jump_deg=round(r["max_jump_deg"], 2), max_jump_joint=r["max_jump_joint"],
                   max_jump_move=r["max_jump_deg_move"], max_jump_mm=round(r["max_jump_mm"], 2), max_jump_mm_move=r["max_jump_mm_move"], mouse_step_mm=round(r["mouse_step_mm_median"], 2),
                   ms_median=round(r["ms_median"], 1), ms_max=round(r["ms_max"], 1), limit_used_max=round(lv, 3), limit_joint=lj, release_jump_mm=round(r["release_jump_mesh_mm"], 3),
                   frozen=r["frozen"], frozen_root=r["frozen_root"], stages=r["stages"],
                   moved=named_moves(r, ["Hips", "Spine2", "Neck", "Head", "HeadTop", "RightShoulder", "LeftShoulder", "RightArm", "LeftHandTip", "RightHandTip", "LeftFoot", "RightFoot", "LeftToeBase", "RightToeBase"]))
        if extra: rec.update(extra(r))
        out.append(rec); log("PINS", json.dumps(rec)); return r
    for sol in ("puppet", "old"):
        T1 = lambda a: smooth_path(a, a + (0.3 * UP + 0.3 * FWD) * K, 40)
        # B1 hold the hips by location only, pull a hand
        run("B1 hips PIN loc; pull R hand up300 fwd300", sol, "RightHandTip", T1, [dict(joint=B.n("Hips"), kind="loc")],
            extra=lambda r: dict(hips_turn_deg=round(rot_angle_deg(r["_D1"][B.j("Hips")], r["_D0"][B.j("Hips")]), 2)), cap="B1_%s" % sol)
        # B2 + pin the head
        run("B2 hips + head PIN loc; pull R hand", sol, "RightHandTip", T1, [dict(joint=B.n("Hips"), kind="loc"), dict(joint=B.n("Head"), kind="loc")],
            extra=lambda r: dict(spine_bend_deg=round(rot_angle_deg(rel_rot(r["_D1"], B.j("Spine2"), B.j("Hips")), rel_rot(r["_D0"], B.j("Spine2"), B.j("Hips"))), 2)))
        # B3 hands and feet pinned, hips travel between the anchors in one drag and back to the start
        four = specs_from_parts(["handL", "handR", "footL", "footR"], ["LeftHand", "RightHand", "LeftFoot", "RightFoot"], -1)
        def B3path(a):
            pts = [a, a - 0.10 * UP * K, a - 0.10 * UP * K + 0.10 * FWD * K, a - 0.10 * UP * K + 0.10 * RIGHT * K, a - 0.10 * UP * K - 0.10 * FWD * K, a - 0.10 * UP * K + 0.10 * LEFT * K, a]
            return lin_path(pts, 30)
        run("B3 hands+feet pinned; hips around 4 anchors and back", sol, "Hips", B3path, four,
            extra=lambda r: dict(back_at_start_joints_mm=round(float(np.max(np.linalg.norm(r["_Plist"][-1] - r["_P0"], axis=1)) / K * 1e3), 2), back_at_start_mesh_after_release_mm=round(r["mesh_vs_start_mm"], 2)))
        # B4 ball of the foot pinned (location), lift the hips
        run("B4 both toe balls PIN loc; hips up80 fwd100", sol, "Hips", lambda a: smooth_path(a, a + (0.08 * UP + 0.10 * FWD) * K, 40),
            [dict(joint=B.n("LeftToeBase"), kind="loc"), dict(joint=B.n("RightToeBase"), kind="loc")],
            extra=lambda r: dict(heel_R_up_mm=round(float((r["_P1"][B.j("RightFoot")] - r["_P0"][B.j("RightFoot")]) @ UP / K * 1e3), 2), foot_R_turn_deg=round(rot_angle_deg(r["_D1"][B.j("RightFoot")], r["_D0"][B.j("RightFoot")]), 2)))
        run("B4b both toe balls PIN loc; hips down150", sol, "Hips", lambda a: smooth_path(a, a - 0.15 * UP * K, 40),
            [dict(joint=B.n("LeftToeBase"), kind="loc"), dict(joint=B.n("RightToeBase"), kind="loc")],
            extra=lambda r: dict(heel_R_up_mm=round(float((r["_P1"][B.j("RightFoot")] - r["_P0"][B.j("RightFoot")]) @ UP / K * 1e3), 2)))
        # B5 LOCK stop on the neck; sweep the hips (feet pinned); what turns where
        def neckinfo(r):
            D0, D1 = r["_D0"], r["_D1"]; n, h, c = B.j("Neck"), B.j("Head"), B.j("Spine2")
            return dict(neck_vs_chest_deg=round(rot_angle_deg(rel_rot(D1, n, c), rel_rot(D0, n, c)), 2), head_vs_neck_deg=round(rot_angle_deg(rel_rot(D1, h, n), rel_rot(D0, h, n)), 2),
                        head_vs_chest_deg=round(rot_angle_deg(rel_rot(D1, h, c), rel_rot(D0, h, c)), 2), head_world_deg=round(rot_angle_deg(D1[h], D0[h]), 2), chest_world_deg=round(rot_angle_deg(D1[c], D0[c]), 2))
        hsweep = lambda a: lin_path([a, a + (-0.12 * UP + 0.06 * FWD) * K, a + (-0.12 * UP + 0.10 * RIGHT) * K], 30)
        for lk, ll in [("none", []), ("stop", [dict(joint=B.n("Neck"), stop=True, rot=False)]), ("rot", [dict(joint=B.n("Neck"), stop=False, rot=True)]), ("both", [dict(joint=B.n("Neck"), stop=True, rot=True)])]:
            run("B5 feet pinned; neck LOCK %s; hips sweep" % lk, sol, "Hips", hsweep, feet, locks=ll, extra=neckinfo, cap=("B5_%s_%s" % (lk, sol)) if lk in ("none", "stop") else None)
        run("B5c neck LOCK stop; drag head top (below the lock)", sol, "HeadTop", lambda a: smooth_path(a, a + 0.15 * FWD * K, 40), feet, locks=[dict(joint=B.n("Neck"), stop=True)], extra=neckinfo)
        # B6 LOCK rotation on the wrist while the whole arm is dragged by the hand tip
        def wrist(r):
            D0, D1 = r["_D0"], r["_D1"]; h, f = B.j("RightHand"), B.j("RightForeArm")
            return dict(wrist_bend_deg=round(rot_angle_deg(rel_rot(D1, h, f), rel_rot(D0, h, f)), 3), hand_world_deg=round(rot_angle_deg(D1[h], D0[h]), 2))
        run("B6 wrist LOCK rot; drag R hand tip up300 fwd300", sol, "RightHandTip", T1, [dict(joint=B.n("Hips"), kind="both")], locks=[dict(joint=B.n("RightHand"), rot=True)], extra=wrist)
        run("B6b no lock (reference); drag R hand tip up300 fwd300", sol, "RightHandTip", T1, [dict(joint=B.n("Hips"), kind="both")], extra=wrist)
        # B7 PIN rotation only on the wrist; drag the elbow
        run("B7 wrist PIN rot only; elbow up150", sol, "RightForeArm", lambda a: smooth_path(a, a + 0.15 * UP * K, 40), [dict(joint=B.n("RightHand"), kind="rot")],
            extra=lambda r: dict(hand_moved_mm=round(float(np.linalg.norm(r["_P1"][B.j("RightHand")] - r["_P0"][B.j("RightHand")]) / K * 1e3), 1), **wrist(r)))
        # C1 three and five pins
        run("C1 hips(both)+head(loc)+L hand(both); pull R hand", sol, "RightHandTip", T1,
            [dict(joint=B.n("Hips"), kind="both"), dict(joint=B.n("Head"), kind="loc"), dict(joint=B.n("LeftHand"), kind="both")])
        run("C1b feet+L hand+head+hips; pull R hand fwd300 down200", sol, "RightHandTip", lambda a: smooth_path(a, a + (0.3 * FWD - 0.2 * UP) * K, 40),
            feet + [dict(joint=B.n("LeftHand"), kind="both"), dict(joint=B.n("Head"), kind="loc"), dict(joint=B.n("Hips"), kind="loc")])
        # C2 contradictory: target far out of reach with both feet pinned; hips far down with hands and feet pinned
        run("C2 feet pinned; R hand 1.2 m forward (out of reach)", sol, "RightHandTip", lambda a: smooth_path(a, a + (1.2 * FWD + 0.3 * UP) * K, 60), feet)
        run("C2b hands+feet pinned; hips down400", sol, "Hips", lambda a: smooth_path(a, a - 0.40 * UP * K, 60), four)
        # C3 pin and lock on the same joint
        run("C3 elbow PIN loc + LOCK rot; drag R hand tip", sol, "RightHandTip", lambda a: smooth_path(a, a + (0.15 * FWD + 0.1 * UP) * K, 40),
            [dict(joint=B.n("RightForeArm"), kind="loc")], locks=[dict(joint=B.n("RightForeArm"), rot=True)],
            extra=lambda r: dict(elbow_bend_deg=round(rot_angle_deg(rel_rot(r["_D1"], B.j("RightForeArm"), B.j("RightArm")), rel_rot(r["_D0"], B.j("RightForeArm"), B.j("RightArm"))), 3)))
        run("C3b neck PIN both + LOCK stop; feet pinned; hips down120 fwd60", sol, "Hips", lambda a: smooth_path(a, a + (-0.12 * UP + 0.06 * FWD) * K, 40),
            feet + [dict(joint=B.n("Neck"), kind="both")], locks=[dict(joint=B.n("Neck"), stop=True)], extra=neckinfo)
        # C4 toggling a pin in the middle of a drag
        T2 = lambda a: smooth_path(a, a + (0.212 * RIGHT + 0.212 * UP + 0.3 * FWD) * K, 40)
        def ev_set_hips(s): s.set_pin(B.n("Hips"), "loc")
        def ev_clear_hips(s): s.clear_pin(B.n("Hips"))
        def ev_lock_neck(s): s.set_lock(B.n("Neck"), stop=True)
        tog = lambda r: dict(jump_at_toggle_mm=round(r["series"]["jump_mm"][20], 2), jump_at_toggle_deg=round(r["series"]["jump_deg"][20], 2), jump_before_mm=round(max(r["series"]["jump_mm"][15:20]), 2),
                             hips_at_19_vs_press_mm=round(float(np.linalg.norm(r["_Plist"][19][B.j("Hips")] - r["_P0"][B.j("Hips")]) / K * 1e3), 1))
        run("C4 nothing pinned; hips PIN loc switched ON at move 20; pull R hand", sol, "RightHandTip", T2, [], events={20: ev_set_hips}, extra=tog, cap="C4on_%s" % sol)
        run("C4b hips PIN loc switched OFF at move 20; pull R hand", sol, "RightHandTip", T2, [dict(joint=B.n("Hips"), kind="loc")], events={20: ev_clear_hips}, extra=tog)
        run("C4c feet pinned; neck LOCK stop ON at move 20; hips down120 fwd60", sol, "Hips", lambda a: smooth_path(a, a + (-0.12 * UP + 0.06 * FWD) * K, 40), feet, events={20: ev_lock_neck}, extra=tog)
        # C5 pin at a point in the middle of a bone
        run("C5 forearm mid-point PIN (t=0.5); drag R hand tip fwd150 up100", sol, "RightHandTip", lambda a: smooth_path(a, a + (0.15 * FWD + 0.1 * UP) * K, 40),
            [dict(joint=B.n("RightForeArm"), kind="loc", along=(B.n("RightHand"), 0.5))])
        run("C5b thigh mid-point PIN (t=0.5) + L foot; hips down150", sol, "Hips", lambda a: smooth_path(a, a - 0.15 * UP * K, 40),
            specs_from_parts(["footL"], ["LeftFoot"], -1) + [dict(joint=B.n("RightUpLeg"), kind="loc", along=(B.n("RightLeg"), 0.5))])
    RES["pins"] = out


def t_smooth():
    rows = []
    configs = [("none", []), ("hips pinned", specs_from_parts(["hips"], ["Hips"], -1)), ("feet pinned", specs_from_parts(["footL", "footR"], ["LeftFoot", "RightFoot"], -1))]
    nfac = float(OPT.get("nfac", "1"))
    for sol in OPT.get("solvers", "puppet,old").split(","):
        for cname, pins in configs:
            if "cfg" in OPT and cname.replace(" ", "_") not in OPT["cfg"].split(","): continue     # V51: filters for quick runs
            for pname in ("line", "circle", "past_reach"):
                if "path" in OPT and pname not in OPT["path"].split(","): continue
                reset(); p = R.read_pose()[0]; dj = B.j("RightHandTip"); a = p.P[dj].copy()
                if pname == "line":
                    b = a + (0.3 * UP + 0.3 * FWD) * K; n = int(240 * nfac); path = lin_path([a, b, a], n); marks = [n - 1, 2 * n - 1]
                elif pname == "circle":
                    r_ = 0.15 * K; c = a + r_ * FWD; n = int(360 * nfac); path = []
                    for lap in range(2):
                        for i in range(1, n + 1):
                            th = 2 * math.pi * i / n; path.append(c - r_ * math.cos(th) * FWD + r_ * math.sin(th) * UP)
                    marks = [n - 1, 2 * n - 1]
                else:
                    b = a + (0.9 * FWD + 0.3 * UP) * K; n = int(200 * nfac); path = lin_path([a, b, a], n); marks = [n - 1, 2 * n - 1]
                r = drag(sol, "RightHandTip", path, pins=pins)
                Pl = r["_Plist"]; P0 = r["_P0"]
                ret = float(np.max(np.linalg.norm(Pl[marks[-1]] - P0, axis=1)) / K * 1e3)
                lap1 = float(np.max(np.linalg.norm(Pl[marks[0]] - P0, axis=1)) / K * 1e3) if pname == "circle" else None
                # jitter: per move, the largest joint move (non-dragged) divided by the mouse step; second difference of joint paths
                Pa = np.array(Pl); acc = np.linalg.norm(Pa[2:] - 2 * Pa[1:-1] + Pa[:-2], axis=2) / K * 1e3; acc[:, dj] = 0
                ratio = np.array(r["series"]["jump_mm"]) / np.maximum(np.array(r["series"]["mouse_mm"]), 1e-9)
                rows.append(dict(solver=sol, pins=cname, path=pname, moves=len(path), mouse_step_mm=round(r["mouse_step_mm_median"], 2), return_drift_joints_mm=round(ret, 2), lap1_drift_mm=lap1,
                                 mesh_end_vs_start_after_release_mm=round(r["mesh_vs_start_mm"], 2), release_jump_mm=round(r["release_jump_mesh_mm"], 3),
                                 max_jump_deg=round(r["max_jump_deg"], 2), max_jump_joint=r["max_jump_joint"], max_jump_mm=round(r["max_jump_mm"], 2), jump_ratio_max=round(float(ratio.max()), 2),
                                 jump_ratio_p99=round(float(np.percentile(ratio, 99)), 2), accel_max_mm=round(float(acc.max()), 3), accel_p99_mm=round(float(np.percentile(acc.max(1), 99)), 3),
                                 ms_median=round(r["ms_median"], 1), ms_p95=round(r["ms_p95"], 1), ms_max=round(r["ms_max"], 1), stages=r["stages"], max_pin_err_during_mm=round(r["max_pin_err_during_mm"], 3),
                                 miss_series_max=round(max(r["series"]["miss"]), 1)))
                rows[-1]["series"] = dict(jump_deg=r["series"]["jump_deg"], jump_mm=r["series"]["jump_mm"], ms=r["series"]["ms"], stage=r["series"]["stage"])
                log("SMOOTH", json.dumps({k: v for k, v in rows[-1].items() if k != "series"}))
                if pname in ("line", "past_reach") and cname == "none":
                    CAPS["ret_%s_%s" % (pname, sol)] = dict(X0=r["_X0"], X1=r["_Xlast"], P0=P0 / K, P1=Pl[-1] / K, target=np.asarray(path[-1]) / K, dj=dj, pins=[])
    RES["smooth"] = rows


def t_scale():
    """the small-press rule and the touch rule at another object scale (run with objscale=0.01 / 1 / 100)"""
    rows = []
    for sol in ("puppet", "old"):
        for dname, d in [("RightHandTip", FWD), ("Hips", -UP)]:
            for frac in (1e-7, 1e-6, 3e-6, 1e-5, 1e-4, 1e-3):
                reset(); p = R.read_pose()[0]; dj = B.j(dname); a = p.P[dj].copy(); dist = frac * R.height       # K units
                r = drag(sol, dname, smooth_path(a, a + d * dist, 5), per_move=False)
                world_mm = dist / K * 1e3
                Hmm = R.height / K * 1e3
                rows.append(dict(solver=sol, dragged=dname, frac_of_height=frac, drag_world_mm=world_mm, kept=r.get("kept"), restored=r.get("restored"), touch=r["session"].get("touch"),
                                 mesh_after_rel_height=r["mesh_vs_start_mm"] / Hmm, miss_rel=r["miss_mm"] / max(world_mm, 1e-12)))
                log("SCALE", rows[-1])
    RES["scale"] = rows
    RES["picking_note"] = dict(K=K, note="drag_op.py picks joints and intersects the mouse plane with pose.P, which is in K units; K != 1 means world and puppet units differ")


def t_keyed():
    """existing keyed animation and the key step after a puppet drag. (a) every plan control keyed at 1, 11, 21, 31; drag at 16 (between keys) and at 11 (on a key);
    (b) the arm controls have no curve (bracket keys); (c) only the rotation channels are keyed (the body control's location has no curve)"""
    rows = []; items = R.plan(MODE); ctr = [it[0] for it in items]; sc = bpy.context.scene; FR = list(range(1, 41))
    rng = np.random.default_rng(7)
    arm_ctr = [it[0] for it in items if it[2] in (B.n("RightArm"), B.n("RightForeArm"), B.n("RightHand"), B.n("RightShoulder"))]
    def build(variant):
        reset(); sc.frame_set(1)
        for f in (1, 11, 21, 31):
            for c in ctr:
                pb_ = R.pb[c]
                if variant == "noarm" and c in arm_ctr: continue
                e = rng.uniform(-0.25, 0.25, 3); q = __import__("mathutils").Euler(e, 'XYZ').to_quaternion()
                if pb_.rotation_mode == 'QUATERNION': pb_.rotation_quaternion = q
                elif pb_.rotation_mode == 'AXIS_ANGLE': ax, an = q.to_axis_angle(); pb_.rotation_axis_angle = (an, *ax)
                else: pb_.rotation_euler = q.to_euler(pb_.rotation_mode)
                rp = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(pb_.rotation_mode, "rotation_euler")
                if variant != "rotonly": pb_.keyframe_insert("location", frame=f, group=c); pb_.keyframe_insert("scale", frame=f, group=c)
                pb_.keyframe_insert(rp, frame=f, group=c)
            # body control moves a little between keys
        R.reset_pose(None)
        for c in ctr: R.pb[c].location = (0, 0, 0)
        sc.frame_set(1); R.vl.update()
    def frames():
        out = {}
        for g in FR: sc.frame_set(g); out[g] = mesh_world()
        return out
    for variant in ("all", "noarm", "rotonly"):
        for f, dname, parts, orient, off in [(16, "RightHandTip", ["hips"], ["Hips"], 0.2 * UP + 0.2 * FWD), (11, "RightHandTip", ["hips"], ["Hips"], 0.2 * UP + 0.2 * FWD),
                                             (16, "Hips", ["footL", "footR"], ["LeftFoot", "RightFoot"], -0.1 * UP + 0.05 * FWD)]:
            for sol in ("puppet", "old"):
                rng = np.random.default_rng(7); build(variant); A0 = frames()
                sc.frame_set(f); R.vl.update(); p = R.read_pose()[0]; dj = B.j(dname)
                r = drag(sol, dname, smooth_path(p.P[dj], p.P[dj] + off * K, 30), pins=specs_from_parts(parts, orient, dj), per_move=False)
                sess = r["_sess"]; n = R.key_controls(sess.controls, f, switch_props=False)
                A1 = frames()
                ch = {g: mmax(A1[g], A0[g]) for g in FR}
                rows.append(dict(variant=variant, frame=f, dragged=dname, solver=sol, keys_inserted=n, at_drag_frame_mm=round(ch[f], 1), at_frame_1=round(ch[1], 3), at_frame_11=round(ch[11], 3), at_frame_21=round(ch[21], 3), at_frame_31=round(ch[31], 3),
                                 max_frames_1_10=round(max(ch[g] for g in range(1, 11)), 3), max_frames_22_40=round(max(ch[g] for g in range(22, 41)), 3), max_frames_32_40=round(max(ch[g] for g in range(32, 41)), 3)))
                log("KEYED", rows[-1])
    RES["keyed"] = rows


def t_diag():
    """per move: does the jump come from the solver (puppet pose) or from the write-back (rig)? rig-vs-solver joint disagreement per move"""
    rows = []
    T1 = 0.3 * UP + 0.3 * FWD; T2 = 0.212 * RIGHT + 0.212 * UP + 0.3 * FWD
    cases = [("B1 hips loc; hand T1", "RightHandTip", [dict(joint=B.n("Hips"), kind="loc")], T1),
             ("S1 hips both; hand T1", "RightHandTip", specs_from_parts(["hips"], ["Hips"], -1), T1),
             ("S6 nothing; hand T2", "RightHandTip", [], T2),
             ("B4 toe balls loc; hips up80 fwd100", "Hips", [dict(joint=B.n("LeftToeBase"), kind="loc"), dict(joint=B.n("RightToeBase"), kind="loc")], 0.08 * UP + 0.10 * FWD)]
    for lab, dname, pins, off in cases:
        for sol in ("puppet", "old"):
            reset(); p = R.read_pose()[0]; dj = B.j(dname); a = p.P[dj].copy()
            path = smooth_path(a, a + off * K, int(OPT.get("n", "40")))
            pose0 = R.read_pose()[0]; P0, _ = R.joint_world()
            sess = pp.DragSession(R, SOL[sol], MODE, pinned=[]).press(pose0.copy(), dj, pin_specs=pins, authored=False)
            prevS = pose0.P.copy(); prevR = P0.copy(); per = []
            NX = int(OPT.get("extra_updates", "0")); dis_first = []
            for k, t in enumerate(path):
                sess.move(np.asarray(t)); sess.write_step(); Ps = sess.pose.P.copy(); Pr = R.joint_world()[0]
                if NX:
                    dis_first.append(float(np.linalg.norm(Pr - Ps, axis=1).max() / K * 1e3))
                    for _x in range(NX): sess.write_step()
                    Pr = R.joint_world()[0]
                js = np.linalg.norm(Ps - prevS, axis=1) / K * 1e3; jr = np.linalg.norm(Pr - prevR, axis=1) / K * 1e3; js[dj] = 0; jr[dj] = 0
                dis = np.linalg.norm(Pr - Ps, axis=1) / K * 1e3
                pe = max([float(np.linalg.norm(pin_pt(Pr, pn) - pn[1]) / K * 1e3) for pn in sess.pins], default=0.0)
                pes = max([float(np.linalg.norm(pin_pt(Ps, pn) - pn[1]) / K * 1e3) for pn in sess.pins], default=0.0)
                per.append(dict(k=k, solver_jump=round(float(js.max()), 1), solver_jump_joint=S.names[int(js.argmax())], rig_jump=round(float(jr.max()), 1), rig_jump_joint=S.names[int(jr.argmax())],
                                rig_vs_solver=round(float(dis.max()), 2), rig_vs_solver_joint=S.names[int(dis.argmax())], pin_err_rig=round(pe, 2), pin_err_solver=round(pes, 3),
                                stage=(SOL[sol].stage_used[-1] if hasattr(SOL[sol], "stage_used") else None), iters=int(getattr(sess.pose, "iters", -1))))
                prevS, prevR = Ps, Pr
            sess.release()
            w = max(per, key=lambda d: d["rig_jump"])
            if NX: log("DIAGX", lab, sol, "disagree after 1 update: max %.2f mm; after %d more updates: max %.2f mm" % (max(dis_first), NX, max(d["rig_vs_solver"] for d in per)))
            rows.append(dict(case=lab, solver=sol, dis_first_max=(max(dis_first) if NX else None), worst_rig_jump=w,worst_solver_jump=max(per, key=lambda d: d["solver_jump"]), worst_disagree=max(per, key=lambda d: d["rig_vs_solver"]), per=per))
            log("DIAG", lab, sol, "rig", w, "| solver", rows[-1]["worst_solver_jump"], "| disagree", rows[-1]["worst_disagree"])
    RES["diag"] = rows


def t_pics():
    """captures for the review pictures: (a) write-back lag during a drag (rig after the one update a move gets vs the same move after 4 more updates);
    (b) a pin switched on in the middle of a drag (move 19 vs move 21); (c) only rotation keyed: frame 1 before and after a hips drag at frame 16; (d) the biggest per-move jump of B3"""
    feet = specs_from_parts(["footL", "footR"], ["LeftFoot", "RightFoot"], -1)
    # (a) lag
    lab, dname, pins, off, kpic = ("B4", "Hips", [dict(joint=B.n("LeftToeBase"), kind="loc"), dict(joint=B.n("RightToeBase"), kind="loc")], 0.08 * UP + 0.10 * FWD, int(OPT.get("lagk", "21")))
    if KIND == "plain": lab, dname, pins, off, kpic = ("B1", "RightHandTip", [dict(joint=B.n("Hips"), kind="loc")], 0.3 * UP + 0.3 * FWD, 26)
    reset(); p = R.read_pose()[0]; dj = B.j(dname); a = p.P[dj].copy(); path = smooth_path(a, a + off * K, 40)
    sess = pp.DragSession(R, SOL["puppet"], MODE, pinned=[]).press(p.copy(), dj, pin_specs=pins, authored=False); best = None
    for k, t in enumerate(path):
        sess.move(np.asarray(t)); sess.write_step()
        if k == kpic:
            X1 = mesh_world(); P1 = R.joint_world()[0]
            for _ in range(4): sess.write_step()
            X0 = mesh_world(); P0 = R.joint_world()[0]
            CAPS["lag_%s_k%d" % (lab, k)] = dict(X0=X0, X1=X1, P0=P0 / K, P1=P1 / K, target=np.asarray(t) / K, dj=dj, pins=[int(pn[0]) for pn in sess.pins], note="solid = what the window shows after the one update a move gets; ghost = the same move after 4 more updates (the solver's pose); worst %.0f mm" % mmax(X1, X0))
            log("LAGPIC", lab, k, mmax(X1, X0))
    sess.release()
    # (b) pin switched on at move 20
    reset(); p = R.read_pose()[0]; dj = B.j("RightHandTip"); a = p.P[dj].copy(); path = smooth_path(a, a + (0.212 * RIGHT + 0.212 * UP + 0.3 * FWD) * K, 40)
    sess = pp.DragSession(R, SOL["puppet"], MODE, pinned=[]).press(p.copy(), dj, authored=False); Xs = {}; Ps = {}
    for k, t in enumerate(path):
        if k == 20: sess.set_pin(B.n("Hips"), "loc")
        sess.move(np.asarray(t)); sess.write_step()
        if k in (19, 20, 21): Xs[k] = mesh_world(); Ps[k] = R.joint_world()[0]
    sess.release()
    CAPS["toggle_on"] = dict(X0=Xs[19], X1=Xs[20], P0=Ps[19] / K, P1=Ps[20] / K, target=np.asarray(path[20]) / K, dj=dj, pins=[B.j("Hips")], note="ghost = move 19, solid = move 20 (hips PIN switched on at move 20); worst %.0f mm, mouse moved %.0f mm" % (mmax(Xs[20], Xs[19]), np.linalg.norm(path[20] - path[19]) / K * 1e3))
    log("TOGGLE 19-20 %.1f  20-21 %.1f  19-21 %.1f" % (mmax(Xs[20], Xs[19]), mmax(Xs[21], Xs[20]), mmax(Xs[21], Xs[19])))
    log("TOGGLEPIC", mmax(Xs[21], Xs[19]))
    # (c) rotation-only keys: the hips drag at frame 16 changes frame 1
    sc = bpy.context.scene; items = R.plan(MODE); ctr = [it[0] for it in items]; rng = np.random.default_rng(7); import mathutils
    reset(); sc.frame_set(1)
    for f in (1, 11, 21, 31):
        for c in ctr:
            pb_ = R.pb[c]; e = rng.uniform(-0.25, 0.25, 3); q = mathutils.Euler(e, 'XYZ').to_quaternion()
            if pb_.rotation_mode == 'QUATERNION': pb_.rotation_quaternion = q
            elif pb_.rotation_mode == 'AXIS_ANGLE': ax, an = q.to_axis_angle(); pb_.rotation_axis_angle = (an, *ax)
            else: pb_.rotation_euler = q.to_euler(pb_.rotation_mode)
            pb_.keyframe_insert({"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(pb_.rotation_mode, "rotation_euler"), frame=f, group=c)
    R.reset_pose(None); sc.frame_set(1); R.vl.update(); XA = mesh_world(); PA = R.joint_world()[0]
    sc.frame_set(16); R.vl.update(); p = R.read_pose()[0]; dj = B.j("Hips")
    r = drag("puppet", "Hips", smooth_path(p.P[dj], p.P[dj] + (-0.1 * UP + 0.05 * FWD) * K, 30), pins=specs_from_parts(["footL", "footR"], ["LeftFoot", "RightFoot"], dj), per_move=False)
    R.key_controls(r["_sess"].controls, 16, switch_props=False); sc.frame_set(1); R.vl.update(); XB = mesh_world(); PB_ = R.joint_world()[0]
    CAPS["rotonly_frame1"] = dict(X0=XA, X1=XB, P0=PA / K, P1=PB_ / K, target=PB_[dj] / K, dj=dj, pins=[], note="frame 1 (a key frame 15 frames away) before (ghost) and after (solid) a hips drag keyed at frame 16; only rotation was keyed; worst %.0f mm" % mmax(XB, XA))
    log("ROTONLYPIC", mmax(XB, XA))
    R.clear_animation(); sc.frame_set(1)




# ==================================================================================================== V51 additions
def t_lag():
    """F2: during the drag, after the call that writes a move, how far is the rig from the state it settles in for the same pose? (mesh and joints after the move's write, against the same move
    after 6 more plain write + update rounds), how far are the pinned points from where they were pinned, and how far is the rig from the solver's pose."""
    rows = []
    T1 = 0.3 * UP + 0.3 * FWD; T2 = 0.212 * RIGHT + 0.212 * UP + 0.3 * FWD
    feet = specs_from_parts(["footL", "footR"], ["LeftFoot", "RightFoot"], -1)
    cases = [("B1 hips loc; hand T1", "RightHandTip", [dict(joint=B.n("Hips"), kind="loc")], lambda a: smooth_path(a, a + T1 * K, 40)),
             ("S1 hips both; hand T1", "RightHandTip", specs_from_parts(["hips"], ["Hips"], -1), lambda a: smooth_path(a, a + T1 * K, 40)),
             ("S6 nothing; hand T2", "RightHandTip", [], lambda a: smooth_path(a, a + T2 * K, 40)),
             ("B4 toe balls loc; hips up80 fwd100", "Hips", [dict(joint=B.n("LeftToeBase"), kind="loc"), dict(joint=B.n("RightToeBase"), kind="loc")], lambda a: smooth_path(a, a + (0.08 * UP + 0.10 * FWD) * K, 40)),
             ("feet pinned; hand line out and back (slow, 240+240)", "RightHandTip", feet, lambda a: lin_path([a, a + T1 * K, a], 240)),
             ("feet pinned; hand past reach 0.95 m and back", "RightHandTip", feet, lambda a: lin_path([a, a + (0.9 * FWD + 0.3 * UP) * K, a], 200))]
    for lab, dname, pins, pathf in cases:
        for sol in ("puppet", "old"):
            reset(); p = R.read_pose()[0]; dj = B.j(dname); a = p.P[dj].copy(); path = pathf(a)
            sess = pp.DragSession(R, SOL[sol], MODE, pinned=[]).press(p.copy(), dj, pin_specs=pins, authored=False)
            lag_m = []; lag_j = []; gap = []; pin_rig = []; pin_sol = []; ms = []; wr = []; up = []; rounds = []
            for k, t in enumerate(path):
                t0 = time.perf_counter(); sess.move(np.asarray(t)); t1 = time.perf_counter(); w, u = sess.write_step(); t2 = time.perf_counter()
                ms.append((t2 - t0) * 1e3); wr.append(w * 1e3); up.append(u * 1e3); rounds.append(sess.rounds[-1] if getattr(sess, "rounds", None) else 1)
                Xa = mesh_world(); Pa = R.joint_world()[0]; Ps = sess.pose.P
                pin_rig.append(max([float(np.linalg.norm(pin_pt(Pa, pn) - pn[1]) / K * 1e3) for pn in sess.pins], default=0.0))
                pin_sol.append(max([float(np.linalg.norm(pin_pt(Ps, pn) - pn[1]) / K * 1e3) for pn in sess.pins], default=0.0))
                gap.append(float(np.linalg.norm(Pa - Ps, axis=1).max() / K * 1e3))
                if k % int(OPT.get("every", "1")) == 0:
                    for _ in range(6): R.step(sess.pose, sess.items, sess.corr)
                    Xb = mesh_world(); Pb = R.joint_world()[0]
                    lag_m.append(mmax(Xa, Xb)); lag_j.append(float(np.linalg.norm(Pa - Pb, axis=1).max() / K * 1e3))
            sess.release()
            f = lambda v: dict(median=round(float(np.median(v)), 3), p95=round(float(np.percentile(v, 95)), 3), max=round(float(np.max(v)), 3))
            rows.append(dict(case=lab, solver=sol, moves=len(path), mesh_lag_mm=f(lag_m), joint_lag_mm=f(lag_j), rig_vs_solver_mm=f(gap), pin_err_rig_mm=f(pin_rig), pin_err_solver_mm=f(pin_sol),
                             step_ms=f(ms), write_ms=f(wr), update_ms=f(up), rounds=dict(median=float(np.median(rounds)), max=int(np.max(rounds)))))
            log("LAG", json.dumps(rows[-1]))
    RES["lag"] = rows


def t_units():
    """F11: drag through the world-unit API (DragSession.step with a scene position) at this object scale: where does the dragged joint end, in scene units against the target, and do the
    world positions of the puppet joints (R.to_world) agree with the evaluated bones. Run with objscale=0.01 / 1 / 100."""
    rows = []; Hw = R.height / K
    for sol in ("puppet", "old"):
        for dname, off in [("RightHandTip", 0.15 * FWD + 0.1 * UP), ("Hips", -0.08 * UP)]:
            reset(); p = R.read_pose()[0]; dj = B.j(dname); ob = R.ob; Mw = np.array(ob.matrix_world)
            # independent world position of every puppet joint from the evaluated bones
            def world_joints():
                out = np.zeros((S.N, 3))
                for i in range(S.N):
                    pbn = R.pb[R.rorg[i]]; h = np.array(pbn.head if R.ends[i] == "head" else pbn.tail); out[i] = Mw[:3, :3] @ h + Mw[:3, 3]
                return out
            legacy = not hasattr(R, "to_world")                       # v5: no conversion; a UI passes the scene position as it is (what drag_op.py of v5 did)
            Wj = world_joints(); agree = float(np.abs(Wj - R.to_world(R.joint_world()[0])).max() / Hw) if not legacy else float(np.abs(Wj - R.joint_world()[0]).max() / Hw)
            a_w = Wj[dj].copy(); tgt_w = a_w + off * (Hw / 1.75)       # the offset scaled with the character (a 1.75 character: 150 mm), in scene units
            sess = pp.DragSession(R, SOL[sol], MODE, pinned=[]).press(p.copy(), dj, authored=False)
            for t in np.linspace(0, 1, 31)[1:]:
                tw_ = a_w + (tgt_w - a_w) * (t * t * (3 - 2 * t))
                if legacy: sess.move(tw_); sess.write_step()
                else: sess.step(tw_)
            sess.release(); Wn = world_joints()
            rows.append(dict(solver=sol, dragged=dname, objscale=SCALE, K=K, height_world=Hw, joint_world_agree_rel_height=agree, miss_world_rel_height=float(np.linalg.norm(Wn[dj] - tgt_w) / Hw),
                             miss_mm_at_1p75_height=float(np.linalg.norm(Wn[dj] - tgt_w) / Hw * 1750), moved_rel_height=float(np.linalg.norm(Wn[dj] - Wj[dj]) / Hw),
                             target_rel_height=float(np.linalg.norm(tgt_w - a_w) / Hw)))
            log("UNITS", json.dumps(rows[-1]))
    RES["units"] = rows


def t_n10():
    """N9/N10: nothing pinned; the hips (or the chest) dragged; where do the free parts go? movement of the hand tips, feet, head against the dragged joint (mm), after release."""
    rows = []
    cases = [("hips down 300", "Hips", -0.30 * UP), ("hips fwd 200", "Hips", 0.20 * FWD), ("hips up 100 right 100", "Hips", 0.10 * UP + 0.10 * RIGHT), ("chest down 100", "Spine2", -0.10 * UP),
             ("chest fwd 150", "Spine2", 0.15 * FWD), ("R hand up300 fwd300 (limb drag, nothing pinned)", "RightHandTip", 0.3 * UP + 0.3 * FWD), ("L foot kick fwd300 up300", "LeftFoot", 0.3 * FWD + 0.3 * UP)]
    for lab, dname, off in cases:
        for sol in ("puppet", "old"):
            reset(); p = R.read_pose()[0]; dj = B.j(dname); a = p.P[dj].copy(); X0 = mesh_world()
            r = drag(sol, dname, smooth_path(a, a + off * K, 40), capture="n10_%s_%s" % (lab.split()[0] + lab.split()[1], sol) if lab in ("hips down 300",) else None)
            mv = named_moves(r, ["Hips", "Spine2", "Neck", "HeadTop", "RightArm", "LeftArm", "RightHandTip", "LeftHandTip", "RightFoot", "LeftFoot", "RightToeTip", "LeftToeTip"])
            hm = float(np.linalg.norm(r["_P1"][dj] - r["_P0"][dj]) / K * 1e3)
            rows.append(dict(case=lab, solver=sol, dragged=dname, dragged_moved_mm=round(hm, 1), miss_mm=round(r["miss_mm"], 2), moved_mm=mv, max_jump_mm=round(r["max_jump_mm"], 1), mesh_vs_start_mm=round(r["mesh_vs_start_mm"], 1)))
            log("N10", json.dumps(rows[-1]))
    RES["n10"] = rows


def t_pics51():
    """captures for the picture sheets: out-and-back (before the release), through the reach limit (five consecutive moves around the largest jump), Rigify during the drag"""
    feet = specs_from_parts(["footL", "footR"], ["LeftFoot", "RightFoot"], -1)
    for sol in ("puppet", "old"):
        # (1) out and back, hand, nothing pinned: at the far point and back at the start, before the release
        reset(); p = R.read_pose()[0]; dj = B.j("RightHandTip"); a = p.P[dj].copy(); X0 = mesh_world(); P0 = R.joint_world()[0]
        path = smooth_path(a, a + (0.3 * UP + 0.3 * FWD) * K, 60) + smooth_path(a + (0.3 * UP + 0.3 * FWD) * K, a, 60)
        r = drag(sol, "RightHandTip", path, release=False, mesh_moves=False)
        CAPS["oab_%s" % sol] = dict(X0=X0, X1=r["_Xlast"], P0=P0 / K, P1=r["_Plist"][-1] / K, target=a / K, dj=dj, pins=[])
        R.restore(R.snapshot([it[0] for it in R.plan(MODE)])) if False else None
        r["_sess"].release()
        # (2) the reach limit, nothing pinned, hand out forward in 2.5 mm steps: five consecutive moves around the biggest jump of the slow line; ghost = move k-2, solid = move k+2
        reset(); p = R.read_pose()[0]; a = p.P[dj].copy(); X0 = mesh_world()
        n = int(0.9 / 0.0025); path = lin_path([a, a + (0.9 * FWD + 0.3 * UP) * K], n)
        sess = pp.DragSession(R, SOL[sol], MODE, pinned=[]).press(p.copy(), dj, authored=False); Xs = []; Ps = []; jm = []; prevP = R.joint_world()[0]
        for k, t in enumerate(path):
            sess.move(np.asarray(t)); sess.write_step(); P = R.joint_world()[0]; d = np.linalg.norm(P - prevP, axis=1); d[dj] = 0; jm.append(float(d.max() / K * 1e3)); prevP = P
            Xs.append(None)
        kmax = int(np.argmax(jm)); sess.release()
        # run again to capture the meshes around kmax
        reset(); sess = pp.DragSession(R, SOL[sol], MODE, pinned=[]).press(R.read_pose()[0], dj, authored=False); cap = {}
        for k, t in enumerate(path):
            sess.move(np.asarray(t)); sess.write_step()
            if kmax - 3 <= k <= kmax + 3 and (k - kmax) in (-3, -1, 0, 1, 3): cap[k - kmax] = (mesh_world(), R.joint_world()[0] / K)
            if k > kmax + 3: break
        sess.release()
        for off_, nm in [(-3, "a"), (3, "b")]:
            CAPS["reach_%s_%s" % (sol, nm)] = dict(X0=cap[-3][0], X1=cap[off_][0], P0=cap[-3][1], P1=cap[off_][1], target=np.asarray(path[kmax]) / K, dj=dj, pins=[])
        CAPS["reach_%s_jump" % sol] = dict(X0=cap[-1][0], X1=cap[0][0], P0=cap[-1][1], P1=cap[0][1], target=np.asarray(path[kmax]) / K, dj=dj, pins=[], note="move %d to %d: largest joint jump %.1f mm, mouse step 2.5 mm" % (kmax - 1, kmax, jm[kmax]))
        log("REACH", sol, "kmax", kmax, "jump", jm[kmax])
        # (3) during the drag: what the window shows after the move's write vs the pose the same move settles in (6 more rounds)
        lab, dname, pins, off, kpic = ("B4", "Hips", [dict(joint=B.n("LeftToeBase"), kind="loc"), dict(joint=B.n("RightToeBase"), kind="loc")], 0.08 * UP + 0.10 * FWD, 21)
        reset(); p = R.read_pose()[0]; dj2 = B.j(dname); a2 = p.P[dj2].copy(); path = smooth_path(a2, a2 + off * K, 40)
        sess = pp.DragSession(R, SOL[sol], MODE, pinned=[]).press(p.copy(), dj2, pin_specs=pins, authored=False)
        for k, t in enumerate(path):
            sess.move(np.asarray(t)); sess.write_step()
            if k == kpic:
                X1 = mesh_world(); P1 = R.joint_world()[0]
                for _ in range(6): R.step(sess.pose, sess.items, sess.corr)
                X0b = mesh_world(); P0b = R.joint_world()[0]
                CAPS["lag_%s" % sol] = dict(X0=X0b, X1=X1, P0=P0b / K, P1=P1 / K, target=np.asarray(t) / K, dj=dj2, pins=[int(pn[0]) for pn in sess.pins], note="solid = what the window shows after the move's write; ghost = the same move settled; worst %.0f mm" % mmax(X1, X0b))
                log("LAGPIC", sol, mmax(X1, X0b))
        sess.release()



def t_pinpose():
    """F4: (a) a pin placed between drags holds the joint where it stands (a posed start): hips pinned by location and rotation, hand pulled; hips displacement and turn. (b) a pin switched on in the middle of a
    drag: how far the joint moves after the switch (mm), and the largest one-move jump at the switch; switched off: the largest jump."""
    rows = []
    T2 = 0.212 * RIGHT + 0.212 * UP + 0.3 * FWD
    for sol in ("puppet", "old"):
        # (a) posed start made with the old solver
        reset(); p = R.read_pose()[0]; j = B.j("Hips")
        drag("old", "Hips", smooth_path(p.P[j], p.P[j] - 0.10 * UP * K + 0.05 * FWD * K, 20), pins=specs_from_parts(["footL", "footR"], ["LeftFoot", "RightFoot"], j), per_move=False)
        p = R.read_pose()[0]; P0, D0 = R.joint_world(); dj = B.j("RightHandTip"); a = p.P[dj].copy()
        r = drag(sol, "RightHandTip", smooth_path(a, a + 0.25 * (UP + FWD) * K, 30), pins=[dict(joint=B.n("Hips"), kind="both")])
        hm = float(np.linalg.norm(r["_P1"][j] - P0[j]) / K * 1e3); hr = float(rot_angle_deg(r["_D1"][j], D0[j]))
        rows.append(dict(test="a: pin between drags on a posed start, hips both", solver=sol, hips_moved_mm=round(hm, 3), hips_turned_deg=round(hr, 3), hips_height_mm=round(float((P0[j] - 0) @ UP / K * 1e3), 1)))
        log("PINPOSE", json.dumps(rows[-1]))
        # (b) switched on at move 20, switched off at move 20
        for lab, start_pins, ev in [("b: hips PIN loc switched ON at move 20", [], lambda s_: s_.set_pin(B.n("Hips"), "loc")), ("c: hips PIN loc switched OFF at move 20", [dict(joint=B.n("Hips"), kind="loc")], lambda s_: s_.clear_pin(B.n("Hips")))]:
            reset(); p = R.read_pose()[0]; dj = B.j("RightHandTip"); a = p.P[dj].copy(); path = smooth_path(a, a + T2 * K, 40); j = B.j("Hips")
            r = drag(sol, "RightHandTip", path, pins=start_pins, events={20: ev})
            Pl = r["_Plist"]; after = [float(np.linalg.norm(Pl[k][j] - Pl[19][j]) / K * 1e3) for k in range(20, 40)]
            rows.append(dict(test=lab, solver=sol, jump_at_switch_mm=round(r["series"]["jump_mm"][20], 2), jump_at_switch_deg=round(r["series"]["jump_deg"][20], 2), mouse_step_mm=round(r["series"]["mouse_mm"][20], 2),
                             hips_move_after_switch_max_mm=round(max(after), 2), hips_move_between_19_and_20_mm=round(after[0], 2), largest_jump_before_switch_mm=round(max(r["series"]["jump_mm"][10:20]), 2)))
            log("PINPOSE", json.dumps(rows[-1]))
    RES["pinpose"] = rows


T = dict(pics=t_pics, diag=t_diag,harm=t_harm,split=t_split, pins=t_pins, smooth=t_smooth, scale=t_scale, keyed=t_keyed)
T.update(lag=t_lag, units=t_units, n10=t_n10, pics51=t_pics51, pinpose=t_pinpose)
for t in TESTS:
    t0 = time.time()
    try: T[t]()
    except Exception as e:
        import traceback; traceback.print_exc(); RES.setdefault("errors", []).append("%s: %r" % (t, e))
    RES.setdefault("seconds", {})[t] = time.time() - t0
tagname = OPT.get("tag", "_".join(TESTS))
json.dump(RES, open(os.path.join(OUT, "rvp_%s_%s.json" % (KIND, tagname)), "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else (int(o) if isinstance(o, np.integer) else str(o)))
if CAPS:
    arr = {}
    for key, c in CAPS.items():
        for f_ in ("X0", "X1", "P0", "P1", "target"): arr["%s|%s" % (key, f_)] = np.asarray(c[f_], np.float32)
    arr["FACES"] = FACES; arr["parent"] = S.parent; arr["names"] = np.array(S.names)
    np.savez_compressed(os.path.join(OUT, "caps_%s_%s.npz" % (KIND, tagname)), **arr)
    json.dump({k: dict(dj=int(c["dj"]), pins=c.get("pins", []), note=c.get("note")) for k, c in CAPS.items()}, open(os.path.join(OUT, "caps_%s_%s.json" % (KIND, tagname)), "w"))
log("DONE")
