"""Tube round harness (own code). Imports the frozen v5.3 kit (read only) and plain5.auto_map. The drag machinery (window event clock, hand-like mouse paths, per-frame measuring on the
evaluated rig, exact replay) is copied from v5_3/review/scripts/rvw.py and made generic (no biped joint names): joints are given by name or role (root / mid / tip).
Use:  import tl; tl.init(opts) inside a bforartists -b process that has a blend open.   Every function logs through print(flush)."""
import sys, os, json, math, time, bisect
CODE = os.environ.get("PUPPET_CODE", (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_3/code")).replace("\\", "/")
V = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/review/")
for p_ in (V + "scripts", CODE + "/solver", CODE):
    if p_ not in sys.path: sys.path.insert(0, p_)
import bpy
import numpy as np
import puppet as pp
import plain5
import solve_puppet as SP
from skel_gen import rot_angle_deg

EV_MS, TICK_MS, QUIET_MS, COAL_MS = 16.7, 8.0, 30.0, 4.0
G = {}          # globals of the session: R, S, K, MM, SOLV, map, ...


def log(*a): print(*a, flush=True)


def jd(path, obj):
    def conv(o):
        if isinstance(o, np.floating): return float(o)
        if isinstance(o, np.integer): return int(o)
        if isinstance(o, np.ndarray): return o.tolist()
        if isinstance(o, np.bool_): return bool(o)
        return str(o)
    json.dump(obj, open(path, "w"), indent=1, default=conv)


def unit(v): v = np.asarray(v, float); return v / np.linalg.norm(v)


# ------------------------------------------------------------------------------------------------ the automatic map (plain5.auto_map + frame choice for chains that do not stand up)
def auto_map2(arm, mesh_names, subject, frame="auto"):
    """plain5.auto_map unchanged, then ONE addition (VAR): the frame. The kit takes the character height as the extent of the joints along `up` (puppet.py:318) and divides by it
    (solve_puppet.py:866 pin_tol = 0.00054 x height). A chain that lies flat has height 0: ZeroDivisionError at the first press (probe0, T12 with up = +Z). So: up = +Z if the joints
    extend at least half of their bounding-box diagonal along Z, else up = the direction root -> farthest joint."""
    m = plain5.auto_map(arm, mesh_names, subject)
    Mw = np.array(arm.matrix_world)
    pts = []
    for n, e in m["joints"].items():
        b = arm.data.bones[e["bone"]]; h = np.array(b.head_local if e["end"] == "head" else b.tail_local); pts.append(Mw[:3, :3] @ h + Mw[:3, 3])
    pts = np.array(pts); ext = np.ptp(pts, axis=0); diag = float(np.linalg.norm(ext))
    info = dict(ext_z=float(ext[2]), diag=diag, rule="up=+Z")
    if frame == "z" or (frame == "auto" and ext[2] >= 0.5 * diag):
        m["frame"] = dict(up=[0, 0, 1.0], forward=[0, -1.0, 0])
    else:
        root = pts[list(m["joints"]).index(m["size"]["root"])]
        far = pts[int(np.argmax(np.linalg.norm(pts - root, axis=1)))]; a = unit(far - root)
        h = np.array([0, -1.0, 0]); h = h - (h @ a) * a
        if np.linalg.norm(h) < 0.3: h = np.array([1.0, 0, 0]); h = h - (h @ a) * a
        m["frame"] = dict(up=a.tolist(), forward=unit(h).tolist()); info["rule"] = "up=chain axis root->farthest joint"
    m["_frame_info"] = info
    return m


def make_map(subject, frame="auto", extra=None):
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
    m = auto_map2(arm, meshes, subject, frame)
    if extra:
        for k, v in extra.items():
            if k == "solver": m.setdefault("solver", {}).update(v)
            else: m[k] = v
    return m


# ------------------------------------------------------------------------------------------------ session
def init(subject, opts=None, map_override=None, map_extra=None, solver_kw=None, preset="puppet", map_file=None, tmp=None):
    opts = opts or {}
    tmp = tmp or os.environ.get("TEMP", V + "tmp")
    G.clear(); G["opts"] = opts; G["subject"] = subject
    if map_file: m = json.load(open(map_file))
    else: m = map_override or make_map(subject, opts.get("frame", "auto"), map_extra)
    mp = os.path.join(tmp, "map_%s_%d.json" % (subject, os.getpid())); jd(mp, m)
    R = pp.Rig(mp, tmp); S = R.S
    G.update(R=R, S=S, K=R.K, MM=R.K * 1e-3, map=m, map_path=mp)
    G["solver_kw"] = solver_kw or {}; G["preset"] = preset
    G["SOLV"] = R.make_solver(preset, **(solver_kw or {})) if preset in ("puppet", "press_e+") else R.make_solver(preset)
    G["PAR"] = np.array(S.parent); G["NOT_END"] = np.array([not S.is_end[i] for i in range(S.N)])
    G["LO"] = np.asarray(S.lo, float); G["HI"] = np.asarray(S.hi, float)
    G["MODE"] = "fk"; G["mesh_objs"] = [bpy.data.objects[n] for n in m["meshes"]]
    G["REST_P"] = R.joint_world()[0].copy(); G["REST_D"] = R.joint_world()[1].copy()
    PAR = G["PAR"]; G["SEG0"] = np.array([np.linalg.norm(G["REST_P"][j] - G["REST_P"][PAR[j]]) if PAR[j] >= 0 else 0.0 for j in range(S.N)])
    kids = {i: [k for k in range(S.N) if PAR[k] == i] for i in range(S.N)}; G["kids"] = kids
    G["FACES"] = None
    # roles
    tips = [i for i in range(S.N) if S.is_end[i]]; G["tips"] = tips
    G["root"] = 0
    G["sub"] = {}                                   # subtree of each joint (descendants including itself)
    for i in range(S.N): G["sub"][i] = [k for k in range(S.N) if k == i or S.anc[k, i]]
    G["path"] = lambda j: [k for k in range(S.N) if k == j or S.anc[j, k]]      # ancestors including j
    return G


def J(name): return G["S"].idx[name] if isinstance(name, str) else int(name)
def jn(i): return G["S"].names[int(i)]
def MM(): return G["MM"]


def reset():
    R = G["R"]; R.clear_animation(); R.reset_pose(G["MODE"]); R.vl.update()


def mesh_world():
    dg = bpy.context.evaluated_depsgraph_get(); out = []; tris = []; off = 0
    for ob in G["mesh_objs"]:
        ev = ob.evaluated_get(dg); me = ev.data; n = len(me.vertices); a = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", a)
        Mo = np.array(ob.matrix_world); out.append(a.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3])
        if G["FACES"] is None:
            me.calc_loop_triangles(); tris.append(np.array([t.vertices[:] for t in me.loop_triangles], int) + off)
        off += n
    if G["FACES"] is None: G["FACES"] = np.concatenate(tris)
    return np.concatenate(out)


def pos():  return G["R"].joint_world()[0]
def jmm(P1, P0): return float((np.linalg.norm(P1 - P0, axis=1) / G["MM"]).max())
def pct(v, q): v = np.asarray(v, float); return float(np.percentile(v, q)) if v.size else 0.0
def dist(v):
    v = np.asarray(v, float)
    return dict(median=round(pct(v, 50), 3), p95=round(pct(v, 95), 3), max=round(float(v.max()) if v.size else 0.0, 3), n=int(v.size))


# ------------------------------------------------------------------------------------------------ measures of the chain: bend, twist
def bend_twist(P=None, D=None):
    """per non-tip joint: bend (deg, the part of the joint's rotation from rest that is NOT about its own bone axis) and twist (deg, about the bone axis), from the rig (read_pose).
    Also the roll of every bone against a parallel-transported frame (rotation minimizing) minus the rest roll: `roll`, in deg, and its cumulative value along the chain."""
    R = G["R"]; S = G["S"]
    pose = R.read_pose(clamp=False)[0]; rv = np.asarray(pose.rv, float)
    loc = rv          # the rotation vector is already in the joint's rest frame (L = Q exp(r) Q^T; y along the bone)
    bend = np.degrees(np.sqrt(loc[:, 0] ** 2 + loc[:, 2] ** 2)); tw = np.degrees(loc[:, 1])
    bend[~G["NOT_END"]] = 0; tw[~G["NOT_END"]] = 0
    return bend, tw, rv


def roll_profile(D):
    """roll of every bone about its axis against the parallel-transport frame from the root bone, minus the same at rest. Returns degrees per joint (tips 0)"""
    S = G["S"]; Q = S.Q; out = np.zeros(S.N)

    def one(Dm):
        x = [None] * S.N; t = [None] * S.N; xt = [None] * S.N; r = np.zeros(S.N)
        for i in range(S.N):
            if S.is_end[i]: continue
            xi = Dm[i] @ Q[i][:, 0]; ti = Dm[i] @ Q[i][:, 1]; x[i] = xi; t[i] = ti
            p = int(S.parent[i])
            while p >= 0 and S.is_end[p]: p = int(S.parent[p])
            if p < 0: xt[i] = xi; r[i] = 0.0; continue
            # minimal rotation taking t[p] to ti, applied to the transported x of the parent
            a = t[p]; b = ti; v = np.cross(a, b); c = float(a @ b); s = np.linalg.norm(v)
            if s < 1e-12: Rm = np.eye(3) if c > 0 else -np.eye(3)
            else:
                K_ = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); Rm = np.eye(3) + K_ + K_ @ K_ * ((1 - c) / (s * s))
            xp = Rm @ xt[p]; xt[i] = xp
            ang = math.atan2(float(np.cross(xp, xi) @ ti), float(xp @ xi)); r[i] = math.degrees(ang)
        return r
    return one(D)


