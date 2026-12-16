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
import sys, os, json, math, time, bisect, hashlib
# REVIEW v6 (dh.py): copy of the builder's h6.py with (1) a SIMULATED clock (clock=sim, default): the kit's time.perf_counter is replaced; every Gauss-Newton iteration of the inner
# solver costs itms ms, every inner solve call ovms ms, every write-back round wbms ms; the window clock, the step budget, the sub-step estimate and the release cap all run on it,
# so the result does not depend on machine load (same code + same mouse path = same frames, bit for bit). clock=real gives the builder's window pattern (wall clock).
# (2) per frame: signed flexion of both elbows and knees (deg, negative = bent backwards past straight), the largest limit excess and its joint, (3) every pop listed.
HERE6 = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/")
CODE = os.environ["PUPPET_CODE"].replace("\\", "/")
for p_ in (HERE6, CODE + "/solver", CODE):
    if p_ not in sys.path: sys.path.insert(0, p_)
import bpy
import numpy as np
A = sys.argv[sys.argv.index("--") + 1:]
KIND, OUT, TESTS = A[0], A[1], A[2].split(",")
OPT = dict(a.split("=", 1) for a in A[3:] if "=" in a)
import puppet as pp
import solve_puppet as SPm
K1N = [0]   # RK1: calls of the level solve (solve_priority.level_solve) in the current drag; the module is imported lazily by the solver, so it is wrapped here when it exists
try:
    import solve_priority as _K1Pm
    _ls0 = _K1Pm.level_solve
    LST = []   # L1 (item 2): (ms, iterations) of every level solve call
    def _ls(*a, **k):
        K1N[0] += 1; t0_ = time.perf_counter(); o_ = _ls0(*a, **k); LST.append(((time.perf_counter() - t0_) * 1e3,   # L1 (item 2): wall time; the process CPU clock of Windows ticks in 15.6 ms steps, too coarse for one call. Noise is removed by reps= (element wise minimum over repeated identical runs)
 int(getattr(o_, "iters", 0)))); return o_
    _K1Pm.level_solve = _ls
except ImportError: pass
import scen5 as SC
from skel_gen import rot_angle_deg
assert os.path.dirname(os.path.abspath(pp.__file__)).replace("\\", "/").lower() == CODE.lower(), (pp.__file__, CODE)
assert os.path.dirname(os.path.abspath(SPm.__file__)).replace("\\", "/").lower() == (CODE + "/solver").lower(), (SPm.__file__, CODE)
KIT_SHA = {n: hashlib.sha256(open(f, "rb").read()).hexdigest()[:12] for n, f in (("puppet", pp.__file__), ("solve_puppet", SPm.__file__))}
CLOCK = OPT.get("clock", "sim"); IT_MS = float(OPT.get("itms", "0.5")); OV_MS = float(OPT.get("ovms", "1.0")); WB_MS = float(OPT.get("wbms", "1.5"))
class _Clk: t = 0.0
CLK = _Clk()
class _TShim:
    def __init__(self, inc): self.inc = inc
    def perf_counter(self): CLK.t += self.inc; return CLK.t
    def __getattr__(self, n): return getattr(time, n)
STATS = dict(inner_calls=0, inner_iters=0, inner_real_s=0.0, samples=[])
_inner_solve0 = SPm.PuppetSolver.solve
def _inner_solve(self, *a, **k):
    STATS["inner_calls"] += 1
    if CLOCK == "sim": CLK.t += OV_MS * 1e-3
    t0 = time.perf_counter(); o = _inner_solve0(self, *a, **k); dt = time.perf_counter() - t0; STATS["inner_real_s"] += dt
    STATS["inner_iters"] += int(getattr(o, "iters", 0))
    if len(STATS["samples"]) < 20000: STATS["samples"].append((round(dt * 1e3, 4), int(getattr(o, "iters", 0))))
    return o
SPm.PuppetSolver.solve = _inner_solve
if CLOCK == "sim":
    pp.time = _TShim(0.0); SPm.time = _TShim(IT_MS * 1e-3)
def now_ms(): return CLK.t * 1e3 if CLOCK == "sim" else time.perf_counter() * 1e3
os.makedirs(OUT, exist_ok=True)
TMP = os.environ.get("TEMP", OUT)
ONLY = OPT.get("only")
EXACT = OPT.get("exact", "0") != "0"
EV_MS, TICK_MS, QUIET_MS, COAL_MS = 16.7, 8.0, 30.0, 4.0
CAPTW = OPT.get("captw") == "1"; TW = []
MODE = OPT.get("mode", "fk")


def log(*a): print(*a, flush=True)


# V6 harness: one subject for every biped (plain / rigify / mixamo / cloudrig / arp / rigcreator): the short joint names are looked up in the map
if KIND == "plain":
    import plain5
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
    if OPT.get("automap") == "2":
        import automap
        mj = automap.auto_map(arm, meshes, "A")
    else: mj = plain5.auto_map(arm, meshes)
    mp = OUT + "/map_plain_%d.json" % os.getpid(); json.dump(mj, open(mp, "w"), indent=1)
else:
    mp = OPT["map"]
R = pp.Rig(mp, TMP); S = R.S; K = R.K
class Subj6(SC.Subject):
    def __init__(self, kind, S, fwd, up, rolemap):
        self.kind = kind; self.S = S; self.names = rolemap
        self.FWD = np.asarray(fwd, float); self.UP = np.asarray(up, float)
        r = S.P0[S.idx[self.names["RightArm"]]] - S.P0[S.idx[self.names["LeftArm"]]]; r = r - (r @ self.UP) * self.UP
        self.RIGHT = SC.unit(r); self.LEFT = -self.RIGHT
def _rolemap():
    if KIND == "plain": return dict(SC.NAMES["plain"])
    nm = dict(SC.NAMES["rigify"]); ix = S.idx
    spines = sorted([n for n in ix if n.startswith("spine")])
    chest = R.map.get("roles", {}).get("chest")
    if "spine3" not in ix and chest: nm["Spine2"] = chest; nm["Spine1"] = spines[-2] if len(spines) > 1 else spines[0]; nm["Spine"] = spines[0]
    for s_, n in list(nm.items()):
        if n not in ix: raise KeyError("subject %s: %s -> %s not in the map" % (KIND, s_, n))
    return nm
B = Subj6(KIND, S, R.fwd, R.up, _rolemap())
FWD, UP, RIGHT, LEFT = B.FWD, B.UP, B.RIGHT, B.LEFT
SOLV = R.make_solver("puppet") if OPT.get("solver", "puppet") == "puppet" else R.make_solver("press_e+")
if OPT.get("carry") and hasattr(SOLV, "carry_mode"): SOLV.carry_mode = OPT["carry"]
HAS_SETTLE = hasattr(pp.DragSession, "settle"); HAS_POLISH = hasattr(pp.DragSession, "polish")
VER = OPT.get("ver") or ("v53" if HAS_POLISH else ("v52" if HAS_SETTLE else "v51"))
TAG = OPT.get("tag", "_".join(TESTS))
mesh_objs = [bpy.data.objects[n] for n in R.map["meshes"]]
MM = K * 1e-3
SJ = [B.j(s) for s in SC.SHORT]; SN = list(SC.SHORT)
RES = dict(kind=KIND, ver=VER, code=CODE, K=K, opt=OPT, tuning={k: v for k, v in os.environ.items() if k.startswith("PUPPET_")},
           puppet_sha=__import__("hashlib").sha256(open(pp.__file__, "rb").read()).hexdigest()[:16])
