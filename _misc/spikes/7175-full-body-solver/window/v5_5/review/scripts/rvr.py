"""Independent review harness for puppet kit v5.3 (vs v5.2 / v5.1), headless Bforartists. Own code. Imports the kit under test (PUPPET_CODE, read only) and scen5.py / plain5.py
from v5_2/scripts (joint names, plain auto map) only. Task definitions and hand-like paths copied from the v5.2 review (v5_2/review/scripts/rv52r.py, unchanged).

WINDOW SIMULATION (what is new against rv52r.py): a real clock. Mouse events arrive every 16.7 ms (plus pauses) whether or not the solver is busy; every call advances the clock by its
measured duration. The modal handler of puppet_window.py (v5.1 / v5.2 / v5.3 windows share it) is copied:
  MOUSEMOVE: latest = point, mouse pending; solve at once (step) only if more than 4 ms passed since the end of the last call, else the 8 ms timer takes it.
  TIMER (8 ms): mouse pending -> step(latest); else if >= 30 ms since the START of the last call: v5.2/v5.3: pending -> settle(); v5.3 only: not pending, not tight and >= 30 ms since
  the start of the last step -> polish().  Mouse-up: step() if the newest point was not solved, then release() (v5.3: max_ms = 250).
Every shown frame (after every call) is measured on the evaluated rig: pin slip, joint-limit violation of the solver pose, segment stretch, per-frame jumps, distance to the LIVE mouse.
EXACT REPLAY (exact=1): the same sequence of step() targets is replayed through move() (no budget, tight) in a second session that writes nothing; every shown frame is compared
with the exact pose for the target it shows.

bforartists -b --factory-startup <copy.blend> --python rvw.py -- <plain|rigify> <out dir> <test[,test]> [k=v ...]
"""
import sys, os, json, math, time, bisect
W2 = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_2")
CODE = os.environ.get("PUPPET_CODE", (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_3/code")).replace("\\", "/")
for p_ in (W2 + "/scripts", CODE + "/solver", CODE):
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
ONLY = OPT.get("only")
EXACT = OPT.get("exact", "1") != "0"
EV_MS, TICK_MS, QUIET_MS, COAL_MS = 16.7, 8.0, 30.0, 4.0
CAPTW = OPT.get("captw") == "1"; TW = []


def log(*a): print(*a, flush=True)


if KIND == "plain":
    import plain5
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
    mp = OUT + "/map_plain_%d.json" % os.getpid(); json.dump(plain5.auto_map(arm, meshes), open(mp, "w"), indent=1)
elif KIND == "rigcreator":   # VAR: the Rig Creator light biped: same joint ids as the Rigify map, own map file
    mp = os.environ["MAPFILE"].replace("\\", "/"); SC.NAMES["rigcreator"] = SC.NAMES["rigify"]   # VAR
else:
    mp = os.environ.get("MAPFILE", CODE + "/maps/rigify__biped_light.json").replace("\\", "/")   # REVIEW: the Rigify map may be given (read-bone variants)
R = pp.Rig(mp, TMP); S = R.S; K = R.K
B = SC.Subject(KIND, S, R.fwd, R.up)
FWD, UP, RIGHT, LEFT = B.FWD, B.UP, B.RIGHT, B.LEFT
SOLV = R.make_solver("puppet") if OPT.get("solver", "puppet") == "puppet" else R.make_solver("press_e+")
if OPT.get("carry") and hasattr(SOLV, "carry_mode"): SOLV.carry_mode = OPT["carry"]
HAS_SETTLE = hasattr(pp.DragSession, "settle"); HAS_POLISH = hasattr(pp.DragSession, "polish")
VER = OPT.get("ver") or ("v53" if HAS_POLISH else ("v52" if HAS_SETTLE else "v51"))
TAG = OPT.get("tag", "_".join(TESTS))
MODE = "fk"
mesh_objs = [bpy.data.objects[n] for n in R.map["meshes"]]
MM = K * 1e-3
SJ = [B.j(s) for s in SC.SHORT]; SN = list(SC.SHORT)
RES = dict(kind=KIND, ver=VER, code=CODE, K=K, opt=OPT, tuning={k: v for k, v in os.environ.items() if k.startswith("PUPPET_")},
           puppet_sha=__import__("hashlib").sha256(open(pp.__file__, "rb").read()).hexdigest()[:16])
FACES = None; CAPS = {}; RAW = {}
NOT_END = np.array([not S.is_end[i] for i in range(S.N)])
PAR = np.array(S.parent)
LO = np.asarray(S.lo, float); HI = np.asarray(S.hi, float)
log("VER", VER, "CODE", CODE, "K", K, "height", R.height / K, "tuning", RES["tuning"])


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


def unit(v): v = np.asarray(v, float); return v / np.linalg.norm(v)
def jmm(P1, P0): return float((np.linalg.norm(P1 - P0, axis=1) / MM).max())
def reset(): R.clear_animation(); R.reset_pose(MODE); R.vl.update()
def pct(v, q): v = np.asarray(v, float); return float(np.percentile(v, q)) if v.size else 0.0
def dist(v):
    v = np.asarray(v, float)
    return dict(median=round(pct(v, 50), 3), p95=round(pct(v, 95), 3), max=round(float(v.max()) if v.size else 0.0, 3), n=int(v.size))
def want(lab): return ONLY is None or any(lab.startswith(x) for x in ONLY.split(","))


LIMBS = {"Right": ["RightArm", "RightForeArm", "RightHand", "RightHandTip"], "Left": ["LeftArm", "LeftForeArm", "LeftHand", "LeftHandTip"],
         "RightLeg": ["RightUpLeg", "RightLeg", "RightFoot", "RightToeBase", "RightToeTip"], "LeftLeg": ["LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase", "LeftToeTip"]}
TRUNK = ["Hips", "Spine", "Spine1", "Spine2", "Neck", "Head", "HeadTop", "LeftShoulder", "RightShoulder"]
ARMS = {"Right": (B.j("RightArm"), B.j("RightForeArm"), B.j("RightHandTip")), "Left": (B.j("LeftArm"), B.j("LeftForeArm"), B.j("LeftHandTip"))}
REST_P = R.joint_world()[0].copy()
ARM_LEN = {k: float(np.linalg.norm(REST_P[a[1]] - REST_P[a[0]]) + np.linalg.norm(REST_P[a[2]] - REST_P[a[1]])) for k, a in ARMS.items()}
SEG0 = np.array([np.linalg.norm(REST_P[j] - REST_P[PAR[j]]) if PAR[j] >= 0 else 0.0 for j in range(S.N)])


def limb_of(short):
    for k, v in LIMBS.items():
        if short in v: return v
    return [short]


def pinspec(lst):
    out = []
    for s, k in lst:
        if s in ("footL", "footR"):
            side = "Left" if s == "footL" else "Right"
            out += [dict(joint=B.n(side + "Foot"), kind="both"), dict(joint=B.n(side + "ToeBase"), kind="loc"), dict(joint=B.n(side + "ToeTip"), kind="loc")]
        elif s in ("handL", "handR"):
            side = "Left" if s == "handL" else "Right"
            out += [dict(joint=B.n(side + "Hand"), kind="both"), dict(joint=B.n(side + "HandTip"), kind="loc")]
        else: out.append(dict(joint=B.n(s), kind=k))
    return out


def pin_shorts(specs):
    inv = {B.n(s): s for s in SN}
    return [inv[p["joint"]] for p in specs if p["joint"] in inv]


BODY_PB = R.pb[R.map["translate"]["control"]]; BODY_LOC_SCALE = float(np.cbrt(abs(np.linalg.det(R.Mw[:3, :3]))))   # VAR: the body control (Root_hip)


def bend(P, a, b, c):   # VAR: bend angle at joint b between the segments a-b and b-c, 0 = straight
    u = P[B.j(b)] - P[B.j(a)]; v = P[B.j(c)] - P[B.j(b)]
    return float(math.degrees(math.acos(float(np.clip(u @ v / (np.linalg.norm(u) * np.linalg.norm(v)), -1, 1)))))


def pin_pt(P, pn): return P[pn[0]] if len(pn) < 3 or pn[2] is None else P[pn[0]] + pn[2][1] * (P[pn[2][0]] - P[pn[0]])


# ------------------------------------------------------------------------------------------------ hand-like mouse paths (copied from rv52r.py)
def minjerk(n):
    t = np.linspace(0, 1, n + 1)[1:]; return 10 * t ** 3 - 15 * t ** 4 + 6 * t ** 5


def perp_basis(d):
    d = unit(d); a = UP if abs(d @ UP) < 0.9 else FWD
    e1 = unit(np.cross(d, a)); e2 = np.cross(d, e1); return e1, e2


def segment(a, b, rng, vpk, noise_mm, bulge=0.0):
    a = np.asarray(a, float); b = np.asarray(b, float); D = float(np.linalg.norm(b - a)) / MM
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


def hand_events(a, waypoints, rng, bulge=0.0, jump_p=0.35, overshoot=True, hold_ms=300):
    ev = []; cur = np.asarray(a, float)
    for wi, b in enumerate(waypoints):
        b = np.asarray(b, float); D = float(np.linalg.norm(b - cur)) / MM; last = wi == len(waypoints) - 1; vpk = rng.uniform(8.0, 15.0)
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
            k0 = idx[int(rng.uniform(0.15, 0.6) * len(idx))]; J = rng.uniform(60.0, 150.0); p0 = ev[k0][1]; k1 = k0 + 1
            while k1 < len(ev) and ev[k1][0] == "mv" and ev[k1][2] == "main" and float(np.linalg.norm(ev[k1][1] - p0)) / MM < J: k1 += 1
            if k1 < len(ev) and ev[k1][0] == "mv" and ev[k1][2] == "main" and k1 - k0 > 1:
                ev = ev[:k0 + 1] + [("mv", ev[k1][1], "jump")] + ev[k1 + 1:]
    return ev


def smooth(a, b, n):
    t = np.linspace(0, 1, n + 1)[1:]; s = t * t * (3 - 2 * t); a = np.asarray(a, float); b = np.asarray(b, float)
    return [a + x * (b - a) for x in s]


def evs(pts, pause_ms=600, lab="main"): return [("mv", np.asarray(x, float), lab) for x in pts] + ([("pause", pause_ms)] if pause_ms else [])


# ------------------------------------------------------------------------------------------------ one drag, as the window runs it
def limit_violation_deg(pose):
    rv = np.asarray(pose.rv, float)
    v = np.maximum(rv - HI, LO - rv); return float(np.degrees(max(0.0, v.max())))


def stretch_mm(P):
    L = np.array([np.linalg.norm(P[j] - P[PAR[j]]) if PAR[j] >= 0 else 0.0 for j in range(S.N)])
    return float((np.abs(L - SEG0) / MM).max())


def run_drag(dname, events, pins=(), locks=(), mid=None, exact=None, cap_ms=None, action_at_release=None, still_after=None):
    """events: ("mv", point, label) / ("pause", ms). mid: {event index (of `events`): fn(sess)}. action_at_release: None (release) | "cancel".
    Returns a record with per-frame arrays (one frame = one call = one redraw) and summary numbers."""
    exact = EXACT if exact is None else exact
    dj = B.j(dname)
    pose = R.read_pose()[0]; P0, D0 = R.joint_world(); pose_press = pose.copy()
    snap = R.snapshot([it[0] for it in R.plan(MODE)]) if action_at_release == "cancel" else None
    Xs = mesh_world() if action_at_release == "cancel" else None
    sess = pp.DragSession(R, SOLV, MODE, pinned=[]).press(pose.copy(), dj, pin_specs=list(pins), locks=list(locks), authored=False)
    cap_off = max([float(np.linalg.norm(pin_pt(P0, pn) - pn[1]) / MM) for pn in sess.pins], default=0.0)   # VAR: pin captured (solver) vs where the rig shows the point at press
    b0 = BODY_PB.location.copy(); q0 = BODY_PB.rotation_quaternion.copy()   # VAR
    tl = []; t = 0.0
    for k, e in enumerate(events):
        if e[0] == "mv": tl.append((t, k, np.asarray(e[1], float), e[2])); t += EV_MS
        elif e[0] == "pause": t += float(e[1])
    t_release = t; ev_t = [x[0] for x in tl]
    fr = dict(kind=[], t0=[], t1=[], tk=[], mouse=[], jump=[], jumpj=[], deg=[], degj=[], djmove=[], miss=[], live=[], slip=[], slip_deg=[], ms=[], pending=[], tight=[], lim=[], stretch=[], Psol=[], toggled=[], rounds=[], gap=[], sslip=[], body_mm=[], body_deg=[], kneeb=[], elbb=[], kneef=[])  # VAR: write rounds, rig-vs-solver gap, solver pin slip, body control, knee/elbow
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
        fr["rounds"].append(int(sess.rounds[-1]) if (kind != "settle" or True) and sess.rounds else 0); fr["gap"].append(float(sess.gaps[-1]) if sess.gaps else 0.0)   # VAR
        Ps_ = np.asarray(sess.pose.P, float); fr["sslip"].append(max([float(np.linalg.norm(pin_pt(Ps_, pn) - pn[1]) / MM) for pn in sess.pins], default=0.0))   # VAR
        fr["body_mm"].append(float((BODY_PB.location - b0).length * BODY_LOC_SCALE * 1000.0)); fr["body_deg"].append(math.degrees((q0.inverted() @ BODY_PB.rotation_quaternion).angle))   # VAR
        fr["kneeb"].append(max(bend(P, "LeftUpLeg", "LeftLeg", "LeftFoot"), bend(P, "RightUpLeg", "RightLeg", "RightFoot"))); fr["elbb"].append(max(bend(P, "LeftArm", "LeftForeArm", "LeftHand"), bend(P, "RightArm", "RightForeArm", "RightHand")))   # VAR
        fr["kneef"].append(min(((P[B.j(l)] - 0.5 * (P[B.j(u)] + P[B.j(f)])) @ FWD) / MM for u, l, f in (("LeftUpLeg", "LeftLeg", "LeftFoot"), ("RightUpLeg", "RightLeg", "RightFoot"))))   # VAR: forward offset of the knee from the hip-ankle line (negative = knee behind)
        fr["lim"].append(limit_violation_deg(sess.pose)); fr["stretch"].append(stretch_mm(P)); fr["Psol"].append(np.asarray(sess.pose.P, float).copy()); fr["toggled"].append(st["tog"]); st["tog"] = False
        if kind == "step": st["prev_t"] = tgt.copy()
        Pprev[0], Dprev[0] = P, D

    def call(kind):
        if CAPTW and kind == "step" and TW: TW[-1]["closed"] = True
        if CAPTW and kind == "polish" and fr["kind"] and fr["kind"][-1] == "step": TW.append(dict(before=mesh_world(), P_before=R.joint_world()[0].copy(), f=len(fr["kind"])))
        t0c = st["clock"]; t0 = time.perf_counter()
        if kind == "step": sess.step(R.to_world(st["latest"]))
        elif kind == "settle": sess.settle()
        else: sess.polish()
        ms = (time.perf_counter() - t0) * 1e3
        st["clock"] += ms; st["last_start"] = t0c; st["last_end"] = st["clock"]
        if kind == "step": st["last_mouse"] = t0c; st["solved_k"] = st["latest_k"]; st["mpend"] = False
        record(kind, ms, t0c)
        if CAPTW and kind == "polish" and TW and not TW[-1].get("closed"): TW[-1].update(after=mesh_world(), P_after=R.joint_world()[0].copy(), f_after=len(fr["kind"]) - 1, ms_after=st["clock"])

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
    rec = dict(cap_off=cap_off, n_unf=len(sess.unfollowed), unf_list=list(sess.unfollowed[:6]), body_end_mm=float((BODY_PB.location - b0).length / BODY_LOC_SCALE / MM), body_end_deg=math.degrees((q0.inverted() @ BODY_PB.rotation_quaternion).angle),
               dragged=dname, frames=fr, P0=P0, P1=P1, Plast=Plast, D1=D1, D0=D0, tgt=st["latest"], dj=dj, release_ms=rel_ms, pending_at_release=pend_at_release, tight_at_release=tight_at_release,
               release_jump_mm=jmm(P1, Plast), release_jump_sol_mm=jmm(np.asarray(sess.pose.P, float), Psol_last), miss_release_mm=float(np.linalg.norm(P1[dj] - st["latest"]) / MM), slip_release_mm=slip_rel,
               release_info=(rel.get("release") if isinstance(rel, dict) else None), unfollowed=(rel.get("unfollowed") if isinstance(rel, dict) else None), sess=sess, tl=tl, t_release=t_release,
               Psol_rel=np.asarray(sess.pose.P, float).copy())
    # exact replay of the same step() targets, in order, through move() (nothing written)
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
        dshow = []; ddj = []
        for f in range(len(fr["kind"])):
            k = fr["tk"][f]
            if k in ex: dd = np.linalg.norm(fr["Psol"][f] - ex[k], axis=1) / MM; dshow.append(float(dd.max())); ddj.append(float(dd[dj]))
            else: dshow.append(float("nan")); ddj.append(float("nan"))
        fr["vs_exact"] = dshow; fr["vs_exact_dj"] = ddj
        if dshow and np.isfinite(dshow).any():
            fm = int(np.nanargmax(dshow)); rec["vx_pair"] = dict(f=fm, shown=fr["Psol"][fm] / MM / 1000.0, exact=ex[fr["tk"][fm]] / MM / 1000.0, mouse=tl[fr["tk"][fm]][2] / MM / 1000.0, mm=dshow[fm])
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
    """per mouse event: real time from its arrival until the end of the first call after which the shown pose is the (loose) solution of that event's point or a later one
    (v5.1: every step; v5.2/v5.3: a call after which `pending` is False). 'att': until the first call that worked on it at all."""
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
    """the stretches where the mouse is still (gaps >= 60 ms between mouse events, and the final hold): the frames in them, the body move from the last step frame to the end"""
    fr = rec["frames"]; tl = rec["tl"]; out = []
    gaps = [(tl[k][0], tl[k + 1][0]) for k in range(len(tl) - 1) if tl[k + 1][0] - tl[k][0] >= 60.0] + [(tl[-1][0], rec["t_release"])]
    for a, b in gaps:
        f_prev = max([f for f in range(len(fr["kind"])) if fr["kind"][f] == "step" and fr["t0"][f] < b], default=None)
        if f_prev is None: continue
        pol = [f for f in range(f_prev + 1, len(fr["kind"])) if fr["t0"][f] < b and fr["kind"][f] != "step"]
        if not pol: out.append(dict(t_still=a, dur=b - a, calls=0, twitch_mm=0.0, last_move_ms=0.0, kinds=[])); continue
        P_a = fr["Psol"][f_prev]; P_b = fr["Psol"][pol[-1]]
        mv = [float((np.linalg.norm(fr["Psol"][f] - fr["Psol"][f - 1], axis=1) / MM).max()) for f in pol]
        last_mv = max([fr["t1"][f] - a for f, m in zip(pol, mv) if m > 0.5], default=0.0)
        out.append(dict(t_still=round(a, 1), dur=round(b - a, 1), calls=len(pol), kinds=sorted(set(fr["kind"][f] for f in pol)), twitch_mm=round(jmm(P_b, P_a), 2), frame_max_mm=round(max(mv), 2),
                        last_move_ms=round(last_mv, 1)))
    return out


def summarize(rec, pins_short):
    fr = rec["frames"]; pp_ = pops(fr); dj = rec["dj"]; dshort = SN[SJ.index(dj)] if dj in SJ else S.names[dj]
    limb = limb_of(dshort) if dshort not in TRUNK else [dshort]
    free = [s for s in SN if s not in limb and s not in pins_short]
    d = np.linalg.norm(rec["P1"] - rec["P0"], axis=1) / MM
    mv = [k for k in range(len(fr["kind"])) if fr["kind"][k] == "step"]; st = [k for k in range(len(fr["kind"])) if fr["kind"][k] == "settle"]; po = [k for k in range(len(fr["kind"])) if fr["kind"][k] == "polish"]
    lg, la = lag_stats(rec); stills = still_periods(rec)
    # behind the LIVE mouse while it moves (frames that end before the last mouse event)
    t_last = rec["tl"][-1][0]; live = [fr["live"][k] for k in range(len(fr["kind"])) if fr["t1"][k] <= t_last]
    vx = np.array(fr.get("vs_exact", []), float); vx = vx[np.isfinite(vx)] if vx.size else vx
    # work per mouse event: sum of call ms between consecutive mouse events (what the user feels as frame rate)
    tl_t = [x[0] for x in rec["tl"]]; work = np.zeros(len(tl_t))
    for k in range(len(fr["kind"])):
        q = bisect.bisect_right(tl_t, fr["t0"][k]) - 1
        if q >= 0: work[q] += fr["ms"][k]
    elbow = [p for p in pp_ if "ForeArm" in p["joint"] or "ForeArm" in p["deg_joint"] or "farm" in p["joint"] or "farm" in p["deg_joint"]]   # VAR: the joint ids here are Rigify-style (farm_L)
    return dict(dragged=dshort, events=len(rec["tl"]), steps=len(mv), coalesced=len(rec["tl"]) - len(set(fr["tk"][k] for k in mv)), settle_calls=len(st), polish_calls=len(po),
                pops=len(pp_), pops_in_reach=sum(1 for p in pp_ if p["where"] == "in reach"), pops_out=sum(1 for p in pp_ if p["where"] == "out of reach"), pops_lag=sum(1 for p in pp_ if p["where"] == "lagging"),
                pops_elbow=len(elbow), pop_max_mm=max([p["mm"] for p in pp_], default=0.0), pop_max_in_reach=max([p["mm"] for p in pp_ if p["where"] == "in reach"], default=0.0), pop_max_deg=max([p["deg"] for p in pp_], default=0.0), pop_list=pp_[:12],
                jump_max_mm=round(max(fr["jump"]) if fr["jump"] else 0, 1), slip_max_mm=round(max(fr["slip"], default=0), 2), slip_max_deg=round(max(fr["slip_deg"], default=0), 2),
                lim_max_deg=round(max(fr["lim"], default=0), 3), stretch_max_mm=round(max(fr["stretch"], default=0), 3),
                slip_release_mm=round(rec["slip_release_mm"], 2), miss_release_mm=round(rec["miss_release_mm"], 2), release_jump_mm=round(rec["release_jump_mm"], 2), pending_at_release=rec["pending_at_release"], tight_at_release=rec["tight_at_release"],
                release_vs_exact_mm=(round(rec["release_vs_exact_mm"], 3) if rec.get("release_vs_exact_mm") is not None else None),
                shown_vs_exact=dist(vx) if vx.size else None, shown_vs_exact_dj=dist(np.array(fr.get("vs_exact_dj", []), float)[np.isfinite(np.array(fr.get("vs_exact_dj", []), float))]) if vx.size else None,
                free_moved_mm=round(float(max([d[B.j(s)] for s in free], default=0)), 1), free_worst=(max(free, key=lambda s: d[B.j(s)]) if free else None),
                hips_moved_mm=round(float(d[B.j("Hips")]), 1), chest_moved_mm=round(float(d[B.j("Spine2")]), 1), head_moved_mm=round(float(d[B.j("HeadTop")]), 1),
                step_ms=dist([fr["ms"][k] for k in mv]), settle_ms=dist([fr["ms"][k] for k in st]) if st else None, polish_ms=dist([fr["ms"][k] for k in po]) if po else None, release_ms=round(rec["release_ms"], 1),
                release_info=rec.get("release_info"), work_per_event_ms=dist(work), over33_frac=round(float(np.mean(work > 33.0)), 3),
                pending_frac=round(float(np.mean([fr["pending"][k] for k in mv])) if mv else 0.0, 3), lag_ms=dist(lg), lag_att_ms=dist(la), lag_over100=int((lg > 100).sum()), behind_live_mm=dist(live),
                rounds=dict(median=pct([fr["rounds"][k] for k in mv], 50), p95=pct([fr["rounds"][k] for k in mv], 95), max=int(max([fr["rounds"][k] for k in mv], default=0)), mean=round(float(np.mean([fr["rounds"][k] for k in mv])) if mv else 0.0, 2), hist={str(r): int(sum(1 for k in mv if fr["rounds"][k] == r)) for r in range(1, 12) if any(fr["rounds"][k] == r for k in mv)}),
                gap_mm=dist([fr["gap"][k] for k in mv]), solver_slip_max_mm=round(max(fr["sslip"], default=0), 3), cap_off_mm=round(rec["cap_off"], 2), slip_first_mm=round(fr["slip"][0], 2) if fr["slip"] else 0.0,
                body_mm=round(max(fr["body_mm"], default=0), 1), body_deg=round(max(fr["body_deg"], default=0), 1), body_end_mm=round(rec["body_end_mm"], 1), body_end_deg=round(rec["body_end_deg"], 1),
                knee_bend_max=round(max(fr["kneeb"], default=0), 1), knee_bend_min=round(min(fr["kneeb"], default=0), 1), elbow_bend_max=round(max(fr["elbb"], default=0), 1), knee_fwd_min_mm=round(min(fr["kneef"], default=0), 1),
                unfollowed_moves=rec["n_unf"], unfollowed_list=rec["unf_list"],
                stills=stills, twitch_max_mm=max([s_["twitch_mm"] for s_ in stills], default=0.0), twitch_last_ms=max([s_["last_move_ms"] for s_ in stills], default=0.0), unfollowed=rec["unfollowed"])


# ------------------------------------------------------------------------------------------------ tasks (copied from rv52r.py)
def geo():
    p = B.p; sh = p("RightArm"); tip = p("RightHandTip"); L = float(np.linalg.norm(tip - sh)); el = p("RightForeArm"); fl = float(np.linalg.norm(tip - el))
    floor = min(float(p(s) @ UP) for s in ("LeftToeTip", "RightToeTip", "LeftFoot", "RightFoot"))
    return p, sh, tip, L, el, fl, floor


def tasks():
    p, sh, tip, L, el, fl, floor = geo(); m = MM * 1000.0
    F, U, Rt, Lt = FWD, UP, RIGHT, LEFT
    feet = [("footL", "both"), ("footR", "both")]
    def onfloor(x, h=0.04): x = np.asarray(x, float); return x + (floor + h * m - float(x @ U)) * U
    el_up = el + (0.15 * U + 0.12 * F + 0.05 * Rt) * m
    T = [
        ("T01 hips held: arm overhead, forward, down", [
            dict(j="RightHandTip", to=[sh + 0.92 * L * unit(U + 0.15 * Rt)], pins=[("Hips", "both")]),
            dict(j="RightHandTip", to=[sh + 0.9 * L * unit(F + 0.2 * U)], pins=[("Hips", "both")]),
            dict(j="RightHandTip", to=[tip + 0.12 * F * m + 0.05 * U * m], pins=[("Hips", "both")])]),
        ("T02 hips+head pinned: hand forward, back arches", [
            dict(j="RightHandTip", to=[sh + F * (L + 0.12 * m) + 0.08 * U * m], pins=[("Hips", "both"), ("Head", "both")]),
            dict(j="RightHandTip", to=[sh + F * (L + 0.30 * m)], pins=[("Hips", "both"), ("Head", "both")]),
            dict(j="RightHandTip", to=[sh + 0.8 * L * F], pins=[("Hips", "both"), ("Head", "both")])]),
        ("T03 hands+feet pinned: shift hips", [
            dict(j="Hips", to=[p("Hips") + 0.10 * Rt * m], pins=feet + [("handL", "both"), ("handR", "both")]),
            dict(j="Hips", to=[p("Hips") + (0.05 * Rt - 0.12 * U) * m], pins=feet + [("handL", "both"), ("handR", "both")]),
            dict(j="Hips", to=[p("Hips") + (0.08 * F - 0.10 * U) * m], pins=feet + [("handL", "both"), ("handR", "both")])]),
        ("T04 ball of foot pinned: lift hips", [
            dict(j="Hips", to=[p("Hips") + (0.05 * U + 0.08 * F) * m], pins=[("RightToeBase", "loc"), ("RightToeTip", "loc"), ("footL", "both")]),
            dict(j="Hips", to=[p("Hips") + (0.08 * U + 0.15 * F) * m], pins=[("RightToeBase", "loc"), ("RightToeTip", "loc"), ("footL", "both")])]),
        ("T05 step forward, then shift weight", [
            dict(j="LeftFoot", to=[p("LeftFoot") + (0.35 * F + 0.15 * U) * m], pins=[("footR", "both")]),
            dict(j="LeftFoot", to=[p("LeftFoot") + 0.35 * F * m], pins=[("footR", "both")]),
            dict(j="Hips", to=[p("Hips") + (0.18 * F - 0.06 * U) * m], pins=feet)]),
        ("T06 feet pinned: reach across to the other knee", [
            dict(j="LeftHandTip", to=[p("RightLeg") + 0.12 * F * m], pins=feet),
            dict(j="LeftHandTip", to=[p("RightLeg") + (0.08 * F - 0.06 * U) * m], pins=feet)]),
        ("T07 crouch, then hand to the floor", [
            dict(j="Hips", to=[p("Hips") + (-0.35 * U + 0.05 * F) * m], pins=feet),
            dict(j="RightHandTip", to=[onfloor(p("RightFoot") + (0.30 * F + 0.05 * Rt) * m)], pins=feet),
            dict(j="RightHandTip", to=[onfloor(p("RightFoot") + (0.45 * F + 0.10 * Rt) * m)], pins=feet)]),
        ("T08 shoulder pinned: sweep the arm", [
            dict(j="RightHandTip", to=[sh + 0.85 * L * unit(F), sh + 0.85 * L * unit(F + U), sh + 0.85 * L * unit(U + Rt), sh + 0.85 * L * unit(Rt - 0.4 * U)], pins=feet + [("RightArm", "loc")])]),
        ("T09 elbow pinned: place the hand", [
            dict(j="RightForeArm", to=[el_up], pins=feet),
            dict(j="RightHandTip", to=[el_up + 0.9 * fl * unit(F + 0.2 * Rt)], pins=feet + [("RightForeArm", "loc")]),
            dict(j="RightHandTip", to=[el_up + 0.9 * fl * unit(U + 0.3 * Rt)], pins=feet + [("RightForeArm", "loc")]),
            dict(j="RightHandTip", to=[el_up + 0.9 * fl * unit(0.4 * F - Rt)], pins=feet + [("RightForeArm", "loc")])]),
        ("T10 neck locked: sweep the hips", [
            dict(j="Hips", to=[p("Hips") + 0.12 * Rt * m, p("Hips") - 0.10 * Rt * m], pins=feet, locks=[dict(joint=B.n("Neck"), stop=True, rot=True)]),
            dict(j="Hips", to=[p("Hips") + (-0.10 * U + 0.03 * F) * m], pins=feet, locks=[dict(joint=B.n("Neck"), stop=True, rot=True)])]),
        ("T11 feet pinned: chest back, side, forward", [
            dict(j="Spine2", to=[p("Spine2") + (-0.15 * F - 0.05 * U) * m], pins=feet),
            dict(j="Spine2", to=[p("Spine2") + (-0.10 * F + 0.10 * Rt) * m], pins=feet),
            dict(j="Spine2", to=[p("Spine2") + (0.20 * F - 0.05 * U) * m], pins=feet)]),
        ("T12 feet+hips pinned: head looks down", [
            dict(j="HeadTop", to=[p("HeadTop") + (0.10 * F - 0.12 * U) * m], pins=feet + [("Hips", "both")]),
            dict(j="HeadTop", to=[p("HeadTop") + (0.10 * F - 0.12 * U + 0.08 * Rt) * m], pins=feet + [("Hips", "both")])]),
        ("T13 pins switched mid-drag", [
            dict(j="RightHandTip", to=[tip + (0.35 * F + 0.10 * U) * m], pins=feet, mid=(0.5, "pin", "Hips", "both")),
            dict(j="RightHandTip", to=[tip + (0.20 * F + 0.50 * U) * m], pins=feet + [("Hips", "both")], mid=(0.4, "pin", "LeftHand", "both")),
            dict(j="RightHandTip", to=[tip + (0.30 * F + 0.20 * U) * m], pins=feet + [("Hips", "both"), ("handL", "both")])]),
        ("T14 knee up, then foot onto a step", [
            dict(j="LeftLeg", to=[p("LeftLeg") + (0.30 * U + 0.20 * F) * m], pins=[("footR", "both")]),
            dict(j="LeftFoot", to=[p("LeftFoot") + (0.30 * F + 0.25 * U) * m], pins=[("footR", "both")])]),
        ("T15 feet pinned: place the elbow", [
            dict(j="RightForeArm", to=[el + (0.20 * U + 0.10 * Rt) * m], pins=feet),
            dict(j="RightForeArm", to=[el + (0.15 * U + 0.15 * F + 0.05 * Rt) * m], pins=feet),
            dict(j="RightForeArm", to=[el + (0.05 * F) * m], pins=feet)]),
        ("T16 left hand pinned: hips sideways", [
            dict(j="Hips", to=[p("Hips") + 0.30 * Rt * m], pins=[("handL", "both")]),
            dict(j="Hips", to=[p("Hips") + (0.30 * Rt - 0.10 * U) * m], pins=[("handL", "both")])]),
        # review v5.3 addition (not in the scorecard): a pin switched OFF mid-drag while the hand strains past its reach (the animator lets the hips follow)
        ("T17 hips pin let go mid-drag (hand past reach)", [
            dict(j="RightHandTip", to=[sh + F * (L + 0.25 * m) + 0.10 * U * m], pins=feet + [("Hips", "both")], mid=(0.7, "unpin", "Hips", "both"))]),
    ]
    return T


def t_tasks():
    rows = []
    routes = OPT.get("routes", "A,B").split(",")
    TS = {"blind": blind_tasks, "t02x": t02x_tasks}.get(OPT.get("taskset"), tasks)   # REVIEW: own task sets
    for ti, (name, drags) in enumerate(TS()):
        if not want(name.split()[0]): continue
        if name.startswith("T17") and not OPT.get("t17"): continue
        for rt in routes:
            reset(); X0 = mesh_world(); Pstart = R.joint_world()[0]; out = []; t0 = time.time()
            for di, dg in enumerate(drags):
                rng = np.random.default_rng(1000 * ti + 10 * di + (0 if rt == "A" else 5))
                dj = B.j(dg["j"]); a = R.joint_world()[0][dj]
                if dg.get("rel") is not None: dg = dict(dg, to=[a + dg["rel"]])   # REVIEW: target relative to where the joint is at press
                bulge = 0.0 if rt == "A" else float(rng.choice([-1, 1]) * rng.uniform(0.15, 0.3))
                ev = hand_events(a, dg["to"], rng, bulge=bulge, jump_p=(0.35 if rt == "A" else 0.5))
                pins = pinspec(dg.get("pins", [])); mid = None
                if dg.get("mid"):
                    fr_, what, js, kd = dg["mid"]; mvk = [k for k, e in enumerate(ev) if e[0] == "mv"]; kk = mvk[int(fr_ * len(mvk))]
                    if what == "pin": mid = {kk: (lambda s, js=js, kd=kd: s.set_pin(B.n(js), kd))}
                    else: mid = {kk: (lambda s, js=js: s.clear_pin(B.n(js)))}
                rec = run_drag(dg["j"], ev, pins=pins, locks=dg.get("locks", []), mid=mid, cap_ms=250.0)
                sm = summarize(rec, pin_shorts(pins) + ([dg["mid"][2]] if dg.get("mid") else []))
                sm["drag"] = di; sm["P1"] = (rec["P1"][SJ] / MM).round(2).tolist(); sm["target"] = (np.asarray(dg["to"][-1]) / MM).round(2).tolist()
                out.append(sm)
                fr = rec["frames"]
                RAW["%s|%s|%d" % (name.split()[0], rt, di)] = dict(**{k: np.array(v) for k, v in fr.items() if k not in ("jumpj", "degj", "kind", "Psol")},
                                                                   kind=np.array([{"settle": 0, "step": 1, "polish": 2}[x] for x in fr["kind"]]), ev_t=np.array([x[0] for x in rec["tl"]]),
                                                                   ev_kind=np.array([{"main": 1, "correct": 2, "jump": 3}.get(x[3], 0) for x in rec["tl"]]), djP=np.array([q[dj] for q in fr["Psol"]]) / MM,
                                                                   ev_P=np.array([x[2] for x in rec["tl"]]) / MM)
                if rec.get("vx_pair"): CAPS["vx_%s_%s_%d" % (name.split()[0], rt, di)] = dict(Pshown=rec["vx_pair"]["shown"], Pexact=rec["vx_pair"]["exact"], mouse=rec["vx_pair"]["mouse"], mm=np.array([rec["vx_pair"]["mm"]]))
                log("DRAG", name.split()[0], rt, di, json.dumps({k: v for k, v in sm.items() if k not in ("P1", "target", "pop_list", "stills")}))
                if sm["pop_list"]: log("  POPS", json.dumps(sm["pop_list"][:6]))
                log("  STILLS", json.dumps(sm["stills"]))
            if CAPTW:
                for q, tw in enumerate(TW):
                    if "after" in tw: CAPS["tw_%s_%s_%d" % (name.split()[0], rt, q)] = dict(X0=tw["before"], X1=tw["after"], P0=tw["P_before"] / MM / 1000.0, P1=tw["P_after"] / MM / 1000.0, target=np.zeros(3))
                    log("TWITCHCAP", name.split()[0], rt, q, "mm", round(jmm(tw["P_after"], tw["P_before"]), 1) if "after" in tw else None)
                TW.clear()
            CAPS["%s_%s" % (name.split()[0], rt)] = dict(X0=X0, X1=mesh_world(), P0=Pstart / MM / 1000.0, P1=R.joint_world()[0] / MM / 1000.0, target=(np.asarray(drags[-1]["to"][-1]) if drags[-1]["to"][-1] is not None else np.zeros(3)) / MM / 1000.0)   # REVIEW: relative targets
            rows.append(dict(task=name, route=rt, drags=out, seconds=round(time.time() - t0, 1)))
    RES["tasks"] = rows


# ---------------------------------------------------------------------------------- same mouse point = same pose (before polish, after polish, after release)
def t_revisit():
    feet = [("footL", "both"), ("footR", "both")]; m = MM * 1000; rows = []
    cases = [("hand | hips, in reach", "RightHandTip", [("Hips", "both")], 0.25 * FWD + 0.15 * UP, 0.15 * RIGHT + 0.10 * UP),
             ("hand | feet, trunk", "RightHandTip", feet, 0.35 * FWD + 0.10 * UP, -0.10 * UP + 0.10 * RIGHT),
             ("hips | feet", "Hips", feet, -0.15 * UP + 0.08 * FWD, 0.10 * RIGHT),
             ("head top | feet+hips", "HeadTop", feet + [("Hips", "both")], 0.10 * FWD - 0.12 * UP, 0.08 * RIGHT),
             ("chest | feet", "Spine2", feet, 0.15 * FWD - 0.05 * UP, 0.10 * RIGHT),
             ("hand | 4 pins, near reach", "RightHandTip", feet + [("Hips", "both"), ("handL", "both")], 0.30 * FWD + 0.05 * UP, 0.10 * UP),
             ("knee | foot", "LeftLeg", [("footR", "both")], 0.15 * UP + 0.15 * FWD, 0.10 * RIGHT)]
    for lab, dname, pins, off, det in cases:
        if not want(lab): continue
        dj = B.j(dname); reset(); a = R.joint_world()[0][dj]; Bp = a + off * m; Cp = Bp + det * m
        marks = {}
        def mark(name):
            def f(sess, fr): marks[name] = np.asarray(sess.pose.P, float).copy()
            return f
        # A -> B, still 400 ms, -> C, -> B, still 400 ms, release. Pose at B: right at arrival (last step frame), after the still period (polished), and after release
        ev = evs(smooth(a, Bp, 30), 0) + [("pause", 400)] + evs(smooth(Bp, Cp, 20), 0) + evs(smooth(Cp, Bp, 20), 0) + [("pause", 400)]
        rec = run_drag(dname, ev, pins=pinspec(pins), cap_ms=250.0, exact=False)
        fr = rec["frames"]; tl = rec["tl"]
        kB1 = 29; kB2 = len(tl) - 1
        f_arr1 = max(f for f in range(len(fr["kind"])) if fr["kind"][f] == "step" and fr["tk"][f] == kB1)
        f_end1 = max(f for f in range(len(fr["kind"])) if fr["t0"][f] < tl[kB1 + 1][0])
        f_arr2 = max(f for f in range(len(fr["kind"])) if fr["kind"][f] == "step" and fr["tk"][f] == kB2)
        f_end2 = len(fr["kind"]) - 1
        Ps = fr["Psol"]
        # one-way drag A -> B released (reference)
        reset(); r1 = run_drag(dname, evs(smooth(a, Bp, 30), 0) + [("pause", 400)], pins=pinspec(pins), cap_ms=250.0, exact=False)
        Pone_rel = r1["Psol_rel"]; Pone_arr = r1["frames"]["Psol"][max(f for f in range(len(r1["frames"]["kind"])) if r1["frames"]["kind"][f] == "step")]
        row = dict(case=lab, B_arrival_1_vs_2=round(jmm(Ps[f_arr1], Ps[f_arr2]), 3), B_polished_1_vs_2=round(jmm(Ps[f_end1], Ps[f_end2]), 3),
                   polish_twitch_1=round(jmm(Ps[f_end1], Ps[f_arr1]), 3), polish_twitch_2=round(jmm(Ps[f_end2], Ps[f_arr2]), 3),
                   release_vs_polished_2=round(jmm(rec["Psol_rel"], Ps[f_end2]), 3), release_detour_vs_oneway=round(jmm(rec["Psol_rel"], Pone_rel), 3),
                   arrival_oneway_vs_detour2=round(jmm(Pone_arr, Ps[f_arr2]), 3), polish_calls=[fr["kind"][f_arr1:f_end1 + 1].count("polish"), fr["kind"][f_arr2:].count("polish")],
                   miss_B=round(float(np.linalg.norm(Ps[f_end2][dj] - Bp) / MM), 2))
        rows.append(row); log("REVISIT", json.dumps(row))
    RES["revisit"] = rows


# ---------------------------------------------------------------------------------- released while moving: the jump at mouse-up
def t_relmove():
    feet = [("footL", "both"), ("footR", "both")]; m = MM * 1000; rows = []
    cases = [("hand | hips", "RightHandTip", [("Hips", "both")], 0.30 * FWD + 0.20 * UP), ("hand | feet, trunk", "RightHandTip", feet, 0.45 * FWD + 0.10 * UP),
             ("hand | 0 pins", "RightHandTip", [], 0.40 * FWD + 0.30 * UP), ("hips | feet", "Hips", feet, -0.20 * UP + 0.08 * FWD), ("head top | feet+hips", "HeadTop", feet + [("Hips", "both")], 0.12 * FWD - 0.15 * UP),
             ("chest | feet", "Spine2", feet, 0.20 * FWD - 0.05 * UP), ("foot | other foot", "LeftFoot", [("footR", "both")], 0.30 * FWD + 0.20 * UP), ("elbow | feet", "RightForeArm", feet, 0.15 * UP + 0.10 * FWD),
             ("knee | foot", "LeftLeg", [("footR", "both")], 0.20 * UP + 0.15 * FWD), ("hand | elbow pinned", "RightHandTip", feet + [("RightForeArm", "loc")], 0.10 * FWD + 0.15 * UP)]
    for lab, dname, pins, off in cases:
        if not want(lab): continue
        for speed in (8.0, 15.0):
            dj = B.j(dname); reset(); a = R.joint_world()[0][dj]; X = a + off * m; n = max(4, int(np.linalg.norm(off * m) / MM / speed))
            pts = [a + (X - a) * (k + 1) / n for k in range(n)]
            rec = run_drag(dname, evs(pts, 0), pins=pinspec(pins), cap_ms=250.0)
            sm = summarize(rec, pin_shorts(pinspec(pins)))
            row = dict(case=lab, mm_per_event=speed, release_jump_mm=round(rec["release_jump_mm"], 2), release_jump_solver_mm=round(rec["release_jump_sol_mm"], 2), pending_at_release=rec["pending_at_release"],
                       release_info=rec["release_info"], release_ms=round(rec["release_ms"], 1), release_vs_exact=sm["release_vs_exact_mm"], shown_vs_exact=sm["shown_vs_exact"], pops=sm["pops"], miss=sm["miss_release_mm"])
            rows.append(row); log("RELMOVE", json.dumps(row))
    RES["relmove"] = rows


# ---------------------------------------------------------------------------------- pin switched OFF mid-drag: fade, creep, re-on, other toggles, release / Esc mid-fade
def t_fade():
    feet = [("footL", "both"), ("footR", "both")]; m = MM * 1000; rows = []; dj = B.j("RightHandTip")
    variants = OPT.get("fv", "still,moving,reon,other,release3,esc3").split(",")
    for where, off in [("in reach", 0.20 * FWD + 0.15 * UP), ("out of reach", 0.45 * FWD + 0.45 * UP)]:
        for jn, kd in [("Hips", "both"), ("Hips", "loc"), ("LeftHand", "both"), ("Spine1", "loc"), ("LeftLeg", "loc")]:
            for var in variants:
                lab = "%s | %s %s | %s" % (where, jn, kd, var)
                if not want(where): continue
                reset(); a = R.joint_world()[0][dj]; X = a + off * m
                pins = pinspec(feet + [(jn, kd)])
                base = evs(smooth(a, X, 40), 300) + [("mv", X, "still")]
                kt = 41
                if var == "still": ev = base + [("pause", 2000)]
                elif var == "moving": ev = base + evs(smooth(X, X + 0.12 * RIGHT * m, 40), 1500)
                elif var == "reon": ev = base + [("pause", 100)] + [("mv", X, "still")] + [("pause", 1500)]
                elif var == "other": ev = base + [("pause", 100)] + [("mv", X, "still")] + [("pause", 1500)]
                else: ev = base + [("pause", 100)]          # release3 / esc3: let go about 100 ms (3 calls) into the fade
                mid = {kt: (lambda s, jn=jn: s.clear_pin(B.n(jn)))}
                if var == "reon": mid[kt + 2] = (lambda s, jn=jn, kd=kd: s.set_pin(B.n(jn), kd))
                if var == "other": mid[kt + 2] = (lambda s: s.set_pin(B.n("LeftForeArm"), "loc"))
                rec = run_drag("RightHandTip", ev, pins=pins, mid=mid, cap_ms=250.0, exact=False, action_at_release=("cancel" if var == "esc3" else None))
                fr = rec["frames"]; f_t = next(f for f in range(len(fr["kind"])) if fr["toggled"][f]) if any(fr["toggled"]) else None
                tl = rec["tl"]; t_tog = tl[[q for q in range(len(tl)) if tl[q][1] == kt][0]][0]
                after = list(range(f_t, len(fr["kind"]))) if f_t is not None else []
                jumps = [fr["jump"][f] for f in after]; djm = [fr["djmove"][f] for f in after]
                mv_after = [f for f in after if fr["jump"][f] > 0.5]
                row = dict(where=where, joint=jn, kind=kd, variant=var, frames_after=len(after), first_frames=[round(x, 2) for x in jumps[:8]], max_frame_mm=round(max(jumps, default=0), 2),
                           max_frame_joint=(fr["jumpj"][after[int(np.argmax(jumps))]] if jumps else None), total_creep_mm=round(float(sum(jumps)), 1),
                           last_move_ms_after_toggle=round(max([fr["t1"][f] - t_tog for f in mv_after], default=0.0), 1), pending_calls=int(sum(fr["pending"][f] for f in after)),
                           pops=len(pops(fr)), slip_max=round(max(fr["slip"]), 2))
                if var == "esc3": row["cancel_mesh_mm"] = round(rec["cancel_mesh_mm"], 4)
                else: row.update(release_jump_mm=round(rec["release_jump_mm"], 2), miss_release=round(rec["miss_release_mm"], 1), fading_at_release=None)
                rows.append(row); log("FADE", json.dumps(row))
    RES["fade"] = rows


# ---------------------------------------------------------------------------------- carry modes: four kinds of trunk drag, measured and captured for pictures
def t_carry():
    m = MM * 1000; rows = []; feet = [("footL", "both"), ("footR", "both")]
    cases = [("C1 hips sideways 300, L hand pinned", "Hips", [("handL", "both")], [0.30 * RIGHT]),
             ("C2 crouch: hips down 300, feet pinned", "Hips", feet, [-0.30 * UP + 0.05 * FWD]),
             ("C3 chest forward-down 250, feet pinned", "Spine2", feet, [0.25 * FWD - 0.12 * UP]),
             ("C4 hips arc (rotate-like), feet pinned", "Hips", feet, [0.10 * RIGHT + 0.06 * FWD - 0.05 * UP, 0.0 * RIGHT + 0.10 * FWD - 0.08 * UP, -0.10 * RIGHT + 0.06 * FWD - 0.05 * UP]),
             ("C5 chest arc sideways, hips+feet pinned", "Spine2", feet + [("Hips", "both")], [0.12 * RIGHT - 0.04 * UP, 0.10 * FWD - 0.06 * UP, -0.12 * RIGHT - 0.04 * UP])]
    for lab, dname, pins, offs in cases:
        if not want(lab.split()[0]): continue
        reset(); dj = B.j(dname); a = R.joint_world()[0][dj]; X0 = mesh_world()
        pts = []; cur = a
        for o in offs: pts += smooth(cur, a + o * m, 40); cur = a + o * m
        back = smooth(cur, a, 50)
        rec = run_drag(dname, evs(pts, 400), pins=pinspec(pins), cap_ms=250.0, exact=False); sm = summarize(rec, pin_shorts(pinspec(pins)))
        P0, P1, D0, D1 = rec["P0"], rec["P1"], rec["D0"], rec["D1"]; C = B.j("Spine2")
        vs = lambda s: round(float(rot_angle_deg(D1[C].T @ D1[B.j(s)], D0[C].T @ D0[B.j(s)])), 1)
        hh = lambda s: round(float((P1[B.j(s)] - P0[B.j(s)]) @ UP / MM), 1)
        row = dict(case=lab, carry=getattr(SOLV, "carry_mode", "-"), chest_tilt_deg=round(float(rot_angle_deg(D1[C], D0[C])), 1), free_arm_vs_chest_deg=dict(R_upper=vs("RightArm"), L_upper=vs("LeftArm")),
                   head_vs_chest_deg=vs("Head"), hand_height_mm=dict(R=hh("RightHandTip"), L=hh("LeftHandTip")), hand_moved_mm=dict(R=round(float(np.linalg.norm(P1[B.j("RightHandTip")] - P0[B.j("RightHandTip")]) / MM), 1), L=round(float(np.linalg.norm(P1[B.j("LeftHandTip")] - P0[B.j("LeftHandTip")]) / MM), 1)),
                   slip_max=sm["slip_max_mm"], slip_release=sm["slip_release_mm"], miss=sm["miss_release_mm"], pops=sm["pops"], pops_in_reach=sm["pops_in_reach"], pop_max=sm["pop_max_mm"], lim=sm["lim_max_deg"],
                   twitch=sm["twitch_max_mm"], step_ms=sm["step_ms"], lag=sm["lag_ms"])
        CAPS["carry_%s" % lab.split()[0]] = dict(X0=X0, X1=mesh_world(), P1=P1 / m, target=pts[-1] / m)
        # same mouse point, same pose: drive back to the press point in the same drag (second session), compare with the press pose
        reset(); rec2 = run_drag(dname, evs(pts, 200) + evs(back, 400), pins=pinspec(pins), cap_ms=250.0, exact=False)
        row["back_at_press_mm"] = round(jmm(rec2["P1"], rec2["P0"]), 2); row["back_pops"] = len(pops(rec2["frames"]))
        rows.append(row); log("CARRY", json.dumps(row))
    RES["carry"] = rows


# ---------------------------------------------------------------------------------- near-straight arm: the elbow swing (the builder's cross test kind), hips pinned and 4 pins
def t_cross():
    m = MM * 1000; rows = []; feet = [("footL", "both"), ("footR", "both")]
    p, sh, tip, L, el, fl, floor = geo()
    for lab, pins, dirv, f0, f1 in [("fwd+up, hips pinned", [("Hips", "both")], unit(FWD + 0.6 * UP), 0.85, 1.10), ("fwd, 4 pins", feet + [("Hips", "both"), ("handL", "both")], unit(FWD + 0.1 * UP + 0.1 * RIGHT), 0.85, 1.10),
                                    ("side-up, hips pinned", [("Hips", "both")], unit(RIGHT + 0.8 * UP), 0.85, 1.10), ("down-fwd, feet pinned", feet, unit(FWD - 0.8 * UP), 0.85, 1.12)]:
        for stepmm in (0.5, 2.5, 6.0):
            if not want(lab): continue
            reset(); a = R.joint_world()[0][B.j("RightHandTip")]
            X0_ = sh + f0 * L * dirv; X1_ = sh + f1 * L * dirv
            pre = smooth(a, X0_, 40); n = max(4, int(np.linalg.norm(X1_ - X0_) / MM / stepmm)); cr = [X0_ + (X1_ - X0_) * (k + 1) / n for k in range(n)]
            rec = run_drag("RightHandTip", evs(pre, 300) + evs(cr, 300), pins=pinspec(pins), cap_ms=250.0, exact=False)
            fr = rec["frames"]; k0 = len(pre)
            fs = [f for f in range(len(fr["kind"])) if fr["tk"][f] >= k0]
            el_j = B.j("RightForeArm")
            elm = [float(np.linalg.norm(fr["Psol"][f][el_j] - fr["Psol"][f - 1][el_j]) / MM) for f in fs]
            pp_ = [q for q in pops(fr) if q["f"] in fs]
            row = dict(case=lab, step_mm=stepmm, n=n, elbow_frame_max_mm=round(max(elm, default=0), 1), pops=len(pp_), pops_in_reach=sum(1 for q in pp_ if q["where"] == "in reach"), pop_max=max([q["mm"] for q in pp_], default=0),
                       miss_end=round(rec["miss_release_mm"], 2), hand_to_mouse_at_f1=round(fr["miss"][-1], 2), reach_ratio_end=round(float(np.linalg.norm(rec["P1"][B.j("RightHandTip")] - rec["P1"][B.j("RightArm")]) / ARM_LEN["Right"]), 4))
            rows.append(row); log("CROSS", json.dumps(row))
    RES["cross"] = rows


# ---------------------------------------------------------------------------------- do no harm (touch, cancel while pending / mid-fade / during polish, keyed frames, repeat)
def t_harm():
    feet = [("footL", "both"), ("footR", "both")]; m = MM * 1000; out = {}; sc = bpy.context.scene
    rows = []
    for dname, pins in [("RightHandTip", []), ("RightHandTip", [("Hips", "both")]), ("Hips", feet), ("HeadTop", feet), ("LeftFoot", [])]:
        reset(); dj = B.j(dname); Xs = mesh_world(); a = R.joint_world()[0][dj]; nk0 = R.count_keys()
        rec = run_drag(dname, [("mv", a.copy(), "main")] * 6 + [("pause", 400)], pins=pinspec(pins), exact=False, cap_ms=250.0)
        after = float(np.linalg.norm(mesh_world() - Xs, axis=1).max() * 1e3)
        rows.append(dict(dragged=dname, pins=[x[0] for x in pins], mesh_after_mm=round(after, 4), keys_added=R.count_keys() - nk0, polish_calls=rec["frames"]["kind"].count("polish")))
        log("TOUCH", rows[-1])
    out["touch"] = rows
    rows = []
    for dname, pins, off in [("RightHandTip", [("Hips", "both")], 0.3 * UP + 0.3 * FWD), ("RightHandTip", [], 0.6 * FWD + 0.2 * UP), ("Hips", feet, -0.12 * UP + 0.06 * FWD), ("HeadTop", feet + [("Hips", "both")], 0.10 * FWD - 0.12 * UP)]:
        for how in ("pending jump", "mid-fade", "during polish"):
            reset(); dj = B.j(dname); a = R.joint_world()[0][dj]
            if how == "pending jump": ev = evs(smooth(a, a + off * m, 10), 0) + [("mv", a + 1.6 * off * m, "jump")]; mid = None; prs = pinspec(pins)
            elif how == "mid-fade": ev = evs(smooth(a, a + off * m, 10), 0) + [("pause", 40)]; mid = {9: (lambda s: s.clear_pin(B.n("LeftFoot")))}; prs = pinspec(pins + [("footL", "both")])
            else: ev = evs(smooth(a, a + off * m, 10), 0) + [("pause", 45)]; mid = None; prs = pinspec(pins)
            rec = run_drag(dname, ev, pins=prs, mid=mid, exact=False, action_at_release="cancel")
            fr = rec["frames"]
            rows.append(dict(dragged=dname, how=how, pending_last=fr["pending"][-1], last_kind=fr["kind"][-1], fading=len(getattr(rec["sess"], "fading", [])), cancel_mesh_mm=round(rec["cancel_mesh_mm"], 4)))
            log("CANCEL", rows[-1])
    out["cancel"] = rows
    rows = []
    for dname, pins, off in [("RightHandTip", [("Hips", "both")], 0.3 * UP + 0.3 * FWD), ("Hips", feet, -0.12 * UP + 0.06 * FWD), ("HeadTop", feet + [("Hips", "both")], 0.10 * FWD - 0.12 * UP)]:
        res = []
        for rep in range(3):
            reset(); dj = B.j(dname); a = R.joint_world()[0][dj]; rng = np.random.default_rng(5); ev = hand_events(a, [a + off * m], rng, jump_p=1.0)
            rec = run_drag(dname, ev, pins=pinspec(pins), exact=False, cap_ms=250.0); res.append(mesh_world())
        rows.append(dict(dragged=dname, repeat2_vs_1_mm=round(float(np.linalg.norm(res[1] - res[0], axis=1).max() * 1e3), 4), repeat3_vs_1_mm=round(float(np.linalg.norm(res[2] - res[0], axis=1).max() * 1e3), 4)))
        log("REPEAT", rows[-1])
    out["repeat"] = rows
    rows = []; items = R.plan(MODE); ctr = [it[0] for it in items]; FR = list(range(1, 41))
    def build():
        rng = np.random.default_rng(7); reset(); sc.frame_set(1)
        for f in (1, 11, 21, 31):
            for c in ctr:
                pb_ = R.pb[c]; e = rng.uniform(-0.25, 0.25, 3); q = __import__("mathutils").Euler(e, 'XYZ').to_quaternion()
                if pb_.rotation_mode == 'QUATERNION': pb_.rotation_quaternion = q
                elif pb_.rotation_mode == 'AXIS_ANGLE': ax, an = q.to_axis_angle(); pb_.rotation_axis_angle = (an, *ax)
                else: pb_.rotation_euler = q.to_euler(pb_.rotation_mode)
                rp = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(pb_.rotation_mode, "rotation_euler")
                pb_.keyframe_insert("location", frame=f, group=c); pb_.keyframe_insert(rp, frame=f, group=c)
        R.reset_pose(None); sc.frame_set(1); R.vl.update()
    def frames():
        o = {}
        for g in FR: sc.frame_set(g); o[g] = mesh_world()
        return o
    for f, dname, pins, off, how in [(16, "RightHandTip", [("Hips", "both")], 0.2 * UP + 0.2 * FWD, "hand path, polish"), (16, "RightHandTip", [("Hips", "both")], 0.5 * UP + 0.4 * FWD, "jump, release pending"),
                                     (11, "Hips", feet + [("handL", "both")], -0.1 * UP + 0.05 * FWD, "release mid-fade")]:
        build(); A0 = frames(); sc.frame_set(f); R.vl.update(); dj = B.j(dname); a = R.joint_world()[0][dj]
        if how.startswith("hand path"): rec = run_drag(dname, evs(smooth(a, a + off * m, 30), 300), pins=pinspec(pins), exact=False, cap_ms=250.0)
        elif how.startswith("jump"): rec = run_drag(dname, [("mv", a + off * m, "jump")], pins=pinspec(pins), exact=False, cap_ms=250.0)
        else: rec = run_drag(dname, evs(smooth(a, a + off * m, 10), 0) + [("pause", 50)], pins=pinspec(pins), mid={9: (lambda s: s.clear_pin(B.n("LeftHand")))}, exact=False, cap_ms=250.0)
        n = R.key_controls(rec["sess"].controls, f, switch_props=False); A1 = frames(); ch = {g: float(np.linalg.norm(A1[g] - A0[g], axis=1).max() * 1e3) for g in FR}
        rows.append(dict(frame=f, dragged=dname, how=how, pending_at_release=rec["pending_at_release"], keys=n, at_drag_frame_mm=round(ch[f], 1), keyed_frames_mm={g: round(ch[g], 4) for g in (1, 11, 21, 31) if g != f},
                         after_last_key_max=round(max(ch[g] for g in range(32, 41)), 4)))
        log("KEYED", rows[-1])
    out["keyed"] = rows
    RES["harm"] = out


# ---------------------------------------------------------------------------------- old solver unchanged: move_world + write_step along fixed paths (run with solver=old on v5.2 and v5.3 code, compare P)
def t_oldsolver():
    feet = [("footL", "both"), ("footR", "both")]; m = MM * 1000; rows = []
    cases = [("hand | hips", "RightHandTip", [("Hips", "both")], 0.30 * FWD + 0.20 * UP), ("hand | feet", "RightHandTip", feet, 0.45 * FWD + 0.10 * UP), ("hips | feet", "Hips", feet, -0.20 * UP + 0.08 * FWD),
             ("head | feet+hips", "HeadTop", feet + [("Hips", "both")], 0.12 * FWD - 0.15 * UP), ("foot | foot", "LeftFoot", [("footR", "both")], 0.30 * FWD + 0.20 * UP), ("elbow | feet", "RightForeArm", feet, 0.15 * UP + 0.10 * FWD),
             ("hand | 0 pins", "RightHandTip", [], 0.40 * FWD + 0.30 * UP), ("chest | feet", "Spine2", feet, 0.20 * FWD)]
    for lab, dname, pins, off in cases:
        reset(); dj = B.j(dname); a = R.joint_world()[0][dj]; pose = R.read_pose()[0]
        sess = pp.DragSession(R, SOLV, MODE, pinned=[]).press(pose.copy(), dj, pin_specs=pinspec(pins), locks=[], authored=False)
        Ps = []
        for t in smooth(a, a + off * m, 20): sess.move_world(R.to_world(t)); sess.write_step(); Ps.append(np.asarray(sess.pose.P, float).copy())
        sess.release(); P1 = R.joint_world()[0]
        rows.append(dict(case=lab, P_moves=np.array(Ps) / MM, P1=P1 / MM)); log("OLD", lab, "miss %.3f" % (np.linalg.norm(P1[dj] - (a + off * m)) / MM))
    RES["oldsolver"] = [dict(case=r["case"], P_moves=r["P_moves"].tolist(), P1=r["P1"].tolist()) for r in rows]


# ---------------------------------------------------------------------------------- VAR: why the rig cannot follow / why a pin is captured away from the rig (per drag: press and end analysis)
def t_diag():
    rows = []
    for ti, (name, drags) in enumerate(tasks()):
        if not want(name.split()[0]): continue
        reset(); out = []
        for di, dg in enumerate(drags):
            rng = np.random.default_rng(1000 * ti + 10 * di); dj = B.j(dg["j"]); a = R.joint_world()[0][dj]
            ev = hand_events(a, dg["to"], rng, bulge=0.0, jump_p=0.35); pins = pinspec(dg.get("pins", []))
            Pr, Dr = R.joint_world(); pc = R.read_pose(clamp=True)[0]; pu = R.read_pose(clamp=False)[0]
            dpos = np.linalg.norm(pc.P - Pr, axis=1) / MM; clampdeg = [(S.names[i], round(float(rot_angle_deg(pc.W[i], pu.W[i])), 1)) for i in range(S.N) if NOT_END[i] and rot_angle_deg(pc.W[i], pu.W[i]) > 0.5]
            unclamped_dpos = np.linalg.norm(pu.P - Pr, axis=1) / MM
            rec = run_drag(dg["j"], ev, pins=pins, cap_ms=250.0, exact=False)
            sess = rec["sess"]; Ps = np.asarray(sess.pose.P, float); Pg, Dg = R.joint_world(); gap = np.linalg.norm(Pg - Ps, axis=1) / MM
            rot = [(S.names[i], round(float(rot_angle_deg(Dg[i], sess.pose.W[i])), 1)) for i in range(S.N) if NOT_END[i] and rot_angle_deg(Dg[i], sess.pose.W[i]) > 1.0]
            top = [(S.names[i], round(float(gap[i]), 1)) for i in np.argsort(-gap)[:5] if gap[i] > 0.5]
            row = dict(task=name[:3], drag=di, dragged=dg["j"], press_read_vs_rig_mm=round(float(dpos.max()), 2), press_worst=S.names[int(np.argmax(dpos))], press_unclamped_vs_rig_mm=round(float(unclamped_dpos.max()), 2),
                       clamped_joints_deg=clampdeg, end_gap_top=top, end_rot_diff_deg=rot[:8], pins=[x["joint"] for x in pins])
            out.append(row); log("DIAG", json.dumps(row))
        rows.append(dict(task=name, drags=out))
    RES["diag"] = rows


# ---------------------------------------------------------------------------------- REVIEW: own blind task set (designed by the reviewer, never used for map tuning)
def blind_tasks():
    p, sh, tip, L, el, fl, floor = geo(); m = MM * 1000.0
    F, U, Rt, Lt = FWD, UP, RIGHT, LEFT
    feet = [("footL", "both"), ("footR", "both")]
    shL = p("LeftArm")
    return [
        ("U01 hand to mouth, then to the other ear", [
            dict(j="RightHandTip", to=[p("Head") + (0.11 * F - 0.03 * U) * m], pins=feet),
            dict(j="RightHandTip", to=[p("Head") + (0.08 * Lt + 0.03 * F + 0.02 * U) * m], pins=feet)]),
        ("U02 hand behind the back", [
            dict(j="RightHandTip", to=[p("Hips") + (-0.16 * F + 0.06 * Rt) * m], pins=feet),
            dict(j="RightHandTip", to=[p("Spine1") + (-0.16 * F + 0.02 * Rt) * m], pins=feet)]),
        ("U03 kick forward-up, then set down", [
            dict(j="RightFoot", to=[p("RightFoot") + (0.40 * F + 0.35 * U) * m], pins=[("footL", "both")]),
            dict(j="RightFoot", to=[p("RightFoot") + (0.25 * F + 0.02 * U) * m], pins=[("footL", "both")])]),
        ("U04 left hand high, then over the head", [
            dict(j="LeftHandTip", to=[shL + 0.95 * L * unit(U + 0.2 * Lt)], pins=feet),
            dict(j="LeftHandTip", to=[p("Head") + (0.45 * U + 0.25 * Rt) * m], pins=feet)]),
        ("U05 hips+feet pinned: shoulders twist", [
            dict(j="LeftShoulder", to=[p("LeftShoulder") + (0.15 * F + 0.03 * Rt) * m], pins=feet + [("Hips", "both")]),
            dict(j="RightShoulder", to=[p("RightShoulder") + (-0.12 * F) * m], pins=feet + [("Hips", "both")])]),
        ("U06 lunge", [
            dict(j="LeftFoot", to=[p("LeftFoot") + (0.45 * F + 0.10 * U) * m], pins=[("footR", "both")]),
            dict(j="LeftFoot", to=[p("LeftFoot") + (0.45 * F + 0.0 * U) * m], pins=[("footR", "both")]),
            dict(j="Hips", to=[p("Hips") + (0.20 * F - 0.25 * U) * m], pins=feet)]),
        ("U07 elbow pinned at rest: hand sweeps", [
            dict(j="RightHandTip", to=[el + 0.9 * fl * unit(F), el + 0.9 * fl * unit(F + U), el + 0.9 * fl * unit(0.6 * F + 0.5 * U - 0.4 * Rt), el + 0.9 * fl * unit(0.3 * F - 0.6 * U)], pins=feet + [("RightForeArm", "loc")])]),
        ("U08 feet+hips pinned: head turns left, then right", [
            dict(j="HeadTop", to=[p("HeadTop") + (0.10 * Lt + 0.05 * F) * m], pins=feet + [("Hips", "both")]),
            dict(j="HeadTop", to=[p("HeadTop") + (0.10 * Rt + 0.05 * F) * m], pins=feet + [("Hips", "both")])]),
    ]


def t02x_tasks():
    """REVIEW: T02 as the tester ran it, then a small next drag (left hand 30 mm up, hips pinned): what the next press does after the unfollowed spine twist"""
    T = [t for t in tasks() if t[0].startswith("T02")][0]; p = B.p; m = MM * 1000.0
    nxt = dict(j="LeftHandTip", to=[None], pins=[("Hips", "both")], rel=0.03 * UP * m)
    if OPT.get("x02more"):   # REVIEW: does the figure recover after the unfollowed spine twist? three more, different drags
        nxt = [nxt, dict(j="Hips", to=[None], pins=[("footL", "both"), ("footR", "both")], rel=(-0.05 * UP + 0.03 * FWD) * m),
               dict(j="RightHandTip", to=[None], pins=[("footL", "both"), ("footR", "both")], rel=(0.05 * FWD - 0.05 * UP) * m),
               dict(j="HeadTop", to=[None], pins=[("footL", "both"), ("footR", "both")], rel=(0.04 * FWD) * m)]
        return [("X02 " + T[0], T[1] + nxt)]
    return [("X02 " + T[0], T[1] + [nxt])]


def ctl_report():
    """REVIEW: the written controls as they end: quaternion length, rotation angle (deg), w < 0 (the other cover), locations"""
    out = []
    for c in sorted(set(it[0] for it in R.plan(MODE))):
        pb_ = R.pb[c]
        if pb_.rotation_mode == 'QUATERNION':
            q = pb_.rotation_quaternion; out.append(dict(c=c, qlen=round(q.magnitude, 6), ang=round(math.degrees(2 * math.acos(min(1.0, abs(q.w) / max(q.magnitude, 1e-12)))), 1), wneg=bool(q.w < 0), loc_mm=round(pb_.location.length * 1000, 1)))
    return out


def t_long():
    """REVIEW: one long session: 30 drags in a row (no reset), pins change with every drag kind; per press: read clamp loss (press read vs rig), pin capture offset, unfollowed; at the end the controls"""
    feet = [("footL", "both"), ("footR", "both")]; rng = np.random.default_rng(int(OPT.get("seed", 11))); rows = []
    kinds = [("RightHandTip", feet), ("LeftHandTip", feet + [("Hips", "both")]), ("Hips", feet), ("LeftFoot", [("footR", "both")]), ("HeadTop", feet + [("Hips", "both")]),
             ("Spine2", feet), ("RightForeArm", feet), ("RightFoot", [("footL", "both")]), ("LeftHandTip", [("Hips", "both")]), ("RightHandTip", feet + [("RightForeArm", "loc")])]
    reset(); X0 = mesh_world(); Pst = R.joint_world()[0].copy()
    for k in range(int(OPT.get("ndrag", 30))):
        dname, pins = kinds[k % len(kinds)]; dj = B.j(dname)
        d = rng.normal(size=3); d /= np.linalg.norm(d); r = rng.uniform(0.08, 0.25)
        if dname in ("LeftFoot", "RightFoot"): d = d + 0.8 * UP; d /= np.linalg.norm(d); r = rng.uniform(0.08, 0.2)
        tgt = REST_P[dj] + r * d * MM * 1000
        Pr = R.joint_world()[0]; pc = R.read_pose(clamp=True)[0]; loss = float((np.linalg.norm(pc.P - Pr, axis=1) / MM).max())
        ev = hand_events(Pr[dj], [tgt], rng, jump_p=0.35)
        rec = run_drag(dname, ev, pins=pinspec(pins), cap_ms=250.0, exact=False); sm = summarize(rec, pin_shorts(pinspec(pins)))
        rows.append(dict(k=k, dragged=dname, press_clamp_loss_mm=round(loss, 2), cap_off=sm["cap_off_mm"], unf=sm["unfollowed_moves"], gap_p95=sm["gap_mm"]["p95"], pops=sm["pops"], pops_in=sm["pops_in_reach"], pop_max=sm["pop_max_mm"],
                         slip=sm["slip_max_mm"], miss=sm["miss_release_mm"], lim=sm["lim_max_deg"]))
        log("LONG", json.dumps(rows[-1]))
    Pe = R.joint_world()[0]; pc = R.read_pose(clamp=True)[0]
    RES["long"] = dict(rows=rows, end_clamp_loss_mm=round(float((np.linalg.norm(pc.P - Pe, axis=1) / MM).max()), 2), controls=ctl_report())
    CAPS["long"] = dict(X0=X0, X1=mesh_world(), P0=Pst / MM / 1000.0, P1=Pe / MM / 1000.0, target=np.zeros(3))
    log("LONGEND", json.dumps({k: v for k, v in RES["long"].items() if k != "rows"})[:3000])


def t_handstart():
    """REVIEW: a start pose made by hand with the rig's own controls (incl. the hips/shoulders controls the map does not write, and limb roll), then press-read error and two drags"""
    feet = [("footL", "both"), ("footR", "both")]; from mathutils import Euler; rows = []
    hand = {"hips": (0.10, 0.35, 0.05), "shoulders": (0.15, -0.30, 0.10), "fk_arm_R.001": (0.4, 0.6, 0.3), "fk_arm_R.002": (0.9, 0.0, 0.0), "fk_arm_R.003": (0.2, 0.5, 0.1),
            "fk_arm_L.001": (-0.3, -0.5, -0.4), "fk_leg_L.001": (-0.4, 0.4, 0.1), "fk_leg_L.002": (0.6, 0.0, 0.0), "fk_leg_R.001": (0.1, -0.35, 0.0), "neck": (0.1, 0.2, 0.0), "head": (0.0, 0.3, 0.1)}
    hand = {c: v for c, v in hand.items() if c in R.pb}
    for variant in ("limbs_only", "with_hips_shoulders"):
        reset()
        for c, e in hand.items():
            if variant == "limbs_only" and c in ("hips", "shoulders"): continue
            R.pb[c].rotation_quaternion = Euler(e, 'XYZ').to_quaternion()
        R.vl.update(); X0 = mesh_world(); Pr, Dr = R.joint_world(); pc = R.read_pose(clamp=True)[0]; pu = R.read_pose(clamp=False)[0]
        loss = np.linalg.norm(pc.P - Pr, axis=1) / MM
        cl = [(S.names[i], round(float(rot_angle_deg(pc.W[i], pu.W[i])), 1)) for i in range(S.N) if NOT_END[i] and rot_angle_deg(pc.W[i], pu.W[i]) > 0.5]
        keep = {c: tuple(round(x, 5) for x in R.pb[c].rotation_quaternion) for c in ("hips", "shoulders") if c in R.pb}
        dr = []
        for dname, pins, off in [("RightHandTip", [("Hips", "both")], 0.15 * FWD + 0.10 * UP), ("Hips", feet, -0.10 * UP + 0.05 * FWD)]:
            a = R.joint_world()[0][B.j(dname)]; rng = np.random.default_rng(3)
            rec = run_drag(dname, hand_events(a, [a + off * MM * 1000], rng), pins=pinspec(pins), cap_ms=250.0, exact=False); sm = summarize(rec, pin_shorts(pinspec(pins)))
            dr.append(dict(dragged=dname, cap_off=sm["cap_off_mm"], unf=sm["unfollowed_moves"], gap_p95=sm["gap_mm"]["p95"], pops=sm["pops"], pop_max=sm["pop_max_mm"], slip=sm["slip_max_mm"], miss=sm["miss_release_mm"], free=sm["free_moved_mm"], free_worst=sm["free_worst"]))
        kept = {c: (tuple(round(x, 5) for x in R.pb[c].rotation_quaternion) == v) for c, v in keep.items()}
        rows.append(dict(variant=variant, press_clamp_loss_mm=round(float(loss.max()), 2), loss_worst=S.names[int(np.argmax(loss))], clamped_deg=cl, drags=dr, unwritten_controls_kept=kept))
        CAPS["hand_%s" % variant] = dict(X0=X0, X1=mesh_world(), P0=Pr / MM / 1000.0, P1=R.joint_world()[0] / MM / 1000.0, target=np.zeros(3))
        log("HANDSTART", json.dumps(rows[-1]))
    RES["handstart"] = rows


def t_keyplay():
    """REVIEW: auto key through the kit's key path: pose + key at frame 1, pose + key at frame 20; mesh at 1 and 20 vs as posed; in between vs the straight blend of the two (flip check)"""
    feet = [("footL", "both"), ("footR", "both")]; sc = bpy.context.scene; out = {}
    reset(); sc.frame_set(1); R.vl.update()
    a = R.joint_world()[0][B.j("RightHandTip")]; rng = np.random.default_rng(4)
    rec = run_drag("RightHandTip", hand_events(a, [a + (0.25 * FWD + 0.30 * UP + 0.10 * RIGHT) * MM * 1000], rng), pins=pinspec([("Hips", "both")]), cap_ms=250.0, exact=False)
    n1 = R.key_controls(rec["sess"].controls, 1, switch_props=False); M1 = mesh_world()
    sc.frame_set(20); R.vl.update()
    a = R.joint_world()[0][B.j("Hips")]
    rec2 = run_drag("Hips", hand_events(a, [a + (-0.20 * UP + 0.10 * FWD + 0.08 * RIGHT) * MM * 1000], rng), pins=pinspec(feet), cap_ms=250.0, exact=False)
    a = R.joint_world()[0][B.j("LeftHandTip")]
    rec3 = run_drag("LeftHandTip", hand_events(a, [a + (0.30 * FWD + 0.25 * UP - 0.15 * RIGHT) * MM * 1000], rng), pins=pinspec(feet), cap_ms=250.0, exact=False)
    n20 = R.key_controls(list(set(rec2["sess"].controls) | set(rec3["sess"].controls)), 20, switch_props=False); M20 = mesh_world()
    res = {}
    for f in range(1, 21):
        sc.frame_set(f); X = mesh_world(); t = (f - 1) / 19.0
        res[f] = dict(vs_f1=round(float(np.linalg.norm(X - M1, axis=1).max() * 1e3), 3), vs_f20=round(float(np.linalg.norm(X - M20, axis=1).max() * 1e3), 3),
                      vs_blend=round(float(np.linalg.norm(X - ((1 - t) * M1 + t * M20), axis=1).max() * 1e3), 1))
    out = dict(keys1=n1, keys20=n20, frame1_vs_posed_mm=res[1]["vs_f1"], frame20_vs_posed_mm=res[20]["vs_f20"], inbetween_vs_blend_max_mm=max(r["vs_blend"] for f, r in res.items() if 1 < f < 20), per_frame=res, controls_end=ctl_report())
    sc.frame_set(10); CAPS["keyplay_f10"] = dict(X0=M1, X1=mesh_world(), P0=np.zeros((S.N, 3)), P1=R.joint_world()[0] / MM / 1000.0, target=np.zeros(3))
    RES["keyplay"] = out; log("KEYPLAY", json.dumps({k: v for k, v in out.items() if k not in ("per_frame", "controls_end")}))


def t_ikswitch():
    """REVIEW (Rig Creator only): pose in FK with the tool, then do what the add-on's IK/FK switch drives (the influence of the rot_* 'Copy Transforms.001' constraints to the ik_* bones) WITHOUT any snap;
    measure the jump; then drag again with the limb in IK (does the tool notice?)."""
    feet = [("footL", "both"), ("footR", "both")]; ob = R.ob; out = {}
    try:
        gp = ob["RGC_Armature_GrupsProps"][0]; out["stored_props"] = {k: (float(gp[k]) if isinstance(gp[k], (int, float)) else str(gp[k])) for k in gp.keys() if ("ik" in k.lower() or "fk" in k.lower() or "snap" in k.lower())}
    except Exception as e: out["stored_props"] = "not readable: %r" % e
    reset(); rng = np.random.default_rng(6)
    a = R.joint_world()[0][B.j("RightHandTip")]
    run_drag("RightHandTip", hand_events(a, [a + (0.30 * FWD + 0.25 * UP) * MM * 1000], rng), pins=pinspec([("Hips", "both")]), cap_ms=250.0, exact=False)
    a = R.joint_world()[0][B.j("LeftFoot")]
    run_drag("LeftFoot", hand_events(a, [a + (0.30 * FWD + 0.15 * UP) * MM * 1000], rng), pins=pinspec([("footR", "both")]), cap_ms=250.0, exact=False)
    R.vl.update(); X0 = mesh_world(); hw = lambda n: np.array(ob.matrix_world @ R.pb[n].tail); h0 = hw("def_hand_R"); f0 = hw("def_feet_L.001") if "def_feet_L.001" in R.pb else None
    cons = []
    for n in ("rot_arm_R.001", "rot_arm_R.002", "rot_arm_R.003", "rot_leg_L.001", "rot_leg_L.002", "rot_leg_L.003", "rot_leg_L.004"):
        if n in R.pb:
            for c in R.pb[n].constraints:
                if c.type == 'COPY_TRANSFORMS' and c.subtarget.startswith("ik_"): cons.append((n, c.name, c.influence)); c.influence = 1.0
    R.vl.update(); X1 = mesh_world()
    out["switched"] = [(n, cn, round(v, 3)) for n, cn, v in cons]; out["influence_after_update"] = [round(R.pb[n].constraints[cn].influence, 3) for n, cn, v in cons]
    out["mesh_jump_mm"] = round(float(np.linalg.norm(X1 - X0, axis=1).max() * 1e3), 1); out["hand_R_jump_mm"] = round(float(np.linalg.norm(hw("def_hand_R") - h0) * 1e3), 1)
    if f0 is not None: out["foot_L_jump_mm"] = round(float(np.linalg.norm(hw("def_feet_L.001") - f0) * 1e3), 1)
    CAPS["ikswitch"] = dict(X0=X0, X1=X1, P0=np.zeros((S.N, 3)), P1=R.joint_world()[0] / MM / 1000.0, target=np.zeros(3))
    # the tool used again with the arm in IK
    a = R.joint_world()[0][B.j("RightHandTip")]
    rec = run_drag("RightHandTip", hand_events(a, [a + (-0.15 * FWD - 0.20 * UP) * MM * 1000], rng), pins=pinspec([("Hips", "both")]), cap_ms=250.0, exact=False); sm = summarize(rec, pin_shorts(pinspec([("Hips", "both")])))
    out["drag_in_ik"] = dict(miss=sm["miss_release_mm"], unf=sm["unfollowed_moves"], gap_p95=sm["gap_mm"]["p95"], gap_max=sm["gap_mm"]["max"], unfollowed=sm["unfollowed"][:4] if sm["unfollowed"] else None, dj_moved_mm=round(float(np.linalg.norm(rec["P1"][rec["dj"]] - rec["P0"][rec["dj"]]) / MM), 1))
    RES["ikswitch"] = out; log("IKSWITCH", json.dumps(out))


T = dict(long=t_long, handstart=t_handstart, keyplay=t_keyplay, ikswitch=t_ikswitch, diag=t_diag, oldsolver=t_oldsolver, tasks=t_tasks, revisit=t_revisit, relmove=t_relmove, fade=t_fade, carry=t_carry, cross=t_cross, harm=t_harm)
for t in TESTS:
    t0 = time.time()
    try: T[t]()
    except Exception as e:
        import traceback; traceback.print_exc(); RES.setdefault("errors", []).append("%s: %r" % (t, e))
    RES.setdefault("seconds", {})[t] = round(time.time() - t0, 1)
json.dump(RES, open(os.path.join(OUT, "r_%s_%s_%s.json" % (KIND, VER, TAG)), "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else (int(o) if isinstance(o, np.integer) else (float(o) if isinstance(o, np.floating) else (bool(o) if isinstance(o, np.bool_) else str(o)))))
if RAW: np.savez_compressed(os.path.join(OUT, "raw_%s_%s_%s.npz" % (KIND, VER, TAG)), **{"%s##%s" % (k, f): v for k, d in RAW.items() for f, v in d.items()})
if CAPS:
    arr = {}
    for key, c in CAPS.items():
        for f_, v in c.items(): arr["%s|%s" % (key, f_)] = np.asarray(v, np.float32)
    arr["FACES"] = FACES if FACES is not None else np.zeros((0, 3), int); arr["parent"] = S.parent; arr["names"] = np.array(S.names)
    np.savez_compressed(os.path.join(OUT, "caps_%s_%s_%s.npz" % (KIND, VER, TAG)), **arr)
log("DONE")