def twist_report(D, D0=None):
    D0 = G["REST_D"] if D0 is None else D0
    r = roll_profile(D) - roll_profile(D0)
    r = (r + 180) % 360 - 180
    ne = G["NOT_END"]; per = np.diff(np.concatenate([[0.0], r[ne]]))
    return dict(roll_deg=np.round(r, 2).tolist(), per_bone_max=round(float(np.abs(per).max()), 3) if per.size else 0.0, tip_roll=round(float(r[ne][-1]), 3) if ne.any() else 0.0)


def bend_report(bend):
    ne = G["NOT_END"]; b = bend[ne]; tot = float(b.sum())
    return dict(per_joint=np.round(bend, 2).tolist(), total=round(tot, 2), max=round(float(b.max()), 2), max_share=round(float(b.max() / max(tot, 1e-9)), 3),
                cv=round(float(b.std() / max(b.mean(), 1e-9)), 3))


# ------------------------------------------------------------------------------------------------ hand-like mouse paths (copied from rvw.py)
def minjerk(n):
    t = np.linspace(0, 1, n + 1)[1:]; return 10 * t ** 3 - 15 * t ** 4 + 6 * t ** 5


UPV = None
def perp_basis(d):
    d = unit(d); a = G["R"].up if abs(d @ G["R"].up) < 0.9 else G["R"].fwd
    e1 = unit(np.cross(d, a)); e2 = np.cross(d, e1); return e1, e2