FACES = None; CAPS = {}; RAW = {}
NOT_END = np.array([not S.is_end[i] for i in range(S.N)])
PAR = np.array(S.parent)
LO = np.asarray(S.lo, float); HI = np.asarray(S.hi, float)
RES["kit_sha"] = KIT_SHA; RES["clock"] = dict(clock=CLOCK, itms=IT_MS, ovms=OV_MS, wbms=WB_MS)
log("VER", VER, "CODE", CODE, "SHA", KIT_SHA, "CLOCK", RES["clock"], "K", K, "height", R.height / K, "tuning", RES["tuning"])
# ---- REVIEW: signed flexion of the elbows and knees. f > 0 bent the natural way, 0 straight, < 0 bent backwards (hyper-extended).
MIDS = {}
for nm_, (a_, m_, c_) in dict(RElbow=("RightArm", "RightForeArm", "RightHand"), LElbow=("LeftArm", "LeftForeArm", "LeftHand"), RKnee=("RightUpLeg", "RightLeg", "RightFoot"), LKnee=("LeftUpLeg", "LeftLeg", "LeftFoot")).items():
    a, m, c = B.j(a_), B.j(m_), B.j(c_); p = int(PAR[m])
    if S.is_hinge[m]:
        ax_rest = S.Q[m] @ S.hinge_axis_loc[m]; f = 1.0 if (S.hlo[m] + S.hhi[m]) >= 0 else -1.0; kind = "hinge"
    else:
        d1 = S.P0[m] - S.P0[a]; d2 = S.P0[c] - S.P0[m]; n0 = np.cross(d1, d2); kind = "ball"
        ax_rest = n0 / np.linalg.norm(n0) if np.linalg.norm(n0) > 1e-6 * np.linalg.norm(d1) * np.linalg.norm(d2) else np.zeros(3); f = 1.0
    MIDS[nm_] = (a, m, c, p, ax_rest, f, kind)
def flex_deg(P, W):
    out = {}
    for nm_, (a, m, c, p, axr, f, kind) in MIDS.items():
        d1 = P[m] - P[a]; d2 = P[c] - P[m]
        if not axr.any(): out[nm_] = float(np.degrees(math.acos(np.clip(d1 @ d2 / np.linalg.norm(d1) / np.linalg.norm(d2), -1, 1)))); continue
        n = (W[p] if p >= 0 else np.eye(3)) @ axr
        out[nm_] = float(np.degrees(f * math.atan2(float(np.cross(d1, d2) @ n), float(d1 @ d2))))
    return out
FLEX_REST = flex_deg(S.P0, np.repeat(np.eye(3)[None], S.N, 0))
RES["mids"] = {k: dict(kind=v[6], rest_flex_deg=round(FLEX_REST[k], 2), hinge_range_deg=([round(math.degrees(S.hlo[v[1]]), 1), round(math.degrees(S.hhi[v[1]]), 1)] if v[6] == "hinge" else None)) for k, v in MIDS.items()}
log("MIDS", RES["mids"])
def lim_excess(rv):
    """REVIEW: largest excess (deg) over the map limits (ball box, hinge range) and its joint, on any kit"""
    rv = np.asarray(rv, float); best = (0.0, -1)
    for j in S.dof_joints:
        if S.is_hinge[j]: a = float(rv[j] @ S.hinge_axis_loc[j]); e = max(0.0, a - S.hhi[j], S.hlo[j] - a)
        else: e = float(np.max(np.maximum(rv[j] - S.hi[j], S.lo[j] - rv[j]).clip(0.0)))
        if j in S.rules and not S.is_hinge[j]:  # the anatomical rule (ankle): its component
            A_, lo_, hi_, act_, _ = S.rules[j]; c_ = float((A_ @ (S.Q[j] @ rv[j]))[0]); e = max(e, c_ - hi_[0], lo_[0] - c_, 0.0)
        if e > best[0]: best = (e, j)
    return math.degrees(best[0]), (S.names[best[1]] if best[1] >= 0 else "")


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