def segment(a, b, rng, vpk, noise_mm, bulge=0.0):
    MM = G["MM"]; a = np.asarray(a, float); b = np.asarray(b, float); D = float(np.linalg.norm(b - a)) / MM
    if D < 1e-6: return []
    n = max(2, int(math.ceil(1.875 * D / vpk)))
    s = minjerk(n); e1, e2 = perp_basis(b - a)
    c = (a + b) / 2 + bulge * D * MM * e1
    pts = ((1 - s) ** 2)[:, None] * a + (2 * s * (1 - s))[:, None] * c + (s ** 2)[:, None] * b
    w = np.cumsum(rng.normal(size=(n, 2)), 0); w -= np.linspace(0, 1, n)[:, None] * w[-1]; w /= max(np.abs(w).max(), 1e-9)
    env = np.sin(np.pi * s)[:, None]; pts = pts + env * noise_mm * MM * (w[:, :1] * e1 + w[:, 1:] * e2)
    pts += rng.normal(size=pts.shape) * 0.25 * MM * env
    pts[-1] = b
    return [p.copy() for p in pts]


def hand_events(a, waypoints, rng, bulge=0.0, jump_p=0.35, overshoot=True, hold_ms=300, vscale=1.0):
    MM = G["MM"]; ev = []; cur = np.asarray(a, float)
    for wi, b in enumerate(waypoints):
        b = np.asarray(b, float); D = float(np.linalg.norm(b - cur)) / MM; last = wi == len(waypoints) - 1; vpk = rng.uniform(8.0, 15.0) * vscale
        if D < 1.0: continue
        dirv = unit(b - cur)
        if last and overshoot:
            o = float(np.clip(rng.uniform(0.05, 0.12) * D, 6.0, 40.0)); e1, e2 = perp_basis(dirv)
            bo = b + (o * dirv + 0.3 * o * (rng.uniform(-1, 1) * e1 + rng.uniform(-1, 1) * e2)) * MM
            main = segment(cur, bo, rng, vpk, rng.uniform(0.8, 2.0), bulge)
            ev += [("mv", p, "main") for p in main] + [("pause", 120)]
            corr = segment(bo, b + rng.normal(size=3) * 0.6 * MM, rng, rng.uniform(2.0, 4.0), 0.3)
            ev += [("mv", p, "correct") for p in corr] + [("mv", b.copy(), "correct")] + [("pause", hold_ms)]
        else:
            ev += [("mv", p, "main") for p in segment(cur, b, rng, vpk, rng.uniform(0.8, 2.0), bulge)]
        cur = b
    if rng.random() < jump_p:
        idx = [k for k, e in enumerate(ev) if e[0] == "mv" and e[2] == "main"]
        if len(idx) > 12:
            k0 = idx[int(rng.uniform(0.15, 0.6) * len(idx))]; Jm = rng.uniform(60.0, 150.0); p0 = ev[k0][1]; k1 = k0 + 1
            while k1 < len(ev) and ev[k1][0] == "mv" and ev[k1][2] == "main" and float(np.linalg.norm(ev[k1][1] - p0)) / MM < Jm: k1 += 1
            if k1 < len(ev) and ev[k1][0] == "mv" and ev[k1][2] == "main" and k1 - k0 > 1:
                ev = ev[:k0 + 1] + [("mv", ev[k1][1], "jump")] + ev[k1 + 1:]
    return ev


def smooth(a, b, n):
    t = np.linspace(0, 1, n + 1)[1:]; s = t * t * (3 - 2 * t); a = np.asarray(a, float); b = np.asarray(b, float)
    return [a + x * (b - a) for x in s]


def evs(pts, pause_ms=600, lab="main"): return [("mv", np.asarray(x, float), lab) for x in pts] + ([("pause", pause_ms)] if pause_ms else [])


# ------------------------------------------------------------------------------------------------ one drag, as the window runs it (copied from rvw.run_drag, generic)
def limit_violation_deg(pose):
    rv = np.asarray(pose.rv, float); v = np.maximum(rv - G["HI"], G["LO"] - rv); return float(np.degrees(max(0.0, v.max())))


def stretch_mm(P):
    PAR = G["PAR"]; S = G["S"]
    L = np.array([np.linalg.norm(P[j] - P[PAR[j]]) if PAR[j] >= 0 else 0.0 for j in range(S.N)])
    return float((np.abs(L - G["SEG0"]) / G["MM"]).max())


def pin_pt(P, pn): return P[pn[0]] if len(pn) < 3 or pn[2] is None else P[pn[0]] + pn[2][1] * (P[pn[2][0]] - P[pn[0]])


def pins_of(spec):
    """spec: list of (joint name or index, kind) -> pin_specs"""
    return [dict(joint=jn(J(j)), kind=k) for j, k in spec]