def run_drag(dname, events, pins=(), locks=(), mid=None, exact=None, cap_ms=None, action_at_release=None, still_after=None, grab_pt=None, sg=None):  # L1 (item 1): grab_pt = a point (puppet units) of the dragged bone that is held (skin grab)
    """events: ("mv", point, label) / ("pause", ms). mid: {event index (of `events`): fn(sess)}. action_at_release: None (release) | "cancel".
    Returns a record with per-frame arrays (one frame = one call = one redraw) and summary numbers."""
    exact = EXACT if exact is None else exact
    dj = B.j(dname)
    pose = R.read_pose()[0]; P0, D0 = R.joint_world(); pose_press = pose.copy()
    snap = R.snapshot([it[0] for it in R.plan(MODE)]) if action_at_release == "cancel" else None
    Xs = mesh_world() if action_at_release == "cancel" else None
    goff = None if grab_pt is None else S.Q[dj].T @ (pose.W[dj].T @ (np.asarray(grab_pt, float) - pose.P[dj]))  # L1 (item 1)
    sgs = None   # L1 (item 1): the window's stop-gap configuration (Ctrl = trackball, Alt = twist): a moving ROTATION pin on the dragged joint and a moving POSITION pin on the lever child, both hard (level 0). sg = dict(mode=)
    if sg is not None:
        import puppet_v57 as V57_s
        lev_ = V57_s.lever_child(S, dj); pins = list(pins) + [dict(joint=S.names[dj], kind="rot")] + ([dict(joint=S.names[lev_], kind="loc")] if lev_ is not None and lev_ != dj else [])
        view_ = FWD.copy(); sgs = dict(J=dj, lever=lev_, mode=sg.get("mode", "trackball"), view=view_, plan=dict(kind="rot", dj=dj, lever=lev_))
    sess = pp.DragSession(R, SOLV, MODE, pinned=[]).press(pose.copy(), dj, pin_specs=list(pins), locks=list(locks), authored=False, grab=goff)
    if sgs is not None:
        sgs["g"] = V57_s.SurfaceGrab(R, pose, dj, R.to_world(np.asarray(sg["pt"], float)), sgs["view"], sgs["plan"], eye=None); sgs["g"].dead = 0.0
    def sg_prepare(Tw):   # the window's surface_move (stop-gap branch), copied
        g = sgs["g"]; res = V57_s.surface_drag_target(g, Tw, sgs["mode"])
        if res.get("pin") is not None and sgs["lever"] is not None:
            Cj, Cp = res["pin"]; newp = R.to_puppet(Cp); sgs["tp"] = np.asarray(newp, float); sess.pins = [((q[0], newp) + tuple(q[2:])) if q[0] == Cj else q for q in sess.pins]
        if res["rot"] is not None:
            J_, Wt = res["rot"]; sgs["tW"] = Wt; ew = dict(sess.extra_w); pr = dict(ew.get("pin_rot_w", {})); pr[J_] = Wt; ew["pin_rot_w"] = pr; sess.extra_w = ew
            sess._complete = False; sess._tight = False; sess._last_t = None; sess._done = False
        sess._dirty = True
        return res["target"]
    tl = []; t = 0.0
    for k, e in enumerate(events):
        if e[0] == "mv": tl.append((t, k, np.asarray(e[1], float), e[2])); t += EV_MS
        elif e[0] == "pause": t += float(e[1])
    t_release = t; ev_t = [x[0] for x in tl]
    fr = dict(kind=[], t0=[], t1=[], tk=[], mouse=[], jump=[], jumpj=[], deg=[], degj=[], djmove=[], miss=[], live=[], slip=[], slip_deg=[], ms=[], pending=[], tight=[], lim=[], stretch=[], Psol=[], toggled=[])
    st = dict(clock=0.0, last_end=-1e9, last_start=-1e9, last_mouse=-1e9, mpend=False, latest=None, latest_k=-1, solved_k=-1, prev_t=pose.P[dj].copy(), tog=False)
    if hasattr(sess, "clock_fn"): sess.clock_fn = lambda: st["clock"] / 1000.0   # V6 (item 6): the fade of a switched off pin runs on the simulated clock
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
        fx = flex_deg(np.asarray(sess.pose.P, float), np.asarray(sess.pose.W, float)); le, lj = lim_excess(sess.pose.rv)  # REVIEW
        for k_ in MIDS: fr.setdefault("flex_" + k_, []).append(fx[k_])
        fr.setdefault("limx", []).append(le); fr.setdefault("limx_j", []).append(lj)
        if sgs is not None and "tp" in sgs: fr.setdefault("sgerr", []).append((float(np.linalg.norm(np.asarray(sess.pose.P[sgs["lever"]], float) - sgs["tp"]) / MM), float(rot_angle_deg(np.asarray(sess.pose.W[dj], float), sgs["tW"]))))
        fr.setdefault("gpt", []).append(np.asarray(sess.pose.P[dj] + sess.pose.W[dj] @ (S.Q[dj] @ goff), float) if goff is not None else np.asarray(sess.pose.P[dj], float))  # L1 (item 1): the held point (grab) or the dragged joint, solver pose
        if kind == "step": st["prev_t"] = tgt.copy()
        Pprev[0], Dprev[0] = P, D

    def call(kind):
        if CAPTW and kind == "step" and TW: TW[-1]["closed"] = True
        if CAPTW and kind == "polish" and fr["kind"] and fr["kind"][-1] == "step": TW.append(dict(before=mesh_world(), P_before=R.joint_world()[0].copy(), f=len(fr["kind"])))
        t0c = st["clock"]; t0 = now_ms(); nr0 = len(sess.rounds)
        if kind == "step": sess.step(R.to_world(st["latest"]) if sgs is None else sg_prepare(R.to_world(st["latest"])))   # L1 (item 1): stop-gap drags go through the window's own target maker
        elif kind == "settle": sess.settle()
        else: sess.polish()
        ms = now_ms() - t0
        if CLOCK == "sim": ms += WB_MS * float(sum(sess.rounds[nr0:]))  # REVIEW: write-back rounds cost a fixed time on the simulated clock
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
    t0 = now_ms()
    rel = sess.release(max_ms=cap_ms) if HAS_POLISH and cap_ms is not None else sess.release()
    rel_ms = now_ms() - t0
    P1, D1 = R.joint_world()
    slip_rel = max([float(np.linalg.norm(pin_pt(P1, pn) - pn[1]) / MM) for pn in sess.pins], default=0.0)
    rec = dict(dragged=dname, frames=fr, P0=P0, P1=P1, Plast=Plast, D1=D1, D0=D0, tgt=st["latest"], dj=dj, release_ms=rel_ms, pending_at_release=pend_at_release, tight_at_release=tight_at_release,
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
                            pending=fr["pending"][k], where=("in reach" if inr else ("lagging" if lag else "out of reach")),
                            flex={k_: [round(fr["flex_" + k_][k - 1], 1) if k > 0 else None, round(fr["flex_" + k_][k], 1)] for k_ in MIDS},
                            limx=round(fr["limx"][k], 1), limx_j=fr["limx_j"][k]))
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
    elbow = [p for p in pp_ if "ForeArm" in p["joint"] or "ForeArm" in p["deg_joint"]]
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
                stills=stills, twitch_max_mm=max([s_["twitch_mm"] for s_ in stills], default=0.0), twitch_last_ms=max([s_["last_move_ms"] for s_ in stills], default=0.0), unfollowed=rec["unfollowed"],
                flex_min={k_: round(min(fr["flex_" + k_]), 2) for k_ in MIDS}, flex_max={k_: round(max(fr["flex_" + k_]), 2) for k_ in MIDS},
                limx_max=round(max(fr["limx"], default=0.0), 2), limx_j=(fr["limx_j"][int(np.argmax(fr["limx"]))] if fr["limx"] else ""), pops_all=pp_)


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
    for ti, (name, drags) in enumerate(tasks()):
        if not want(name.split()[0]): continue
        if name.startswith("T17") and not OPT.get("t17"): continue
        for rt in routes:
            reset(); X0 = mesh_world(); Pstart = R.joint_world()[0]; out = []; t0 = time.time()
            for di, dg in enumerate(drags):
                rng = np.random.default_rng(1000 * ti + 10 * di + (0 if rt == "A" else 5))
                dj = B.j(dg["j"]); a = R.joint_world()[0][dj]
                bulge = 0.0 if rt == "A" else float(rng.choice([-1, 1]) * rng.uniform(0.15, 0.3))
                ev = hand_events(a, dg["to"], rng, bulge=bulge, jump_p=(0.35 if rt == "A" else 0.5))
                pins = pinspec(dg.get("pins", [])); mid = None
                if dg.get("mid"):
                    fr_, what, js, kd = dg["mid"]; mvk = [k for k, e in enumerate(ev) if e[0] == "mv"]; kk = mvk[int(fr_ * len(mvk))]
                    if what == "pin": mid = {kk: (lambda s, js=js, kd=kd: s.set_pin(B.n(js), kd))}
                    else: mid = {kk: (lambda s, js=js: s.clear_pin(B.n(js)))}
                K1N[0] = 0; rec = run_drag(dg["j"], ev, pins=pins, locks=dg.get("locks", []), mid=mid, cap_ms=250.0)
                sm = summarize(rec, pin_shorts(pins) + ([dg["mid"][2]] if dg.get("mid") else [])); sm["k1_calls"] = K1N[0]   # RK1
                sm["drag"] = di; sm["P1"] = (rec["P1"][SJ] / MM).round(2).tolist(); sm["target"] = (np.asarray(dg["to"][-1]) / MM).round(2).tolist()
                out.append(sm)
                fr = rec["frames"]
                RAW["%s|%s|%d" % (name.split()[0], rt, di)] = dict(**{k: np.array(v) for k, v in fr.items() if k not in ("jumpj", "degj", "kind", "Psol", "limx_j")},
                                                                   kind=np.array([{"settle": 0, "step": 1, "polish": 2}[x] for x in fr["kind"]]), ev_t=np.array([x[0] for x in rec["tl"]]),
                                                                   ev_kind=np.array([{"main": 1, "correct": 2, "jump": 3}.get(x[3], 0) for x in rec["tl"]]), djP=np.array([q[dj] for q in fr["Psol"]]) / MM,
                                                                   ev_P=np.array([x[2] for x in rec["tl"]]) / MM, **({"Psol": np.array(fr["Psol"], np.float32) / MM} if OPT.get("savepsol") == "1" else {}))
                if rec.get("vx_pair"): CAPS["vx_%s_%s_%d" % (name.split()[0], rt, di)] = dict(Pshown=rec["vx_pair"]["shown"], Pexact=rec["vx_pair"]["exact"], mouse=rec["vx_pair"]["mouse"], mm=np.array([rec["vx_pair"]["mm"]]))
                log("DRAG", name.split()[0], rt, di, json.dumps({k: v for k, v in sm.items() if k not in ("P1", "target", "pop_list", "stills", "pops_all")}))
                if sm["pops_all"]: log("  POPS", json.dumps(sm["pops_all"]))
                log("  STILLS", json.dumps(sm["stills"]))
            if CAPTW:
                for q, tw in enumerate(TW):
                    if "after" in tw: CAPS["tw_%s_%s_%d" % (name.split()[0], rt, q)] = dict(X0=tw["before"], X1=tw["after"], P0=tw["P_before"] / MM / 1000.0, P1=tw["P_after"] / MM / 1000.0, target=np.zeros(3))
                    log("TWITCHCAP", name.split()[0], rt, q, "mm", round(jmm(tw["P_after"], tw["P_before"]), 1) if "after" in tw else None)
                TW.clear()
            CAPS["%s_%s" % (name.split()[0], rt)] = dict(X0=X0, X1=mesh_world(), P0=Pstart / MM / 1000.0, P1=R.joint_world()[0] / MM / 1000.0, target=np.asarray(drags[-1]["to"][-1]) / MM / 1000.0)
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


# ---------------------------------------------------------------------------------- V63 (item 2): steady pulls past a limit, per mouse step movement of the joint groups
S0LOG = []
_staged_solve0 = SPm.PuppetStaged.solve
K1T = []   # K1: real seconds of every PuppetStaged.solve call (the whole solve of one sub-step: limb solve + F / level solve)
def _staged_solve(self, *a, **k):
    _t0 = time.perf_counter(); o = _staged_solve0(self, *a, **k); K1T.append((time.perf_counter() - _t0) * 1e3)
    try: S0LOG.append(float(self.last["shortfall"][0]) * self.tol / MM)   # limb-only miss in mm (what the limb cannot do alone)
    except Exception: S0LOG.append(0.0)
    return o
SPm.PuppetStaged.solve = _staged_solve
if os.environ.get("L1_PROF") == "1":   # L1 (item 2): cProfile over the staged solve calls (every call of the pulls), written to OUT/prof_<kind>.txt
    import cProfile, pstats, io
    _PR = cProfile.Profile(); _s_solve0 = SPm.PuppetStaged.solve
    def _s_solve_p(self, *a, **k):
        _PR.enable()
        try: return _s_solve0(self, *a, **k)
        finally: _PR.disable()
    SPm.PuppetStaged.solve = _s_solve_p
PULLS = {  # name: (dragged short name, centre short name or None (straight line), start direction (FWD, UP, RIGHT), arc degrees, straight mm after the arc, pins)
    # arcs about the parent joint: the dragged point swings on its sphere (what the bone can do) and the mouse then carries on tangentially: the pull past the limit grows steadily
    "thighOut_free":   ("LeftFoot",  "LeftUpLeg", (0.0, 0.0, -1.0), 150, 500, []),
    "thighOut_pin":    ("LeftFoot",  "LeftUpLeg", (0.0, 0.0, -1.0), 150, 500, [("footR", "both")]),
    "kneeKick_free":   ("LeftLeg",   "LeftUpLeg", (1.0, 0.0, 0.0), 150, 500, []),
    "kneeKick_pin":    ("LeftLeg",   "LeftUpLeg", (1.0, 0.0, 0.0), 150, 500, [("footR", "both")]),
    "kneeBack_pin":    ("LeftLeg",   "LeftUpLeg", (-1.0, 0.0, 0.0), 130, 500, [("footR", "both")]),
    "elbowUp_free":    ("RightForeArm", "RightArm", (0.0, 1.0, 0.0), 170, 500, []),
    "elbowUp_pin":     ("RightForeArm", "RightArm", (0.0, 1.0, 0.0), 170, 500, [("footL", "both"), ("footR", "both")]),
    "elbowBack_pin":   ("RightForeArm", "RightArm", (-1.0, 0.0, 0.0), 150, 500, [("footL", "both"), ("footR", "both")]),
    "elbowAcross_pin": ("RightForeArm", "RightArm", (0.0, 0.0, -1.0), 150, 500, [("footL", "both"), ("footR", "both")]),
    "headBack_pin":    ("HeadTop",   "Neck", (-1.0, 0.0, 0.0), 130, 500, [("footL", "both"), ("footR", "both")]),
    "headSide_pin":    ("HeadTop",   "Neck", (0.0, 0.0, 1.0), 130, 500, [("footL", "both"), ("footR", "both")]),
    "headBack_free":   ("HeadTop",   "Neck", (-1.0, 0.0, 0.0), 130, 500, []),
    "handFar_free":    ("RightHandTip", None, (1.0, 0.2, 0.0), 0, 1400, []),
    "handFar_pin":     ("RightHandTip", None, (1.0, 0.2, 0.0), 0, 1400, [("footL", "both"), ("footR", "both")]),
    "handUp_pin":      ("RightHandTip", None, (0.0, 1.0, 0.0), 0, 1400, [("footL", "both"), ("footR", "both")]),
}
GROUPS = dict(hips=["Hips"], spine=["Spine", "Spine1"], chest=["Spine2"], neckhead=["Neck", "Head", "HeadTop"], shoulders=["LeftShoulder", "RightShoulder"],
              arms=["LeftArm", "LeftForeArm", "LeftHand", "LeftHandTip", "RightArm", "RightForeArm", "RightHand", "RightHandTip"], legs=["LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase", "LeftToeTip", "RightUpLeg", "RightLeg", "RightFoot", "RightToeBase", "RightToeTip"])
STEP_MM = float(OPT.get("pullstep", "10"))


def pull_path(a, c, d, arc_deg, line_mm, step):
    """points of the mouse path (mm units of the puppet frame, scene K already applied by the caller): an arc about c that starts along d, then a straight tangent line. a, c puppet units"""
    pts = []; K1 = MM    # MM = puppet units per mm
    if c is not None and arc_deg > 0:
        r = a - c; rn = float(np.linalg.norm(r)); ax = np.cross(r, d); ax = ax / np.linalg.norm(ax); th_end = math.radians(arc_deg); n = max(1, int(rn / K1 * th_end / step))
        def rot(v, th): return v * math.cos(th) + np.cross(ax, v) * math.sin(th) + ax * (ax @ v) * (1 - math.cos(th))
        for k in range(1, n + 1): pts.append(c + rot(r, th_end * k / n))
        tang = np.cross(ax, rot(r, th_end)); tang = tang / np.linalg.norm(tang); last = pts[-1]; dd = tang
    else: last = a; dd = d / np.linalg.norm(d)
    for k in range(1, int(line_mm / step) + 1): pts.append(last + dd * step * k * K1)
    return pts