def run_drag(dj, events, pins=(), locks=(), mid=None, exact=True, cap_ms=250.0, action_at_release=None, still_after=None, solver=None):
    """events: ("mv", point, label) / ("pause", ms). mid: {event index (of `events`): fn(sess)}. action_at_release: None | "cancel". Returns a record with per-frame arrays and summary numbers."""
    R = G["R"]; S = G["S"]; MM = G["MM"]; SOLV = solver or G["SOLV"]; MODE = G["MODE"]; PAR = G["PAR"]; NOT_END = G["NOT_END"]
    HAS_SETTLE = hasattr(pp.DragSession, "settle"); HAS_POLISH = hasattr(pp.DragSession, "polish")
    dj = J(dj)
    pose = R.read_pose()[0]; P0, D0 = R.joint_world(); pose_press = pose.copy()
    snap = R.snapshot([it[0] for it in R.plan(MODE)]) if action_at_release == "cancel" else None
    Xs = mesh_world() if action_at_release == "cancel" else None
    sess = pp.DragSession(R, SOLV, MODE, pinned=[]).press(pose.copy(), dj, pin_specs=list(pins), locks=list(locks), authored=False)
    tl = []; t = 0.0
    for k, e in enumerate(events):
        if e[0] == "mv": tl.append((t, k, np.asarray(e[1], float), e[2])); t += EV_MS
        elif e[0] == "pause": t += float(e[1])
    t_release = t; ev_t = [x[0] for x in tl]
    fr = dict(kind=[], t0=[], t1=[], tk=[], mouse=[], jump=[], jumpj=[], deg=[], degj=[], djmove=[], miss=[], live=[], slip=[], slip_deg=[], ms=[], pending=[], tight=[], lim=[], stretch=[], Psol=[], toggled=[], rig_gap=[])
    st = dict(clock=0.0, last_end=-1e9, last_start=-1e9, last_mouse=-1e9, mpend=False, latest=None, latest_k=-1, solved_k=-1, prev_t=pose.P[dj].copy(), tog=False)
    Pprev, Dprev = [P0], [D0]
    rotpins = lambda: list(sess.extra.get("pin_rot", []))
    rot0 = {j: D0[j].copy() for j in range(S.N)}

    def record(kind, ms, t0c):
        P, D = R.joint_world()
        d = np.linalg.norm(P - Pprev[0], axis=1) / MM; dm = float(d[dj]); d[dj] = 0.0
        ang = np.array([rot_angle_deg(D[i], Dprev[0][i]) if NOT_END[i] else 0.0 for i in range(S.N)])
        tgt = st["latest"]
        k_live = bisect.bisect_right(ev_t, st["clock"]) - 1; live = tl[k_live][2] if k_live >= 0 else tgt
        fr["kind"].append(kind); fr["t0"].append(t0c); fr["t1"].append(st["clock"]); fr["tk"].append(st["solved_k"])
        fr["mouse"].append(float(np.linalg.norm(tgt - st["prev_t"]) / MM) if kind == "step" else 0.0)
        fr["jump"].append(float(d.max())); fr["jumpj"].append(S.names[int(np.argmax(d))]); fr["deg"].append(float(ang.max())); fr["degj"].append(S.names[int(np.argmax(ang))]); fr["djmove"].append(dm)
        fr["miss"].append(float(np.linalg.norm(P[dj] - tgt) / MM)); fr["live"].append(float(np.linalg.norm(P[dj] - live) / MM)); fr["ms"].append(ms)
        fr["pending"].append(bool(getattr(sess, "pending", False))); fr["tight"].append(bool(getattr(sess, "is_tight", True)))
        fr["slip"].append(max([float(np.linalg.norm(pin_pt(P, pn) - pn[1]) / MM) for pn in sess.pins], default=0.0))
        fr["slip_deg"].append(max([float(rot_angle_deg(D[j], rot0[j])) for j in rotpins()], default=0.0))
        fr["lim"].append(limit_violation_deg(sess.pose)); fr["stretch"].append(stretch_mm(P)); fr["Psol"].append(np.asarray(sess.pose.P, float).copy()); fr["toggled"].append(st["tog"]); st["tog"] = False
        fr["rig_gap"].append(float(np.linalg.norm(P - np.asarray(sess.pose.P, float), axis=1).max() / MM))
        if kind == "step": st["prev_t"] = tgt.copy()
        Pprev[0], Dprev[0] = P, D

    def call(kind):
        t0c = st["clock"]; t0 = time.perf_counter()
        if kind == "step": sess.step(R.to_world(st["latest"]))
        elif kind == "settle": sess.settle()
        else: sess.polish()
        ms = (time.perf_counter() - t0) * 1e3
        st["clock"] += ms; st["last_start"] = t0c; st["last_end"] = st["clock"]
        if kind == "step": st["last_mouse"] = t0c; st["solved_k"] = st["latest_k"]; st["mpend"] = False
        record(kind, ms, t0c)

    i = 0; n = len(tl); next_tick = TICK_MS
    while True:
        te = tl[i][0] if i < n else None
        if te is not None and te <= next_tick:
            st["clock"] = max(st["clock"], te)
            if mid and tl[i][1] in mid:
                mid[tl[i][1]](sess); st["tog"] = True; rot0.update({j: R.joint_world()[1][j].copy() for j in rotpins() if j not in rot0})
            st["latest"] = tl[i][2]; st["latest_k"] = i; st["mpend"] = True; i += 1
            if st["clock"] - st["last_end"] > COAL_MS: call("step")
        else:
            if te is None and next_tick > t_release: break
            st["clock"] = max(st["clock"], next_tick); next_tick = st["clock"] + TICK_MS
            if st["mpend"]: call("step")
            elif st["clock"] - st["last_start"] >= QUIET_MS:
                if HAS_SETTLE and sess.pending: call("settle")
                elif HAS_POLISH and not sess.is_tight and st["clock"] - st["last_mouse"] >= QUIET_MS: call("polish")
    st["clock"] = max(st["clock"], t_release)
    if still_after is not None: still_after(sess, fr)
    if st["mpend"] or st["solved_k"] != st["latest_k"]: call("step")
    Plast = R.joint_world()[0]; Psol_last = np.asarray(sess.pose.P, float).copy(); pend_at_release = bool(getattr(sess, "pending", False)); tight_at_release = bool(getattr(sess, "is_tight", True))
    if action_at_release == "cancel":
        R.restore(snap); R.clear_base(); P1 = R.joint_world()[0]
        return dict(frames=fr, cancel_mesh_mm=float(np.linalg.norm(mesh_world() - Xs, axis=1).max() * 1e3), P1=P1, P0=P0, dj=dj, sess=sess, tl=tl, t_release=t_release)
    t0 = time.perf_counter()
    rel = sess.release(max_ms=cap_ms) if HAS_POLISH and cap_ms is not None else sess.release()
    rel_ms = (time.perf_counter() - t0) * 1e3
    P1, D1 = R.joint_world()
    slip_rel = max([float(np.linalg.norm(pin_pt(P1, pn) - pn[1]) / MM) for pn in sess.pins], default=0.0)
    rec = dict(dragged=jn(dj), frames=fr, P0=P0, P1=P1, Plast=Plast, D1=D1, D0=D0, tgt=st["latest"], dj=dj, release_ms=rel_ms, pending_at_release=pend_at_release, tight_at_release=tight_at_release,
               release_jump_mm=jmm(P1, Plast), release_jump_sol_mm=jmm(np.asarray(sess.pose.P, float), Psol_last), miss_release_mm=float(np.linalg.norm(P1[dj] - st["latest"]) / MM), slip_release_mm=slip_rel,
               release_info=(rel.get("release") if isinstance(rel, dict) else None), unfollowed=(rel.get("unfollowed") if isinstance(rel, dict) else None), sess=sess, tl=tl, t_release=t_release,
               Psol_rel=np.asarray(sess.pose.P, float).copy(), rounds=list(sess.rounds), gaps=list(sess.gaps), pin_specs=list(pins))
    if exact and getattr(SOLV, "uses_warm", False):
        s2 = pp.DragSession(R, SOLV, MODE, pinned=[]).press(pose_press.copy(), dj, pin_specs=list(pins), locks=list(locks), authored=False)
        ex = {}; tog_at = {}
        if mid:
            for k_ev, fn in mid.items(): tog_at[k_ev] = fn
        applied = set(); Pex_last = None
        for f in range(len(fr["kind"])):
            if fr["kind"][f] != "step": continue
            k = fr["tk"][f]
            for k_ev, fn in tog_at.items():
                ki = next((q for q in range(len(tl)) if tl[q][1] == k_ev), None)
                if ki is not None and ki <= k and k_ev not in applied: fn(s2); applied.add(k_ev)
            s2.move(tl[k][2]); ex[k] = np.asarray(s2.pose.P, float).copy(); Pex_last = ex[k]
        R.clear_base()
        dshow = []
        for f in range(len(fr["kind"])):
            k = fr["tk"][f]
            if k in ex: dd = np.linalg.norm(fr["Psol"][f] - ex[k], axis=1) / MM; dshow.append(float(dd.max()))
            else: dshow.append(float("nan"))
        fr["vs_exact"] = dshow
        rec["release_vs_exact_mm"] = jmm(rec["Psol_rel"], Pex_last) if Pex_last is not None else None
    return rec