def pull_one(name):
    dname, cname, (cf, cu, cr), arc, line, pins = PULLS[name]
    reset(); dj = B.j(dname); P0 = R.joint_world()[0].copy(); a = P0[dj]; d = unit(cf * FWD + cu * UP + cr * RIGHT); m = MM
    # the dragged limb joints are not counted as a group member; the far hand = the hand tip farthest from the dragged joint
    limb = set(limb_of(dname)); far = max(["LeftHandTip", "RightHandTip"], key=lambda s: np.linalg.norm(P0[B.j(s)] - a))
    pts = pull_path(a, None if cname is None else P0[B.j(cname)], d, arc, line, STEP_MM)
    ev = [("mv", np.asarray(q, float), "main") for q in pts] + [("pause", 600)]
    S0LOG.clear(); rec = run_drag(dname, ev, pins=pinspec(pins), cap_ms=250.0)
    fr = rec["frames"]; tk = np.array(fr["tk"]); Ps = np.array(fr["Psol"]) / MM        # frames x joints x 3 (mm), solver pose after every call
    s0 = np.array(S0LOG[:len(tk)] + [S0LOG[-1]] * max(0, len(tk) - len(S0LOG)))
    # one pose per mouse event: the last frame that solved that event (after its settle ticks); event 0 = press pose
    ks = sorted(set(int(x) for x in tk if x >= 0)); last = {}
    for f, k in enumerate(tk):
        if k >= 0: last[int(k)] = f
    PP = [P0 / MM] + [Ps[last[k]] for k in ks]; PP = np.array(PP); s0k = np.array([0.0] + [s0[last[k]] for k in ks]); mouse_mm = np.array([0.0] + [float(np.linalg.norm(pts[k] - pts[0]) / MM) for k in ks])
    out = dict(name=name, dragged=dname, dir=[cf, cu, cr], arc=arc, line=line, steps=len(PP) - 1, pins=[p[0] for p in pins], far=far)
    grp = {}; own = set(B.names[s] if False else B.n(s) for s in limb)
    for g, mem in GROUPS.items():
        idx = [B.j(s) for s in mem if s not in limb]
        if not idx: continue
        disp = np.linalg.norm(PP[:, idx] - PP[0:1, idx], axis=2).max(1)                     # cumulative displacement from the press pose (max over the group's joints), mm
        stp = np.linalg.norm(PP[1:, idx] - PP[:-1, idx], axis=2).max(1)                      # per mouse step
        grp[g] = dict(disp=disp.tolist(), step=stp.tolist())
    dpos = lambda s: PP[:, B.j(s)]
    for s in ("HeadTop", far, "Hips", "Spine2"):
        v = dpos(s); grp["P_" + s] = dict(disp=np.linalg.norm(v - v[0:1], axis=1).tolist(), step=np.linalg.norm(v[1:] - v[:-1], axis=1).tolist())
    out["groups"] = grp; out["s0_mm"] = s0k.tolist(); out["mouse_mm"] = mouse_mm.tolist(); out["PP"] = PP.round(2).tolist()
    out["miss_mm"] = [0.0] + [float(np.linalg.norm(PP[1 + i, dj] - pts[k] / MM)) for i, k in enumerate(ks)]
    pl = pops(fr); out["pops"] = len(pl); out["pop_max_mm"] = float(max([p["mm"] for p in pl], default=0.0)) if pl and "mm" in pl[0] else 0.0
    out["slip_max"] = float(max(fr["slip"])) if fr["slip"] else 0.0; out["release_jump"] = rec["release_jump_mm"]; out["frames_jump_max"] = float(max(fr["jump"]))
    out["limx_max"] = float(max(fr["limx"]))
    rv_ = np.asarray(rec["sess"].pose.rv); out["rv_deg"] = {S.names[j].split(":")[-1]: round(float(np.degrees(np.linalg.norm(rv_[j]))), 1) for j in range(S.N) if S.dof_mask[j] and np.linalg.norm(rv_[j]) > 1e-3}
    return out


def t_pull():
    names = OPT.get("pulls", ",".join(PULLS)).split(","); rows = []
    for nm in names:
        if nm not in PULLS: continue
        r = pull_one(nm); rows.append(r)
        g = r["groups"]; first = {k: next((i for i, x in enumerate(v["disp"]) if x > 2.0), None) for k, v in g.items() if not k.startswith("P_")}
        log("PULL", nm, "steps", r["steps"], "start>2mm", json.dumps(first), "head max step %.1f far %.1f" % (max(g["P_HeadTop"]["step"]), max(g["P_" + r["far"]]["step"])), "pops", r["pops"], "slip %.2f" % r["slip_max"], "rv", json.dumps(r["rv_deg"]))
    RES["pulls"] = rows



def t_dbg():
    dj = B.j("LeftFoot"); inn = SOLV.inner(dj, False)
    print("DBG names", [(i, S.names[i].split(":")[-1], round(float(inn.pos_spring[i]), 4)) for i in range(S.N) if inn.pos_spring[i] > 0])
    print("DBG groups", [[S.names[j].split(":")[-1] for j in g] for g in SOLV.groups], "trunk", sorted(S.names[j].split(":")[-1] for j in SOLV.st["trunk_set"]), "top", S.names[SOLV.st["top"]])
    print("DBG attach", SOLV.attach(dj), "frame_carry", {S.names[a].split(":")[-1]: S.names[b].split(":")[-1] for a, b in SOLV.frame_carry(dj).items()}, "m_lo", SOLV.m_lo, SOLV.m_lo_leg, "tol", SOLV.tol / MM, "mm", "spring", SOLV.spring, "root_w", inn.root_w, "mu", inn.mu)
    print("DBG hops", {S.names[j].split(":")[-1]: int(h) for j, h in enumerate(SOLV._hops(dj))})
    print("DBG mass", np.round(SOLV.mass, 3).tolist())



# ---------------------------------------------------------------------------------- RV63 (item 2): the reviewer's pull set and metrics
PULLS2 = {  # name: (dragged, centre, start dir (FWD, UP, RIGHT), arc deg, line mm, pins)
    "thigh_out_free": ("LeftLeg", "LeftUpLeg", (0.0, 0.0, -1.0), 150, 400, []),
    "thigh_out":  ("LeftLeg", "LeftUpLeg", (0.0, 0.0, -1.0), 150, 400, [("footR", "both")]),
    "thigh_fwd":  ("LeftLeg", "LeftUpLeg", (1.0, 0.0, 0.0), 150, 400, [("footR", "both")]),
    "thigh_back": ("LeftLeg", "LeftUpLeg", (-1.0, 0.0, 0.0), 150, 400, [("footR", "both")]),
    "shin_back":  ("LeftFoot", "LeftLeg", (-1.0, 0.0, 0.0), 170, 400, [("footR", "both")]),
    "shin_fwd":   ("LeftFoot", "LeftLeg", (1.0, 0.0, 0.0), 120, 400, [("footR", "both")]),
    "shin_out":   ("LeftFoot", "LeftLeg", (0.0, 0.0, -1.0), 120, 400, [("footR", "both")]),
    "uarm_up":    ("RightForeArm", "RightArm", (0.0, 1.0, 0.0), 170, 400, [("footL", "both"), ("footR", "both")]),
    "uarm_back":  ("RightForeArm", "RightArm", (-1.0, 0.0, 0.0), 150, 400, [("footL", "both"), ("footR", "both")]),
    "uarm_fwd":   ("RightForeArm", "RightArm", (1.0, 0.0, 0.0), 170, 400, [("footL", "both"), ("footR", "both")]),
    "elbow_fwd":  ("RightHand", "RightForeArm", (1.0, 0.0, 0.0), 170, 400, [("footL", "both"), ("footR", "both")]),
    "elbow_up":   ("RightHand", "RightForeArm", (0.0, 1.0, 0.0), 170, 400, [("footL", "both"), ("footR", "both")]),
    "elbow_back": ("RightHand", "RightForeArm", (-1.0, 0.0, 0.0), 120, 400, [("footL", "both"), ("footR", "both")]),
    "spine_fwd":  ("Spine2", "Spine", (1.0, 0.0, 0.0), 100, 400, [("footL", "both"), ("footR", "both")]),
    "spine_back": ("Spine2", "Spine", (-1.0, 0.0, 0.0), 100, 400, [("footL", "both"), ("footR", "both")]),
    "spine_side": ("Spine2", "Spine", (0.0, 0.0, 1.0), 100, 400, [("footL", "both"), ("footR", "both")]),
}
GRP2 = [("hips", ["Hips", "LeftUpLeg", "RightUpLeg"]), ("spine", ["Spine", "Spine1"]), ("chest", ["Spine2"]), ("neckhead", ["Neck", "Head", "HeadTop"]), ("shoulders", ["LeftShoulder", "RightShoulder"]),
        ("arms", ["LeftArm", "LeftForeArm", "LeftHand", "LeftHandTip", "RightArm", "RightForeArm", "RightHand", "RightHandTip"]),
        ("legs", ["LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase", "LeftToeTip", "RightUpLeg", "RightLeg", "RightFoot", "RightToeBase", "RightToeTip"])]


PULLS_G = {  # L1 (item 1): the grabs the review did not pull: the joint dot of the thigh / upper arm (frac 0.0 without grab = joint drag), the skin of the bone (frac 0.5 / 0.85)
    "thighdot_out_free": ("LeftUpLeg", "Hips", (0.0, 0.0, -1.0), 60, 500, []),
    "thighskin_out_free": ("LeftUpLeg", "LeftUpLeg", (0.0, 0.0, -1.0), 150, 400, [], 0.5),
    "thighskin_out": ("LeftUpLeg", "LeftUpLeg", (0.0, 0.0, -1.0), 150, 400, [("footR", "both")], 0.5),
    "thighskin_fwd": ("LeftUpLeg", "LeftUpLeg", (1.0, 0.0, 0.0), 150, 400, [("footR", "both")], 0.5),
    "thighskin_back": ("LeftUpLeg", "LeftUpLeg", (-1.0, 0.0, 0.0), 150, 400, [("footR", "both")], 0.5),
    "thighskin_in_free": ("LeftUpLeg", "LeftUpLeg", (0.0, 0.0, 1.0), 150, 400, [], 0.5),
    "thighskin_out_hi": ("LeftUpLeg", "LeftUpLeg", (0.0, 0.0, -1.0), 150, 400, [("footR", "both")], 0.3),
    "thighsg_out_free": ("LeftUpLeg", "LeftUpLeg", (0.0, 0.0, -1.0), 150, 400, [], dict(mode="trackball", frac=0.5)),
    "thighsg_out": ("LeftUpLeg", "LeftUpLeg", (0.0, 0.0, -1.0), 150, 400, [("footR", "both")], dict(mode="trackball", frac=0.5)),
    "thighsg_twist": ("LeftUpLeg", "LeftUpLeg", (0.0, 0.0, -1.0), 150, 400, [], dict(mode="twist", frac=0.5)),
    "uarmsg_up": ("RightArm", "RightArm", (0.0, 1.0, 0.0), 170, 400, [("footL", "both"), ("footR", "both")], dict(mode="trackball", frac=0.5)),
    "uarmskin_up": ("RightArm", "RightArm", (0.0, 1.0, 0.0), 170, 400, [("footL", "both"), ("footR", "both")], 0.5),
    "uarmskin_back": ("RightArm", "RightArm", (-1.0, 0.0, 0.0), 150, 400, [("footL", "both"), ("footR", "both")], 0.5),
    "uarmskin_fwd": ("RightArm", "RightArm", (1.0, 0.0, 0.0), 170, 400, [("footL", "both"), ("footR", "both")], 0.5),
    "uarmskin_up_free": ("RightArm", "RightArm", (0.0, 1.0, 0.0), 170, 400, [], 0.5),
}


def pull2_one(name):
    spec_ = PULLS2.get(name) or PULLS_G[name]; dname, cname, (cf, cu, cr), arc, line, pins = spec_[:6]; gfr = spec_[6] if len(spec_) > 6 and not isinstance(spec_[6], dict) else None; sgm = spec_[6] if len(spec_) > 6 and isinstance(spec_[6], dict) else None   # L1 (item 1): 7th = grab fraction along the bone (skin grab)
    reset(); dj = B.j(dname); P0 = R.joint_world()[0].copy(); a = P0[dj]; d = unit(cf * FWD + cu * UP + cr * RIGHT)
    if gfr is not None or sgm is not None:
        import puppet_v57 as V57_; mc_ = V57_.main_child(S, dj); a = P0[dj] + (gfr if gfr is not None else sgm["frac"]) * (P0[mc_] - P0[dj])
    limb = set(limb_of(dname)) | ({"Spine2"} if dname == "Spine2" else set())
    pinned = set()
    for s, k in pins:
        if s in ("footL", "footR"): pinned |= set(LIMBS["LeftLeg" if s == "footL" else "RightLeg"])
    pts = pull_path(a, P0[B.j(cname)], d, arc, line, STEP_MM)
    ev = [("mv", np.asarray(q, float), "main") for q in pts] + [("pause", 600)]
    S0LOG.clear(); K1N[0] = 0; t0 = time.perf_counter(); rec = run_drag(dname, ev, pins=pinspec(pins), cap_ms=250.0, grab_pt=(a if gfr is not None else None), sg=(dict(mode=sgm["mode"], pt=a) if sgm is not None else None)); wall = time.perf_counter() - t0
    fr = rec["frames"]; tk = np.array(fr["tk"]); Ps = np.array(fr["Psol"]) / MM
    s0 = np.array(S0LOG[:len(tk)] + [S0LOG[-1] if S0LOG else 0.0] * max(0, len(tk) - len(S0LOG)))
    ks = sorted(set(int(x) for x in tk if x >= 0)); last = {}
    for f, k in enumerate(tk):
        if k >= 0: last[int(k)] = f
    PP = np.array([P0 / MM] + [Ps[last[k]] for k in ks]); s0k = np.array([0.0] + [s0[last[k]] for k in ks]); Gs = np.array(fr["gpt"]) / MM
    miss = np.array([0.0] + [float(np.linalg.norm(Gs[last[k]] - pts[k] / MM)) for i, k in enumerate(ks)])   # L1 (item 1): the miss of the HELD point (the joint itself when there is no grab)
    L = next((i for i, x in enumerate(s0k) if x > 3.0), None)                       # the first mouse step where the limb alone misses by more than 3 mm: the limit is hit
    out = dict(name=name, dragged=dname, steps=len(PP) - 1, limit_step=L, pins=[p[0] for p in pins], wall_s=round(wall, 2), k1_calls=K1N[0], ev_k=[int(k) for k in ks])   # RK1: k1_calls; ev_k = the mouse event (10 mm each) every step shows (merged events: a step of 20 mm)
    grp = {}
    for g, mem in GRP2:
        idx = [B.j(s) for s in mem if (s not in limb or (g == "hips" and s != dname)) and s not in pinned and not (g == "legs" and s.endswith("UpLeg"))]
        if not idx: continue
        disp = np.linalg.norm(PP[:, idx] - PP[0:1, idx], axis=2).max(1); stp = np.linalg.norm(PP[1:, idx] - PP[:-1, idx], axis=2).max(1)
        on = next((i for i, x in enumerate(disp) if x > 2.0), None)
        grp[g] = dict(onset=on, disp_end=round(float(disp[-1]), 1), step_max=round(float(stp.max()) if stp.size else 0.0, 1), disp=disp.round(2).tolist(), step=stp.round(2).tolist())
    watch = ["HeadTop"] + [s for s in ("LeftHandTip", "RightHandTip", "LeftFoot", "RightFoot") if s not in limb and s not in pinned]
    W_ = {}
    for s in watch:
        v = PP[:, B.j(s)]; st = np.linalg.norm(v[1:] - v[:-1], axis=1)
        W_[s] = dict(step_max=round(float(st.max()), 1), step=st.round(2).tolist(), disp_end=round(float(np.linalg.norm(v[-1] - v[0])), 1))
    out["groups"] = grp; out["watch"] = W_; out["s0_mm"] = s0k.round(2).tolist(); out["miss_mm"] = miss.round(2).tolist()
    out["miss_end"] = round(float(miss[-1]), 2); out["miss_max_pre"] = round(float(miss[:L].max()) if L else float(miss.max()), 2)
    pl = pops(fr); out["pops"] = len(pl); out["pop_list"] = pl[:8]
    out["slip_max"] = float(max(fr["slip"])) if fr["slip"] else 0.0; out["release_jump"] = rec["release_jump_mm"]
    out["pop_max_mm"] = float(max([p["mm"] for p in pl], default=0.0)); out["limx_max"] = float(max(fr["limx"], default=0.0)); out["lim_max"] = float(max(fr["lim"], default=0.0))   # RK1: per pull also the largest pop, the largest limit excess of the solver pose (box, any kit) and of the harness check
    out["limx_j"] = fr["limx_j"][int(max(range(len(fr["limx"])), key=lambda i: fr["limx"][i]))] if fr["limx"] else ""; out["calls"] = dict(step=fr["kind"].count("step"), settle=fr["kind"].count("settle"), polish=fr["kind"].count("polish"))
    lx_, lj_ = lim_excess(R.read_pose()[0].rv); out["limx_read"] = float(lx_); out["limx_read_j"] = lj_   # RK1 (finding 4): the pose read back from the rig after the release (what the next drag starts from): limit excess there
    out["PP"] = PP.round(4).tolist()
    if "sgerr" in fr: out["sgerr"] = [(round(a_, 1), round(b_, 1)) for a_, b_ in fr["sgerr"]]   # L1 (item 1): stop-gap: miss of the lever pin (mm) and of the rotation target (deg) per call
    return out