def pops(fr):
    out = []
    for k in range(len(fr["kind"])):
        j = fr["jump"][k]; dg = fr["deg"][k]
        if fr["kind"][k] != "step":
            m = fr["djmove"][k]; bad = (j > max(5 * m, 3.0)) or (m <= 10 and dg > 4.0)
        else:
            m = fr["mouse"][k]; bad = (m <= 50 and j > max(5 * m, 3.0)) or (m <= 10 and dg > 4.0)
        if bad:
            inr = fr["miss"][k] < 10.0; lag = fr["pending"][k] or (fr["kind"][k] != "step")
            out.append(dict(f=k, kind=fr["kind"][k], mouse=round(m, 2), mm=round(j, 1), joint=fr["jumpj"][k], deg=round(dg, 1), deg_joint=fr["degj"][k], miss=round(fr["miss"][k], 1),
                            pending=fr["pending"][k], where=("in reach" if inr else ("lagging" if lag else "out of reach"))))
    return out


def lag_stats(rec):
    fr = rec["frames"]; tl = rec["tl"]; n = len(fr["kind"]); out = []; att = []
    done_k = []; run = -1
    for f in range(n):
        if not fr["pending"][f]: run = max(run, fr["tk"][f])
        done_k.append(run)
    for k in range(len(tl)):
        tk = tl[k][0]
        f = next((q for q in range(n) if done_k[q] >= k and fr["t1"][q] >= tk), None)
        out.append((fr["t1"][f] if f is not None else rec["t_release"] + rec["release_ms"]) - tk)
        f2 = next((q for q in range(n) if fr["tk"][q] >= k and fr["t1"][q] >= tk), None)
        att.append((fr["t1"][f2] if f2 is not None else rec["t_release"]) - tk)
    return np.array(out), np.array(att)


def still_periods(rec):
    fr = rec["frames"]; tl = rec["tl"]; out = []
    gaps = [(tl[k][0], tl[k + 1][0]) for k in range(len(tl) - 1) if tl[k + 1][0] - tl[k][0] >= 60.0] + [(tl[-1][0], rec["t_release"])]
    for a, b in gaps:
        f_prev = max([f for f in range(len(fr["kind"])) if fr["kind"][f] == "step" and fr["t0"][f] < b], default=None)
        if f_prev is None: continue
        pol = [f for f in range(f_prev + 1, len(fr["kind"])) if fr["t0"][f] < b and fr["kind"][f] != "step"]
        if not pol: out.append(dict(twitch_mm=0.0, calls=0)); continue
        out.append(dict(twitch_mm=round(jmm(fr["Psol"][pol[-1]], fr["Psol"][f_prev]), 2), calls=len(pol)))
    return out


def summarize(rec, pin_joints=()):
    """pin_joints: joint indices that are pinned (not counted as 'untouched body')"""
    S = G["S"]; MM = G["MM"]; fr = rec["frames"]; pp_ = pops(fr); dj = rec["dj"]
    d = np.linalg.norm(rec["P1"] - rec["P0"], axis=1) / MM
    dragged_part = set(G["path"](dj)) | set(G["sub"][dj])
    free = [i for i in range(S.N) if i not in dragged_part and i not in set(pin_joints)]
    mv = [k for k in range(len(fr["kind"])) if fr["kind"][k] == "step"]; stt = [k for k in range(len(fr["kind"])) if fr["kind"][k] == "settle"]; po = [k for k in range(len(fr["kind"])) if fr["kind"][k] == "polish"]
    lg, la = lag_stats(rec); stills = still_periods(rec)
    t_last = rec["tl"][-1][0]; live = [fr["live"][k] for k in range(len(fr["kind"])) if fr["t1"][k] <= t_last]
    vx = np.array(fr.get("vs_exact", []), float); vx = vx[np.isfinite(vx)] if vx.size else vx
    rounds = np.array(rec["rounds"], float) if len(rec["rounds"]) else np.zeros(1)
    gaps = np.array(rec["gaps"], float) if len(rec["gaps"]) else np.zeros(1)
    # "target miss during the drag": distance of the dragged joint to the newest target after each step frame, only frames after the mouse has been still > 100 ms are meaningful; we report release miss
    return dict(dragged=jn(dj), events=len(rec["tl"]), steps=len(mv), settle_calls=len(stt), polish_calls=len(po),
                pops=len(pp_), pops_in_reach=sum(1 for p in pp_ if p["where"] == "in reach"), pops_out=sum(1 for p in pp_ if p["where"] == "out of reach"), pops_lag=sum(1 for p in pp_ if p["where"] == "lagging"),
                pop_max_mm=max([p["mm"] for p in pp_], default=0.0), pop_max_in_reach=max([p["mm"] for p in pp_ if p["where"] == "in reach"], default=0.0), pop_max_deg=max([p["deg"] for p in pp_], default=0.0),
                pop_list=pp_[:8], jump_max_mm=round(max(fr["jump"]) if fr["jump"] else 0, 1),
                slip_max_mm=round(max(fr["slip"], default=0), 3), slip_max_deg=round(max(fr["slip_deg"], default=0), 2), lim_max_deg=round(max(fr["lim"], default=0), 3), stretch_max_mm=round(max(fr["stretch"], default=0), 3),
                slip_release_mm=round(rec["slip_release_mm"], 3), miss_release_mm=round(rec["miss_release_mm"], 2), release_jump_mm=round(rec["release_jump_mm"], 2), pending_at_release=rec["pending_at_release"],
                release_vs_exact_mm=(round(rec["release_vs_exact_mm"], 3) if rec.get("release_vs_exact_mm") is not None else None),
                shown_vs_exact=dist(vx) if vx.size else None,
                untouched_moved_mm=round(float(max([d[i] for i in free], default=0)), 1), untouched_worst=(jn(max(free, key=lambda i: d[i])) if free else None),
                root_moved_mm=round(float(d[0]), 1), tip_moved_mm=round(float(max(d[i] for i in G["tips"])), 1),
                step_ms=dist([fr["ms"][k] for k in mv]), release_ms=round(rec["release_ms"], 1), release_info=rec.get("release_info"),
                pending_frac=round(float(np.mean([fr["pending"][k] for k in mv])) if mv else 0.0, 3), lag_ms=dist(lg), behind_live_mm=dist(live),
                write_rounds=dict(median=float(np.median(rounds)), max=float(rounds.max())), rig_vs_solver_gap_mm=dist(gaps) if gaps.size else None,
                rig_gap_frame_max_mm=round(float(max(fr["rig_gap"], default=0)), 3),
                stills=stills, twitch_max_mm=max([s_["twitch_mm"] for s_ in stills], default=0.0), unfollowed=rec["unfollowed"])