def t_pull2():
    names = OPT.get("pulls2", ",".join(PULLS2)).split(","); rows = []
    reps = int(OPT.get("reps", "1"))
    for nm in names:
        if nm not in PULLS2 and nm not in PULLS_G: continue
        rL_ = []; rK_ = []
        for _rep in range(reps):   # L1 (item 2): reps= identical runs (the sim clock makes every call identical); per call the minimum wall time over the runs = the cost without the noise of other programs
            n0_ = len(LST); k0_ = len(K1T); r_ = pull2_one(nm)
            if _rep == 0: r = r_; rows.append(r)
            rL_.append(LST[n0_:]); rK_.append(K1T[k0_:]); del LST[n0_:]; del K1T[k0_:]
        nL_ = min(len(x) for x in rL_); nK_ = min(len(x) for x in rK_)
        LST.extend([(min(x[i][0] for x in rL_), rL_[0][i][1]) for i in range(nL_)]); K1T.extend([min(x[i] for x in rK_) for i in range(nK_)])
        log("PULL2", nm, "L", r["limit_step"], "onsets", json.dumps({g: v["onset"] for g, v in r["groups"].items()}), "watch", json.dumps({k: v["step_max"] for k, v in r["watch"].items()}), "miss_end %.1f pops %d slip %.2f wall %.1f" % (r["miss_end"], r["pops"], r["slip_max"], r["wall_s"]))
    RES["pulls2"] = rows