def end_profile(rec):
    """bend / twist profile of the rig after the release, and the mesh-free joint displacement profile"""
    bend, tw, rv = bend_twist(); return dict(bend=bend_report(bend), twist_local=np.round(tw, 2).tolist(), roll=twist_report(rec["D1"]))


def revisit(dj, pins, off1, det, name="", n_out=30, jointlist=None):
    """A -> B, still 400 ms, -> C, -> B, still 400 ms, release. The pose at B at arrival, after the still period (polished) and after release, 1st visit vs 2nd. Plus a straight A -> B release as reference."""
    MM = G["MM"]; dj = J(dj); reset(); a = pos()[dj]; Bp = a + np.asarray(off1) * MM * 1000; Cp = Bp + np.asarray(det) * MM * 1000
    ev = evs(smooth(a, Bp, n_out), 0) + [("pause", 400)] + evs(smooth(Bp, Cp, 20), 0) + evs(smooth(Cp, Bp, 20), 0) + [("pause", 400)]
    rec = run_drag(dj, ev, pins=pins, exact=False)
    fr = rec["frames"]; tl = rec["tl"]; kB1 = n_out - 1; kB2 = len(tl) - 1
    f_arr1 = max(f for f in range(len(fr["kind"])) if fr["kind"][f] == "step" and fr["tk"][f] == kB1)
    f_end1 = max(f for f in range(len(fr["kind"])) if fr["t0"][f] < tl[kB1 + 1][0])
    f_arr2 = max(f for f in range(len(fr["kind"])) if fr["kind"][f] == "step" and fr["tk"][f] == kB2)
    f_end2 = len(fr["kind"]) - 1; Ps = fr["Psol"]
    reset(); r1 = run_drag(dj, evs(smooth(a, Bp, n_out), 0) + [("pause", 400)], pins=pins, exact=False)
    Pone_rel = r1["Psol_rel"]
    return dict(case=name, B_arrival_1_vs_2=round(jmm(Ps[f_arr1], Ps[f_arr2]), 3), B_polished_1_vs_2=round(jmm(Ps[f_end1], Ps[f_end2]), 3), release_vs_polished_2=round(jmm(rec["Psol_rel"], Ps[f_end2]), 3),
                release_detour_vs_oneway=round(jmm(rec["Psol_rel"], Pone_rel), 3), miss_B=round(float(np.linalg.norm(Ps[f_end2][dj] - Bp) / MM), 2),
                tip_detour_vs_oneway=round(float(np.linalg.norm(rec["Psol_rel"][dj] - Pone_rel[dj]) / MM), 3))


def save_caps(path, caps):
    arr = {}
    for key, c in caps.items():
        for f_, v in c.items(): arr["%s|%s" % (key, f_)] = np.asarray(v, np.float32)
    arr["FACES"] = G["FACES"] if G["FACES"] is not None else np.zeros((0, 3), int); arr["parent"] = G["S"].parent; arr["names"] = np.array(G["S"].names)
    np.savez_compressed(path, **arr)


def cap(X0, pins, target=None, P0=None):
    """a capture for a picture: ghost mesh X0, solid mesh now, joints now, pins (positions), target"""
    c = dict(X0=X0, X1=mesh_world(), P1=pos() / G["MM"] / 1000.0)
    if P0 is not None: c["P0"] = P0 / G["MM"] / 1000.0
    if target is not None: c["target"] = np.asarray(target) / G["MM"] / 1000.0
    if pins is not None and len(pins): c["pins"] = np.array([pin_pt(pos(), (J(p["joint"]),)) for p in pins]) / G["MM"] / 1000.0
    return c