# ---------------------------------------------------------------------------------- L1 (item 3): strength sweep while a pull is held past the limit
def t_sweep():
    """pull `sw_pull` (a PULLS2 / PULLS_G name, line lengthened to 900 mm); from event `sw_from` on the strength follows 0, .05 .. 1 .. .05, 0 (a value every `sw_every` events, set by set_soft_limit_strength through the harness hook, like the window's wheel).
    sw_mode=move: the mouse keeps moving; still: the mouse stops at the event sw_from and the same point is sent again (the wheel turns with the hand off the mouse). sw_const=<v>: no sweep, the constant strength v (reference for the per-step numbers)."""
    import solve_priority as K1P
    nm = OPT.get("sw_pull", "thigh_out_free"); spec_ = PULLS2.get(nm) or PULLS_G[nm]; dname, cname, (cf, cu, cr), arc, line, pins = spec_[:6]; gfr = spec_[6] if len(spec_) > 6 and not isinstance(spec_[6], dict) else None
    line = 900; every = int(OPT.get("sw_every", "2")); frm = int(OPT.get("sw_from", "78")); mode = OPT.get("sw_mode", "move"); const = OPT.get("sw_const")
    reset(); dj = B.j(dname); P0 = R.joint_world()[0].copy(); a = P0[dj]; d = unit(cf * FWD + cu * UP + cr * RIGHT)
    if gfr is not None:
        import puppet_v57 as V57_; mc_ = V57_.main_child(S, dj); a = P0[dj] + gfr * (P0[mc_] - P0[dj])
    pts = pull_path(a, P0[B.j(cname)], d, arc, line, STEP_MM)
    vals = [round(0.05 * i, 2) for i in range(21)] + [round(0.05 * i, 2) for i in range(19, -1, -1)]
    n_sw = len(vals) * every; pts = pts[:frm + n_sw + 6]
    if mode == "still": pts = pts[:frm] + [pts[frm - 1]] * (len(pts) - frm)
    ev = [("mv", np.asarray(q, float), "main") for q in pts] + [("pause", 600)]
    mid = {}
    if const is None:
        for i, v in enumerate(vals):
            for k in range(every): mid[frm + i * every + k] = ((lambda sess, v=v: K1P.set_soft_limit_strength(v)) if OPT.get("sw_dirty") != "1" else (lambda sess, v=v: (K1P.set_soft_limit_strength(v), setattr(sess, "_complete", False), setattr(sess, "_tight", False))))   # RV66: sw_dirty=1 = what the patched window does at a wheel step (the same target is solved again)
        mid[0] = (lambda sess: K1P.set_soft_limit_strength(0.0))
    else: mid[0] = (lambda sess: K1P.set_soft_limit_strength(float(const)))
    S0LOG.clear(); K1N[0] = 0; rec = run_drag(dname, ev, pins=pinspec(pins), cap_ms=250.0, mid=mid, grab_pt=(a if gfr is not None else None))
    fr = rec["frames"]; tk = np.array(fr["tk"]); Ps = np.array(fr["Psol"]) / MM
    ks = sorted(set(int(x) for x in tk if x >= 0)); last = {}
    for f, k in enumerate(tk):
        if k >= 0: last[int(k)] = f
    PP = np.array([P0 / MM] + [Ps[last[k]] for k in ks]); sw_names = ["HeadTop", "LeftHandTip", "RightHandTip", "Hips", "Spine2", "RightFoot"]
    out = dict(name=nm, mode=mode, const=const, every=every, frm=frm, ev_k=[int(k) for k in ks], vals=vals, k1_calls=K1N[0], slip_max=float(max(fr["slip"], default=0.0)), limx_max=float(max(fr["limx"], default=0.0)), pops=len(pops(fr)), pop_max=float(max([p["mm"] for p in pops(fr)], default=0.0)))
    out["pos"] = {s_: PP[:, B.j(s_)].round(2).tolist() for s_ in sw_names}
    out["slip_frames"] = [round(float(x), 3) for x in fr["slip"]]; out["tk"] = [int(x) for x in tk]
    # strength in force at every event
    def sv(k): return 0.0 if const is None and k < frm else (float(const) if const is not None else vals[min(max((k - frm) // every, 0), len(vals) - 1)] if k >= frm else 0.0)
    out["s_at"] = [sv(k) for k in ks]
    RES.setdefault("sweep", []).append(out)
    log("SWEEP", nm, mode, const, "events", len(ks), "slip %.2f pops %d popmax %.1f" % (out["slip_max"], out["pops"], out["pop_max"]))


def t_perf():
    """L1 (item 2): wall time per call of the variants of the level solve, measured INTERLEAVED in this one process (rep after rep, variant after variant) so that the load of the machine hits all variants alike; per call the minimum over the reps.
    variants=exact,fast,fastnovec  (module switches of solve_priority); pulls2=...; reps=N"""
    import solve_priority as K1P
    vs = OPT.get("variants", "exact,fast").split(","); reps = int(OPT.get("reps", "3")); names = OPT.get("pulls2", "thigh_out_free").split(",")
    FL = dict(exact=(False, True), fast=(True, True), fastnovec=(True, False))
    res = {v: dict(L=[], K=[], PP=[]) for v in vs}
    for nm in names:
        runs = {v: [] for v in vs}
        for rep in range(reps):
            for v in vs:
                K1P.L1_FAST, K1P.L1_VEC = FL[v]; n0_ = len(LST); k0_ = len(K1T); r_ = pull2_one(nm)
                runs[v].append((LST[n0_:], K1T[k0_:])); del LST[n0_:]; del K1T[k0_:]
                if rep == 0: res[v]["PP"].append(np.array(r_["PP"]))
        for v in vs:
            nL = min(len(x[0]) for x in runs[v]); nK = min(len(x[1]) for x in runs[v])
            res[v]["L"] += [(min(x[0][i][0] for x in runs[v]), runs[v][0][0][i][1]) for i in range(nL)]; res[v]["K"] += [min(x[1][i] for x in runs[v]) for i in range(nK)]
    out = {}
    for v in vs:
        L = [a for a, b in res[v]["L"]]; K = res[v]["K"]; it = sum(b for a, b in res[v]["L"])
        dpp = max([float(np.abs(a - b).max()) for a, b in zip(res[v]["PP"], res[vs[0]]["PP"]) if a.shape == b.shape] + [0.0])
        out[v] = dict(level_n=len(L), level_mean=float(np.mean(L)), level_p95=float(np.percentile(L, 95)), level_max=float(np.max(L)), ms_per_iter=float(sum(L) / max(it, 1)), staged_mean=float(np.mean(K)), staged_p95=float(np.percentile(K, 95)), staged_n=len(K), max_pose_diff_mm_vs_first=dpp)
        log("PERF", v, json.dumps({k: round(x, 3) for k, x in out[v].items()}))
    RES["perf"] = out


T = dict(perf=t_perf, sweep=t_sweep, pull2=t_pull2, dbg=t_dbg, pull=t_pull, oldsolver=t_oldsolver, tasks=t_tasks, revisit=t_revisit, relmove=t_relmove, fade=t_fade, carry=t_carry, cross=t_cross, harm=t_harm)
for t in TESTS:
    t0 = time.time()
    try: T[t]()
    except Exception as e:
        import traceback; traceback.print_exc(); RES.setdefault("errors", []).append("%s: %r" % (t, e))
    RES.setdefault("seconds", {})[t] = round(time.time() - t0, 1)
try: RES["lvl_calls"] = dict(n=len(LST), mean_ms=float(np.mean([a for a, b in LST])) if LST else 0.0, p95_ms=float(np.percentile([a for a, b in LST], 95)) if LST else 0.0, max_ms=float(max([a for a, b in LST], default=0.0)), mean_iters=float(np.mean([b for a, b in LST])) if LST else 0.0, ms_per_iter=float(sum(a for a, b in LST) / max(sum(b for a, b in LST), 1)), ms_list=[round(a, 2) for a, b in LST], it_list=[b for a, b in LST])
except NameError: pass
RES["k1_time"] = dict(n=len(K1T), mean_ms=float(np.mean(K1T)) if K1T else 0.0, median_ms=float(np.median(K1T)) if K1T else 0.0, p95_ms=float(np.percentile(K1T, 95)) if K1T else 0.0, max_ms=float(np.max(K1T)) if K1T else 0.0, total_s=float(np.sum(K1T)) / 1e3 if K1T else 0.0)
RES["stats"] = dict(inner_calls=STATS["inner_calls"], inner_iters=STATS["inner_iters"], inner_real_s=round(STATS["inner_real_s"], 3), ms_per_iter=round(STATS["inner_real_s"] * 1e3 / max(STATS["inner_iters"], 1), 4))
if STATS["samples"]: np.save(os.path.join(OUT, "inner_%s_%s.npy" % (KIND, OPT.get("tag", "x"))), np.array(STATS["samples"], float))
log("STATS", RES["stats"])
json.dump(RES, open(os.path.join(OUT, "r_%s_%s_%s.json" % (KIND, VER, TAG)), "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else (int(o) if isinstance(o, np.integer) else (float(o) if isinstance(o, np.floating) else (bool(o) if isinstance(o, np.bool_) else str(o)))))
if RAW: np.savez_compressed(os.path.join(OUT, "raw_%s_%s_%s.npz" % (KIND, VER, TAG)), **{"%s##%s" % (k, f): v for k, d in RAW.items() for f, v in d.items()})
if CAPS:
    arr = {}
    for key, c in CAPS.items():
        for f_, v in c.items(): arr["%s|%s" % (key, f_)] = np.asarray(v, np.float32)
    arr["FACES"] = FACES if FACES is not None else np.zeros((0, 3), int); arr["parent"] = S.parent; arr["names"] = np.array(S.names)
    np.savez_compressed(os.path.join(OUT, "caps_%s_%s_%s.npz" % (KIND, VER, TAG)), **arr)
if os.environ.get("L1_PROF") == "1":
    _o = io.StringIO(); _st = pstats.Stats(_PR, stream=_o); _st.sort_stats("tottime").print_stats(45); open(os.path.join(OUT, "prof_%s.txt" % KIND), "w").write(_o.getvalue())
    _o = io.StringIO(); _st = pstats.Stats(_PR, stream=_o); _st.sort_stats("cumulative").print_stats(45); open(os.path.join(OUT, "profc_%s.txt" % KIND), "w").write(_o.getvalue())
log("DONE")
