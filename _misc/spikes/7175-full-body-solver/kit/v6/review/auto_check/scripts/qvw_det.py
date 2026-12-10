"""REVIEWER COPY of the tester's qvw.py (generic run_drag / pops / lag code = rvw.py v5.3 review, checked by diff). Changes marked REV.
Quadruped variant of the window-call harness rvw.py (v5.3 review, copied, generic functions unchanged: hand-like mouse paths, run_drag = the modal handler of the window with a real clock,
pops / lag / stills, exact replay). Only the subject (joint names, tasks, groups) is new. Imports the frozen kit (PUPPET_CODE, read only).

bforartists -b --factory-startup <copy.blend> --python qvw.py -- <variant> <out dir> <test[,test]> map=<map json> [k=v ...]
variant: auto (plain skeleton, automatic map: joint ids are DEF bone names), plain (plain skeleton, hand-corrected map), rigify (generated Rigify rig, hand map). The last two use the short joint names as ids.
"""
import sys, os, json, math, time, bisect
CODE = os.environ.get("PUPPET_CODE", os.path.dirname(os.path.abspath(__file__)).replace("\\", "/") + "/../code").replace("\\", "/")
for p_ in (CODE + "/solver", CODE):
    if p_ not in sys.path: sys.path.insert(0, p_)
import bpy
import numpy as np
import puppet as pp
import solve_puppet as SPm
# AUTOCHECK: simulated clock (pattern of review/scripts/dh.py): puppet.time increments 0, solve_puppet.time 1.15 ms per perf_counter call; harness measures with the same clock; +2 ms per write-back round
class _Clk: t = 0.0
CLK = _Clk()
class _TShim:
    def __init__(self, inc): self.inc = inc
    def perf_counter(self): CLK.t += self.inc; return CLK.t
    def __getattr__(self, n): return getattr(time, n)
pp.time = _TShim(0.0); SPm.time = _TShim(1.15e-3)
WB_MS = 2.0
def now_ms(): return CLK.t * 1e3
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


# ---- the subject: short joint names -> joint ids of the map
SHORTS = ["hips", "spine1", "spine2", "spine3", "chest", "neck", "neck2", "head", "head_end", "tail1", "tail2", "tail3", "tail4", "tail_end"]
for _s in ("L", "R"):
    SHORTS += ["scap_" + _s, "fth_" + _s, "fel_" + _s, "fwr_" + _s, "fpaw_" + _s, "fpaw_end_" + _s, "hth_" + _s, "hknee_" + _s, "hhock_" + _s, "hpaw_" + _s, "hpaw_end_" + _s]
BONE_OF = dict(hips="DEF-spine.004", spine1="DEF-spine.005", spine2="DEF-spine.006", spine3="DEF-spine.007", chest="DEF-spine.008", neck="DEF-spine.009", neck2="DEF-spine.010", head="DEF-spine.011",
               head_end="DEF-spine.011.tip", tail1="DEF-spine.003", tail2="DEF-spine.002", tail3="DEF-spine.001", tail4="DEF-spine", tail_end="DEF-spine.tip")
for _s in ("L", "R"):
    BONE_OF.update({"scap_" + _s: "DEF-shoulder." + _s, "fth_" + _s: "DEF-front_thigh." + _s, "fel_" + _s: "DEF-front_shin." + _s, "fwr_" + _s: "DEF-front_foot." + _s, "fpaw_" + _s: "DEF-front_toe." + _s,
                    "fpaw_end_" + _s: "DEF-front_toe.%s.tip" % _s, "hth_" + _s: "DEF-thigh." + _s, "hknee_" + _s: "DEF-shin." + _s, "hhock_" + _s: "DEF-foot." + _s, "hpaw_" + _s: "DEF-toe." + _s,
                    "hpaw_end_" + _s: "DEF-toe.%s.tip" % _s})


class QS:
    def __init__(self, kind, S, fwd, up):
        self.S = S; self.names = {s: (BONE_OF[s] if kind == "auto" else s) for s in SHORTS}
        self.names = {s: n for s, n in self.names.items() if n in S.idx}
        self.FWD = np.asarray(fwd, float); self.UP = np.asarray(up, float)
        self.LEFT = np.cross(self.UP, self.FWD); self.LEFT /= np.linalg.norm(self.LEFT); self.RIGHT = -self.LEFT
    def n(self, s): return self.names[s]
    def j(self, s): return self.S.idx[self.names[s]]
    def p(self, s): return self.S.P0[self.S.idx[self.names[s]]]
    def has(self, s): return s in self.names


MP = OPT["map"]
R = pp.Rig(MP, TMP); S = R.S; K = R.K
B = QS(KIND, S, R.fwd, R.up)
FWD, UP, RIGHT, LEFT = B.FWD, B.UP, B.RIGHT, B.LEFT
SOLV = R.make_solver("puppet") if OPT.get("solver", "puppet") == "puppet" else R.make_solver("press_e+")
if OPT.get("carry") and hasattr(SOLV, "carry_mode"): SOLV.carry_mode = OPT["carry"]
HAS_SETTLE = hasattr(pp.DragSession, "settle"); HAS_POLISH = hasattr(pp.DragSession, "polish")
VER = OPT.get("ver") or ("v53" if HAS_POLISH else ("v52" if HAS_SETTLE else "v51"))
TAG = OPT.get("tag", "_".join(TESTS))
MODE = OPT.get("mode", "fk")
mesh_objs = [bpy.data.objects[n] for n in R.map["meshes"]]
MM = K * 1e-3
SN = [s for s in SHORTS if B.has(s)]; SJ = [B.j(s) for s in SN]
RES = dict(kind=KIND, ver=VER, code=CODE, K=K, opt=OPT, map=MP, tuning={k: v for k, v in os.environ.items() if k.startswith("PUPPET_")},
           puppet_sha=__import__("hashlib").sha256(open(pp.__file__, "rb").read()).hexdigest()[:16])
FACES = None; CAPS = {}; RAW = {}
NOT_END = np.array([not S.is_end[i] for i in range(S.N)])
PAR = np.array(S.parent)
LO = np.asarray(S.lo, float); HI = np.asarray(S.hi, float)
log("VER", VER, "CODE", CODE, "K", K, "height", R.height / K, "N", S.N, "tuning", RES["tuning"])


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


REST_P = R.joint_world()[0].copy()
SEG0 = np.array([np.linalg.norm(REST_P[j] - REST_P[PAR[j]]) if PAR[j] >= 0 else 0.0 for j in range(S.N)])
GROUPS = {"legHL": ["hth_L", "hknee_L", "hhock_L", "hpaw_L", "hpaw_end_L"], "legHR": ["hth_R", "hknee_R", "hhock_R", "hpaw_R", "hpaw_end_R"],
          "legFL": ["fth_L", "fel_L", "fwr_L", "fpaw_L", "fpaw_end_L"], "legFR": ["fth_R", "fel_R", "fwr_R", "fpaw_R", "fpaw_end_R"], "tail": ["tail1", "tail2", "tail3", "tail4", "tail_end"]}
TRUNK = ["hips", "spine1", "spine2", "spine3", "chest", "neck", "neck2", "head", "head_end", "scap_L", "scap_R"]


def limb_of(short):
    for k, v in GROUPS.items():
        if short in v: return v
    return [short]


def pinspec(lst):
    out = []
    for s, k in lst:
        if s.startswith("paw"):                     # pawHL, pawHR, pawFL, pawFR: ball of the paw (position + orientation) and the toe tip (position)
            h, sd = s[3], s[4]; pre = "hpaw" if h == "H" else "fpaw"
            out += [dict(joint=B.n("%s_%s" % (pre, sd)), kind="both"), dict(joint=B.n("%s_end_%s" % (pre, sd)), kind="loc")]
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


def run_drag(dname, events, pins=(), locks=(), mid=None, exact=None, cap_ms=None, action_at_release=None, still_after=None):
    """events: ("mv", point, label) / ("pause", ms). mid: {event index (of `events`): fn(sess)}. action_at_release: None (release) | "cancel".
    Returns a record with per-frame arrays (one frame = one call = one redraw) and summary numbers."""
    exact = EXACT if exact is None else exact
    dj = B.j(dname)
    pose = R.read_pose()[0]; P0, D0 = R.joint_world(); pose_press = pose.copy()
    snap = R.snapshot([it[0] for it in R.plan(MODE)]) if action_at_release == "cancel" else None
    Xs = mesh_world() if action_at_release == "cancel" else None
    sess = pp.DragSession(R, SOLV, MODE, pinned=[]).press(pose.copy(), dj, pin_specs=list(pins), locks=list(locks), authored=False)
    tl = []; t = 0.0
    for k, e in enumerate(events):
        if e[0] == "mv": tl.append((t, k, np.asarray(e[1], float), e[2])); t += EV_MS
        elif e[0] == "pause": t += float(e[1])
    t_release = t; ev_t = [x[0] for x in tl]
    fr = dict(kind=[], t0=[], t1=[], tk=[], mouse=[], jump=[], jumpj=[], deg=[], degj=[], djmove=[], miss=[], live=[], slip=[], slip_deg=[], ms=[], pending=[], tight=[], lim=[], stretch=[], Psol=[], toggled=[], Prig=[], gap=[])
    st = dict(clock=0.0, last_end=-1e9, last_start=-1e9, last_mouse=-1e9, mpend=False, latest=None, latest_k=-1, solved_k=-1, prev_t=pose.P[dj].copy(), tog=False)
    if hasattr(sess, "clock_fn"): sess.clock_fn = lambda: st["clock"] / 1000.0   # V6 (item 6): simulated clock for the fade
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
        fr["lim"].append(limit_violation_deg(sess.pose)); fr["stretch"].append(stretch_mm(P)); fr["Psol"].append(np.asarray(sess.pose.P, float).copy()); fr["Prig"].append(P.copy()); fr["gap"].append(float(np.linalg.norm(P - np.asarray(sess.pose.P, float), axis=1).max() / MM)); fr["toggled"].append(st["tog"]); st["tog"] = False
        if kind == "step": st["prev_t"] = tgt.copy()
        Pprev[0], Dprev[0] = P, D

    def call(kind):
        if CAPTW and kind == "step" and TW: TW[-1]["closed"] = True
        if CAPTW and kind == "polish" and fr["kind"] and fr["kind"][-1] == "step": TW.append(dict(before=mesh_world(), P_before=R.joint_world()[0].copy(), f=len(fr["kind"])))
        t0c = st["clock"]; t0 = now_ms(); nr0 = len(getattr(sess, "rounds", []))
        if kind == "step": sess.step(R.to_world(st["latest"]))
        elif kind == "settle": sess.settle()
        else: sess.polish()
        ms = now_ms() - t0 + WB_MS * float(sum(getattr(sess, "rounds", [])[nr0:]))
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
    t0 = now_ms(); nr0 = len(getattr(sess, "rounds", []))
    rel = sess.release(max_ms=cap_ms) if HAS_POLISH and cap_ms is not None else sess.release()
    rel_ms = now_ms() - t0 + WB_MS * float(sum(getattr(sess, "rounds", [])[nr0:]))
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




# ------------------------------------------------------------------------------------------------ quadruped: bend angles, summary
BEND = {}
for _s in ("L", "R"):
    BEND.update({"hknee_" + _s: ("hth_" + _s, "hknee_" + _s, "hhock_" + _s), "hhock_" + _s: ("hknee_" + _s, "hhock_" + _s, "hpaw_" + _s),
                 "fel_" + _s: ("fth_" + _s, "fel_" + _s, "fwr_" + _s), "fwr_" + _s: ("fel_" + _s, "fwr_" + _s, "fpaw_" + _s)})
BEND = {k: tuple(B.j(x) for x in v) for k, v in BEND.items() if all(B.has(x) for x in (k,) + (BEND[k] if False else ()))} if False else {k: tuple(B.j(x) for x in v) for k, v in BEND.items() if all(B.has(x) for x in v)}


def bend_deg(P, tri):
    """signed bend angle (deg) of the joint tri[1] about the lateral axis: > 0 = turns toward ... (sign only compared with the rest value)"""
    P = np.asarray(P, float); d1 = P[..., tri[1], :] - P[..., tri[0], :]; d2 = P[..., tri[2], :] - P[..., tri[1], :]
    return np.degrees(np.arctan2(np.cross(d1, d2) @ LEFT, (d1 * d2).sum(-1)))


REST_BEND = {k: float(bend_deg(REST_P, t)) for k, t in BEND.items()}


def bend_report(Ps):
    """per joint: rest angle, min and max over the shown frames, frames with the OPPOSITE sign of the rest angle (past 10 deg; only where the rest angle is over 8 deg)"""
    out = {}; Ps = np.asarray(Ps, float)
    for k, t in BEND.items():
        a = bend_deg(Ps, t); r = REST_BEND[k]
        opp = int(((a * r < 0) & (np.abs(a) > 10.0)).sum()) if abs(r) > 8.0 else None
        out[k] = dict(rest=round(r, 1), min=round(float(a.min()), 1), max=round(float(a.max()), 1), opposite_frames=opp)
    return out


# REV (Q5 anatomy): per shown frame, the signed sagittal bend (about the character's left axis) at the trunk joints and the limb joints, as a change from rest; and frames where a limb joint
# bends to the side opposite to its rest bend by more than 10 deg (also for the carpus, whose rest bend is only 4.6 deg and which bend_report skips)
ANAT = {"spine1": ("hips", "spine1", "spine2"), "spine2": ("spine1", "spine2", "spine3"), "spine3": ("spine2", "spine3", "chest"), "chest": ("spine3", "chest", "neck"), "neck": ("chest", "neck", "neck2"),
        "neck2": ("neck", "neck2", "head"), "head": ("neck2", "head", "head_end")}
for _s in ("L", "R"):
    ANAT.update({"fel_" + _s: ("fth_" + _s, "fel_" + _s, "fwr_" + _s), "fwr_" + _s: ("fel_" + _s, "fwr_" + _s, "fpaw_" + _s), "fpaw_" + _s: ("fwr_" + _s, "fpaw_" + _s, "fpaw_end_" + _s),
                 "hknee_" + _s: ("hth_" + _s, "hknee_" + _s, "hhock_" + _s), "hhock_" + _s: ("hknee_" + _s, "hhock_" + _s, "hpaw_" + _s), "hpaw_" + _s: ("hhock_" + _s, "hpaw_" + _s, "hpaw_end_" + _s)})
ANAT = {k: tuple(B.j(x) for x in v) for k, v in ANAT.items() if all(B.has(x) for x in v)}
ANAT_REST = {k: float(bend_deg(REST_P, t)) for k, t in ANAT.items()}


def anat_report(Ps):  # REV
    Ps = np.asarray(Ps, float); out = {}
    for k, t in ANAT.items():
        a = bend_deg(Ps, t); r = ANAT_REST[k]; d = a - r
        d3 = []
        v1 = Ps[:, t[1]] - Ps[:, t[0]]; v2 = Ps[:, t[2]] - Ps[:, t[1]]
        c = np.clip((v1 * v2).sum(-1) / (np.linalg.norm(v1, axis=-1) * np.linalg.norm(v2, axis=-1) + 1e-12), -1, 1); a3 = np.degrees(np.arccos(c))
        out[k] = dict(rest=round(r, 1), dmin=round(float(d.min()), 1), dmax=round(float(d.max()), 1), bend3d_max=round(float(a3.max()), 1),
                      wrong_side_frames=int(((a * np.sign(r if abs(r) > 1.0 else 1.0) < -10.0)).sum()) if abs(r) > 1.0 else None)
    return out


def summarize(rec, pins_short):
    fr = rec["frames"]; pp_ = pops(fr); dj = rec["dj"]; dshort = SN[SJ.index(dj)] if dj in SJ else S.names[dj]
    limb = limb_of(dshort) if dshort not in TRUNK else [dshort]
    free = [s for s in SN if s not in limb and s not in pins_short]
    d = np.linalg.norm(rec["P1"] - rec["P0"], axis=1) / MM
    mv = [k for k in range(len(fr["kind"])) if fr["kind"][k] == "step"]; st = [k for k in range(len(fr["kind"])) if fr["kind"][k] == "settle"]; po = [k for k in range(len(fr["kind"])) if fr["kind"][k] == "polish"]
    lg, la = lag_stats(rec); stills = still_periods(rec)
    t_last = rec["tl"][-1][0]; live = [fr["live"][k] for k in range(len(fr["kind"])) if fr["t1"][k] <= t_last]
    vx = np.array(fr.get("vs_exact", []), float); vx = vx[np.isfinite(vx)] if vx.size else vx
    tl_t = [x[0] for x in rec["tl"]]; work = np.zeros(len(tl_t))
    for k in range(len(fr["kind"])):
        q = bisect.bisect_right(tl_t, fr["t0"][k]) - 1
        if q >= 0: work[q] += fr["ms"][k]
    gaps = rec["sess"].gaps; rounds = rec["sess"].rounds
    br = bend_report([np.asarray(x) for x in fr["Prig"]])
    dd = lambda s: round(float(d[B.j(s)]), 1) if B.has(s) else None
    return dict(dragged=dshort, events=len(rec["tl"]), steps=len(mv), coalesced=len(rec["tl"]) - len(set(fr["tk"][k] for k in mv)), settle_calls=len(st), polish_calls=len(po),
                pops=len(pp_), pops_in_reach=sum(1 for p in pp_ if p["where"] == "in reach"), pops_out=sum(1 for p in pp_ if p["where"] == "out of reach"), pops_lag=sum(1 for p in pp_ if p["where"] == "lagging"),
                pop_max_mm=max([p["mm"] for p in pp_], default=0.0), pop_max_in_reach=max([p["mm"] for p in pp_ if p["where"] == "in reach"], default=0.0), pop_max_out=max([p["mm"] for p in pp_ if p["where"] == "out of reach"], default=0.0),
                pop_max_deg=max([p["deg"] for p in pp_], default=0.0), pop_list=pp_[:12],
                jump_max_mm=round(max(fr["jump"]) if fr["jump"] else 0, 1), slip_max_mm=round(max(fr["slip"], default=0), 2), slip_max_deg=round(max(fr["slip_deg"], default=0), 2),
                lim_max_deg=round(max(fr["lim"], default=0), 3), stretch_max_mm=round(max(fr["stretch"], default=0), 3),
                slip_release_mm=round(rec["slip_release_mm"], 2), miss_release_mm=round(rec["miss_release_mm"], 2), release_jump_mm=round(rec["release_jump_mm"], 2), pending_at_release=rec["pending_at_release"], tight_at_release=rec["tight_at_release"],
                release_vs_exact_mm=(round(rec["release_vs_exact_mm"], 3) if rec.get("release_vs_exact_mm") is not None else None),
                shown_vs_exact=dist(vx) if vx.size else None,
                free_moved_mm=round(float(max([d[B.j(s)] for s in free], default=0)), 1), free_worst=(max(free, key=lambda s: d[B.j(s)]) if free else None),
                moved=dict(hips=dd("hips"), chest=dd("chest"), head_end=dd("head_end"), tail_end=dd("tail_end"), pawHL=dd("hpaw_L"), pawHR=dd("hpaw_R"), pawFL=dd("fpaw_L"), pawFR=dd("fpaw_R")),
                step_ms=dist([fr["ms"][k] for k in mv]), settle_ms=dist([fr["ms"][k] for k in st]) if st else None, polish_ms=dist([fr["ms"][k] for k in po]) if po else None, release_ms=round(rec["release_ms"], 1),
                release_info=rec.get("release_info"), work_per_event_ms=dist(work), over33_frac=round(float(np.mean(work > 33.0)), 3),
                pending_frac=round(float(np.mean([fr["pending"][k] for k in mv])) if mv else 0.0, 3), lag_ms=dist(lg), lag_att_ms=dist(la), lag_over100=int((lg > 100).sum()), behind_live_mm=dist(live),
                gap_mm=dist(gaps), gap_frames_mm=dist(fr["gap"]), rounds=dict(mean=round(float(np.mean(rounds)), 2) if rounds else 0, max=int(max(rounds)) if rounds else 0),
                bend=br, anat=anat_report([np.asarray(x) for x in fr["Prig"]]), stills=stills,  # REV: anat
                 twitch_max_mm=max([s_["twitch_mm"] for s_ in stills], default=0.0), twitch_last_ms=max([s_["last_move_ms"] for s_ in stills], default=0.0), unfollowed=rec["unfollowed"])


# ------------------------------------------------------------------------------------------------ tasks
def pw(*names):
    d = {"HL": "pawHL", "HR": "pawHR", "FL": "pawFL", "FR": "pawFR"}
    return [(d[n], "both") for n in names]


def tasks():
    p = B.p; m = MM * 1000.0
    F, U, Rt, Lt = FWD, UP, RIGHT, LEFT
    four = pw("HL", "HR", "FL", "FR")
    T = [
        ("Q01 sit: 4 paws pinned, hips down, shift weight", [
            dict(j="hips", to=[p("hips") - 0.14 * U * m], pins=four),
            dict(j="hips", to=[p("hips") + (-0.14 * U + 0.10 * Rt) * m], pins=four),
            dict(j="hips", to=[p("hips") + (-0.22 * U - 0.04 * F) * m], pins=four)]),
        ("Q02 play bow: 4 paws pinned, chest down", [
            dict(j="chest", to=[p("chest") + (-0.20 * U + 0.02 * F) * m], pins=four),
            dict(j="chest", to=[p("chest") + (-0.30 * U + 0.10 * F) * m], pins=four + [("hips", "loc")]),
            dict(j="chest", to=[p("chest") + (-0.26 * U + 0.14 * F + 0.06 * Lt) * m], pins=four + [("hips", "loc")])]),
        ("Q03 lift one front paw, place it forward", [
            dict(j="fpaw_L", to=[p("fpaw_L") + (0.12 * U + 0.10 * F) * m], pins=pw("HL", "HR", "FR")),
            dict(j="fpaw_L", to=[p("fpaw_L") + (0.20 * U + 0.22 * F) * m], pins=pw("HL", "HR", "FR")),
            dict(j="fpaw_L", to=[p("fpaw_L") + (0.04 * U + 0.28 * F) * m], pins=pw("HL", "HR", "FR"))]),
        ("Q04 rear up: hind paws pinned, chest up", [
            dict(j="chest", to=[p("chest") + (0.30 * U - 0.05 * F) * m], pins=pw("HL", "HR")),
            dict(j="chest", to=[p("chest") + (0.50 * U - 0.15 * F) * m], pins=pw("HL", "HR")),
            dict(j="head_end", to=[p("head_end") + (0.50 * U + 0.05 * F) * m], pins=pw("HL", "HR") + [("hips", "loc")])]),
        ("Q05 head: look aside, then down to the ground", [
            dict(j="head_end", to=[p("head_end") + (0.25 * Lt + 0.10 * F) * m], pins=four),
            dict(j="head_end", to=[p("head_end") + (0.10 * F - 0.78 * U) * m], pins=four),
            dict(j="head_end", to=[p("head_end") + (0.14 * F - 0.72 * U + 0.06 * Rt) * m], pins=four + [("hips", "loc")])]),
        ("Q06 tail: right-up, straight up, left-down", [
            dict(j="tail_end", to=[p("tail_end") + (0.25 * Rt + 0.15 * U) * m], pins=four),
            dict(j="tail_end", to=[p("tail_end") + (0.38 * U - 0.04 * F) * m], pins=four),
            dict(j="tail_end", to=[p("tail_end") + (0.30 * Lt - 0.04 * U) * m], pins=four)]),
        ("Q07 hind step: pull one hind paw forward", [
            dict(j="hpaw_L", to=[p("hpaw_L") + (0.25 * F + 0.06 * U) * m], pins=pw("HR", "FL", "FR")),
            dict(j="hpaw_L", to=[p("hpaw_L") + (0.40 * F + 0.08 * U) * m], pins=pw("HR", "FL", "FR")),
            dict(j="hpaw_L", to=[p("hpaw_L") + (0.30 * F) * m], pins=pw("HR", "FL", "FR"))]),
        ("Q08 nothing pinned: drag the hips", [
            dict(j="hips", to=[p("hips") + 0.30 * F * m], pins=[]),
            dict(j="hips", to=[p("hips") + (0.30 * F + 0.20 * Lt + 0.10 * U) * m], pins=[]),
            dict(j="hips", to=[p("hips") + (0.10 * F - 0.12 * U) * m], pins=[])]),
        ("Q09 head down, pin placed mid-drag", [
            dict(j="head_end", to=[p("head_end") + (0.10 * F - 0.40 * U) * m], pins=four, mid=(0.5, "pin", "chest", "loc")),
            dict(j="head_end", to=[p("head_end") + (0.05 * F - 0.50 * U + 0.25 * Lt) * m], pins=four + [("chest", "loc")])]),
        ("Q10 hind knee (stifle) forward and up", [
            dict(j="hknee_L", to=[p("hknee_L") + (0.12 * F + 0.10 * U) * m], pins=pw("HR", "FL", "FR")),
            dict(j="hknee_L", to=[p("hknee_L") + (0.20 * F + 0.18 * U) * m], pins=pw("HR", "FL", "FR"))]),
        ("Q11 stretch: front paws pinned, hips up and back", [
            dict(j="hips", to=[p("hips") + (0.15 * U - 0.10 * F) * m], pins=pw("FL", "FR")),
            dict(j="hips", to=[p("hips") + (0.25 * U - 0.12 * F) * m], pins=pw("FL", "FR")),
            dict(j="chest", to=[p("chest") + (-0.10 * U + 0.05 * F) * m], pins=pw("FL", "FR") + [("hips", "loc")])]),
        ("Q12 hind paw to the belly, then to the chest", [
            dict(j="hpaw_L", to=[p("hth_L") + (0.18 * F - 0.05 * U) * m], pins=pw("HR", "FL", "FR")),
            dict(j="hpaw_L", to=[p("hth_L") + (0.32 * F + 0.02 * U) * m], pins=pw("HR", "FL", "FR"))]),
        ("Q13 flip probe: hind paw back and up, hock dragged", [
            dict(j="hpaw_L", to=[p("hpaw_L") + (-0.30 * F + 0.18 * U) * m], pins=pw("HR", "FL", "FR")),
            dict(j="hhock_L", to=[p("hhock_L") + (-0.20 * F + 0.20 * U) * m], pins=pw("HR", "FL", "FR")),
            dict(j="hhock_L", to=[p("hhock_L") + (0.20 * F + 0.10 * U) * m], pins=pw("HR", "FL", "FR"))]),
    ]
    return T


def t_tasks():
    rows = []
    routes = OPT.get("routes", "A,B").split(",")
    for ti, (name, drags) in enumerate(tasks()):
        if not want(name.split()[0]): continue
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
                rec = run_drag(dg["j"], ev, pins=pins, locks=dg.get("locks", []), mid=mid, cap_ms=250.0)
                sm = summarize(rec, pin_shorts(pins) + ([dg["mid"][2]] if dg.get("mid") else []))
                sm["drag"] = di; sm["P1"] = {s: (rec["P1"][B.j(s)] / MM).round(2).tolist() for s in SN}; sm["target"] = (np.asarray(dg["to"][-1]) / MM).round(2).tolist()
                out.append(sm)
                fr = rec["frames"]
                RAW["%s|%s|%d" % (name.split()[0], rt, di)] = dict(**{k: np.array(v) for k, v in fr.items() if k not in ("jumpj", "degj", "kind", "Psol", "Prig")},
                                                                   kind=np.array([{"settle": 0, "step": 1, "polish": 2}[x] for x in fr["kind"]]), ev_t=np.array([x[0] for x in rec["tl"]]),
                                                                   ev_kind=np.array([{"main": 1, "correct": 2, "jump": 3}.get(x[3], 0) for x in rec["tl"]]), djP=np.array([q[dj] for q in fr["Psol"]]) / MM,
                                                                   ev_P=np.array([x[2] for x in rec["tl"]]) / MM)
                log("DRAG", name.split()[0], rt, di, json.dumps({k: v for k, v in sm.items() if k not in ("P1", "target", "pop_list", "stills", "bend")}))
                if sm["pop_list"]: log("  POPS", json.dumps(sm["pop_list"][:6]))
                log("  BEND", json.dumps({k: (v["min"], v["max"], v["opposite_frames"]) for k, v in sm["bend"].items()}))
            CAPS["%s_%s" % (name.split()[0], rt)] = dict(X0=X0, X1=mesh_world(), P0=Pstart / MM / 1000.0, P1=R.joint_world()[0] / MM / 1000.0, target=np.asarray(drags[-1]["to"][-1]) / MM / 1000.0)
            rows.append(dict(task=name, route=rt, drags=out, seconds=0.0))
    RES["tasks"] = rows


# ---------------------------------------------------------------------------------- same mouse point = same pose
def t_revisit():
    m = MM * 1000; rows = []; four = pw("HL", "HR", "FL", "FR")
    cases = [("hips | 4 paws", "hips", four, -0.12 * UP + 0.04 * FWD, 0.10 * RIGHT), ("chest | 4 paws", "chest", four, -0.18 * UP + 0.06 * FWD, 0.08 * RIGHT),
             ("head_end | 4 paws", "head_end", four, -0.35 * UP + 0.10 * FWD, 0.15 * LEFT), ("tail_end | 4 paws", "tail_end", four, 0.20 * UP, 0.15 * RIGHT),
             ("fpaw | 3 paws", "fpaw_L", pw("HL", "HR", "FR"), 0.12 * UP + 0.12 * FWD, 0.08 * LEFT), ("hknee | 3 paws", "hknee_L", pw("HR", "FL", "FR"), 0.10 * UP + 0.10 * FWD, 0.08 * LEFT),
             ("hips | nothing pinned", "hips", [], 0.15 * FWD + 0.05 * UP, 0.10 * LEFT)]
    for lab, dname, pins, off, det in cases:
        if not want(lab): continue
        dj = B.j(dname); reset(); a = R.joint_world()[0][dj]; Bp = a + off * m; Cp = Bp + det * m
        ev = evs(smooth(a, Bp, 30), 0) + [("pause", 400)] + evs(smooth(Bp, Cp, 20), 0) + evs(smooth(Cp, Bp, 20), 0) + [("pause", 400)]
        rec = run_drag(dname, ev, pins=pinspec(pins), cap_ms=250.0, exact=False)
        fr = rec["frames"]; tl = rec["tl"]; kB1 = 29; kB2 = len(tl) - 1
        f_arr1 = max(f for f in range(len(fr["kind"])) if fr["kind"][f] == "step" and fr["tk"][f] == kB1)
        f_end1 = max(f for f in range(len(fr["kind"])) if fr["t0"][f] < tl[kB1 + 1][0])
        f_arr2 = max(f for f in range(len(fr["kind"])) if fr["kind"][f] == "step" and fr["tk"][f] == kB2)
        f_end2 = len(fr["kind"]) - 1; Ps = fr["Psol"]
        reset(); r1 = run_drag(dname, evs(smooth(a, Bp, 30), 0) + [("pause", 400)], pins=pinspec(pins), cap_ms=250.0, exact=False)
        Pone_rel = r1["Psol_rel"]
        row = dict(case=lab, B_arrival_1_vs_2=round(jmm(Ps[f_arr1], Ps[f_arr2]), 3), B_polished_1_vs_2=round(jmm(Ps[f_end1], Ps[f_end2]), 3), polish_twitch_1=round(jmm(Ps[f_end1], Ps[f_arr1]), 3),
                   release_vs_polished_2=round(jmm(rec["Psol_rel"], Ps[f_end2]), 3), release_detour_vs_oneway=round(jmm(rec["Psol_rel"], Pone_rel), 3), miss_B=round(float(np.linalg.norm(Ps[f_end2][dj] - Bp) / MM), 2))
        rows.append(row); log("REVISIT", json.dumps(row))
    RES["revisit"] = rows


# ---------------------------------------------------------------------------------- carry modes
def t_carry():
    m = MM * 1000; rows = []; four = pw("HL", "HR", "FL", "FR")
    cases = [("C1 hips sideways 250, nothing pinned", "hips", [], [0.25 * LEFT]),
             ("C2 hips forward-down 200, nothing pinned", "hips", [], [0.20 * FWD - 0.10 * UP]),
             ("C3 chest up-forward 250, nothing pinned", "chest", [], [0.25 * UP + 0.10 * FWD]),
             ("C4 chest down 200, hind paws pinned", "chest", pw("HL", "HR"), [-0.20 * UP + 0.05 * FWD]),
             ("C5 hips sideways 250, front paws pinned", "hips", pw("FL", "FR"), [0.25 * LEFT]),
             ("C6 hips down 200, 4 paws pinned", "hips", four, [-0.20 * UP])]
    parts = ["hips", "chest", "head_end", "tail_end", "hpaw_L", "hpaw_R", "fpaw_L", "fpaw_R", "hhock_L", "fel_L"]
    for lab, dname, pins, offs in cases:
        if not want(lab.split()[0]): continue
        reset(); dj = B.j(dname); a = R.joint_world()[0][dj]; X0 = mesh_world()
        pts = []; cur = a
        for o in offs: pts += smooth(cur, a + o * m, 40); cur = a + o * m
        rec = run_drag(dname, evs(pts, 400), pins=pinspec(pins), cap_ms=250.0, exact=False); sm = summarize(rec, pin_shorts(pinspec(pins)))
        P0, P1 = rec["P0"], rec["P1"]
        mv = {s: (np.round((P1[B.j(s)] - P0[B.j(s)]) / MM, 0)).tolist() for s in parts if B.has(s)}
        row = dict(case=lab, carry=getattr(SOLV, "carry_mode", "-"), dragged_target_mm=(np.round((pts[-1] - a) / MM, 0)).tolist(), moved_mm=mv, miss=sm["miss_release_mm"], slip_max=sm["slip_max_mm"], pops=sm["pops"], pop_max=sm["pop_max_mm"],
                   pops_in_reach=sm["pops_in_reach"], bend=sm["bend"])
        CAPS["carry_%s" % lab.split()[0]] = dict(X0=X0, X1=mesh_world(), P1=P1 / m, target=pts[-1] / m)
        rows.append(row); log("CARRY", json.dumps({k: v for k, v in row.items() if k != "bend"}))
    RES["carry"] = rows


# ---------------------------------------------------------------------------------- toggles with the mouse still
def t_toggle():
    m = MM * 1000; rows = []; four = pw("HL", "HR", "FL", "FR")
    cases = [("pin hips loc", lambda s: s.set_pin(B.n("hips"), "loc")), ("pin chest both", lambda s: s.set_pin(B.n("chest"), "both")), ("pin tail_end loc", lambda s: s.set_pin(B.n("tail_end"), "loc")),
             ("unpin front paw L", lambda s: [s.clear_pin(B.n("fpaw_L")), s.clear_pin(B.n("fpaw_end_L"))]), ("lock neck", lambda s: s.toggle_lock(B.n("neck"), True, True)),
             ("lock hips rot", lambda s: s.toggle_lock(B.n("hips"), False, True))]
    for lab, fn in cases:
        for where, off in (("in reach", 0.08 * FWD - 0.20 * UP), ("out of reach", 0.20 * FWD - 0.80 * UP)):
            reset(); dj = B.j("head_end"); a = R.joint_world()[0][dj]; X = a + off * m
            ev = evs(smooth(a, X, 40), 300) + [("mv", X, "still")] * 3 + [("pause", 1200)]
            kt = 41
            rec = run_drag("head_end", ev, pins=pinspec(four), mid={kt: fn}, cap_ms=250.0, exact=False)
            fr = rec["frames"]; f_t = next((f for f in range(len(fr["kind"])) if fr["toggled"][f]), None)
            after = list(range(f_t, len(fr["kind"]))) if f_t is not None else []
            jumps = [fr["jump"][f] for f in after]
            row = dict(toggle=lab, where=where, first_frame_mm=round(jumps[0], 2) if jumps else None, max_frame_mm=round(max(jumps, default=0), 2), total_creep_mm=round(float(sum(jumps)), 1), pending_calls=int(sum(fr["pending"][f] for f in after)),
                       release_jump_mm=round(rec["release_jump_mm"], 2))
            rows.append(row); log("TOGGLE", json.dumps(row))
    RES["toggle"] = rows


# ---------------------------------------------------------------------------------- do no harm
def t_harm():
    m = MM * 1000; out = {}; sc = bpy.context.scene; four = pw("HL", "HR", "FL", "FR")
    rows = []
    for dname, pins in [("fpaw_L", pw("HL", "HR", "FR")), ("hips", four), ("head_end", four), ("tail_end", four), ("hips", [])]:
        reset(); dj = B.j(dname); Xs = mesh_world(); a = R.joint_world()[0][dj]; nk0 = R.count_keys()
        rec = run_drag(dname, [("mv", a.copy(), "main")] * 6 + [("pause", 400)], pins=pinspec(pins), exact=False, cap_ms=250.0)
        after = float(np.linalg.norm(mesh_world() - Xs, axis=1).max() * 1e3)
        rows.append(dict(dragged=dname, pins=len(pins), mesh_after_mm=round(after, 4), keys_added=R.count_keys() - nk0, polish_calls=rec["frames"]["kind"].count("polish")))
        log("TOUCH", rows[-1])
    out["touch"] = rows
    rows = []
    for dname, pins, off in [("fpaw_L", pw("HL", "HR", "FR"), 0.15 * UP + 0.15 * FWD), ("head_end", four, -0.4 * UP + 0.1 * FWD), ("hips", four, -0.12 * UP + 0.04 * FWD), ("tail_end", [], 0.2 * UP + 0.2 * RIGHT)]:
        for how in ("pending jump", "mid-fade", "during polish"):
            reset(); dj = B.j(dname); a = R.joint_world()[0][dj]
            if how == "pending jump": ev = evs(smooth(a, a + off * m, 10), 0) + [("mv", a + 1.6 * off * m, "jump")]; mid = None; prs = pinspec(pins)
            elif how == "mid-fade": ev = evs(smooth(a, a + off * m, 10), 0) + [("pause", 40)]; mid = {9: (lambda s: [s.clear_pin(B.n("hpaw_R")), s.clear_pin(B.n("hpaw_end_R"))])}; prs = pinspec(pins + pw("HR"))
            else: ev = evs(smooth(a, a + off * m, 10), 0) + [("pause", 45)]; mid = None; prs = pinspec(pins)
            rec = run_drag(dname, ev, pins=prs, mid=mid, exact=False, action_at_release="cancel")
            fr = rec["frames"]
            rows.append(dict(dragged=dname, how=how, pending_last=fr["pending"][-1], last_kind=fr["kind"][-1], cancel_mesh_mm=round(rec["cancel_mesh_mm"], 4)))
            log("CANCEL", rows[-1])
    out["cancel"] = rows
    rows = []
    for dname, pins, off in [("fpaw_L", pw("HL", "HR", "FR"), 0.15 * UP + 0.15 * FWD), ("hips", four, -0.12 * UP + 0.04 * FWD), ("head_end", four, -0.4 * UP + 0.1 * FWD)]:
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
    for f, dname, pins, off, how in [(16, "fpaw_L", pw("HL", "HR", "FR"), 0.12 * UP + 0.12 * FWD, "paw path, polish"), (16, "head_end", four, -0.5 * UP + 0.2 * FWD, "jump, release pending"),
                                     (11, "hips", four + [("tail_end", "loc")], -0.1 * UP + 0.05 * FWD, "release mid-fade")]:
        build(); A0 = frames(); sc.frame_set(f); R.vl.update(); dj = B.j(dname); a = R.joint_world()[0][dj]
        if how.startswith("paw path"): rec = run_drag(dname, evs(smooth(a, a + off * m, 30), 300), pins=pinspec(pins), exact=False, cap_ms=250.0)
        elif how.startswith("jump"): rec = run_drag(dname, [("mv", a + off * m, "jump")], pins=pinspec(pins), exact=False, cap_ms=250.0)
        else: rec = run_drag(dname, evs(smooth(a, a + off * m, 10), 0) + [("pause", 50)], pins=pinspec(pins), mid={9: (lambda s: s.clear_pin(B.n("tail_end")))}, exact=False, cap_ms=250.0)
        n = R.key_controls(rec["sess"].controls, f, switch_props=False); A1 = frames(); ch = {g: float(np.linalg.norm(A1[g] - A0[g], axis=1).max() * 1e3) for g in FR}
        rows.append(dict(frame=f, dragged=dname, how=how, pending_at_release=rec["pending_at_release"], keys=n, at_drag_frame_mm=round(ch[f], 1), keyed_frames_mm={g: round(ch[g], 4) for g in (1, 11, 21, 31) if g != f},
                         after_last_key_max=round(max(ch[g] for g in range(32, 41)), 4)))
        log("KEYED", rows[-1])
    out["keyed"] = rows
    RES["harm"] = out


# ---------------------------------------------------------------------------------- REV: Q2 reach. Is the target out of reach, or does the staged solver stop short?
# Oracle: the same skeleton, the same joint limits (clamp), the same pins (paw position + orientation, toe tip), NO posture prior to speak of (mu 1e-7), no stages, many iterations,
# continuation from rest to the target in 40 sub-steps: the reachable point nearest to the target. Its pose is an FK pose (rotation per joint inside the limits), written to the rig's
# FK controls and read back (proof that the rig shows it). Then the window drag to (a) the tester's target and (b) the oracle's reachable point.
import solve_puppet as SPR  # REV
from skel_gen import Pose as PoseR  # REV


def oracle(dname, pins_short, target, n_sub=40, iters=200):  # REV
    dj = B.j(dname); P0 = S.P0.copy(); rest = PoseR(S)
    pins = []; rot = []
    for ps, _k in pins_short:
        if ps.startswith("paw"):
            h, sd = ps[3], ps[4]; pre = "hpaw" if h == "H" else "fpaw"; a = B.j("%s_%s" % (pre, sd)); b = B.j("%s_end_%s" % (pre, sd)); pins += [(a, P0[a].copy()), (b, P0[b].copy())]; rot.append(a)
        else: j = B.j(ps); pins.append((j, P0[j].copy()))
    inn = SPR.PuppetSolver(S, preset="press", mu=1e-7, max_iter=iters, lam_min=1e-4, drag_clamp=0.05 * R.scale, w_pin=3000.0, w_drag=30.0, orient_w=3000.0)
    best = None
    for mode in ("path", "direct"):
        p = rest.copy(); ref = SPR.Reference.from_pose(rest)
        seq = [P0[dj] + (np.asarray(target) - P0[dj]) * (k + 1) / n_sub for k in range(n_sub)] if mode == "path" else [np.asarray(target)]
        for t in seq: p = inn.solve(p, pins, (dj, t), ref=ref, pin_rot=rot)
        pin_err = max([float(np.linalg.norm(p.P[j] - x)) for j, x in pins], default=0.0) / MM
        miss = float(np.linalg.norm(p.P[dj] - np.asarray(target))) / MM
        if best is None or (pin_err < 2.0 and miss < best[1]) or best[2] >= 2.0: best = (p, miss, pin_err, mode)
    return best  # pose, miss mm, worst pin error mm, mode


def t_reach():  # REV
    m = MM * 1000; rows = []; four = pw("HL", "HR", "FL", "FR")
    cases = [("R1 bow: chest down-forward, 4 paws", "chest", four, -0.30 * UP + 0.10 * FWD),
             ("R1b bow deeper: chest down 0.26 fwd 0.14 left 0.06, 4 paws", "chest", four, -0.26 * UP + 0.14 * FWD + 0.06 * LEFT),
             ("R2 rear up: chest up 0.50 back 0.15, hind paws", "chest", pw("HL", "HR"), 0.50 * UP - 0.15 * FWD),
             ("R2b rear up half: chest up 0.30 back 0.05, hind paws", "chest", pw("HL", "HR"), 0.30 * UP - 0.05 * FWD),
             ("R3 stretch: hips up 0.25 back 0.12, front paws", "hips", pw("FL", "FR"), 0.25 * UP - 0.12 * FWD),
             ("R3b stretch: chest down 0.10 fwd 0.05, front paws (hips free)", "chest", pw("FL", "FR"), -0.10 * UP + 0.05 * FWD)]
    for lab, dname, pins, off in cases:
        if not want(lab.split()[0]): continue
        reset(); dj = B.j(dname); a = R.joint_world()[0][dj]; T = a + off * m
        t0 = time.time(); po, omiss, operr, omode = oracle(dname, pins, T)
        # FK proof: write the oracle pose to the rig's controls (absolute write) and read the rig back
        R.clear_base(); R.fit(po, MODE); Pr = R.joint_world()[0]
        fk_gap = float(np.linalg.norm(Pr - po.P, axis=1).max() / MM); Tr = po.P[dj].copy()
        pin_j = [B.j(x) for ps, _ in pins for x in ((["hpaw_%s" % ps[4], "hpaw_end_%s" % ps[4]] if ps[3] == "H" else ["fpaw_%s" % ps[4], "fpaw_end_%s" % ps[4]]) if ps.startswith("paw") else [ps])]
        fk_pin = float(max([np.linalg.norm(Pr[j] - S.P0[j]) for j in pin_j], default=0.0) / MM)
        lim = limit_violation_deg(po)
        CAPS["reach_%s_oracle" % lab.split()[0]] = dict(X0=None, X1=mesh_world(), P1=Pr / m, target=T / m)
        # trunk shape of the oracle pose: bend of every trunk joint from rest (deg)
        tb = {s: round(float(np.degrees(np.linalg.norm(po.rv[B.j(s)]))), 1) for s in ("hips", "spine1", "spine2", "spine3", "chest", "neck", "neck2", "head") if B.has(s)}
        row = dict(case=lab, target_off_mm=(np.round(off * 1000, 0)).tolist(), oracle=dict(miss_mm=round(omiss, 1), pin_err_mm=round(operr, 2), mode=omode, limit_violation_deg=round(lim, 3),
                   fk_rig_vs_oracle_mm=round(fk_gap, 2), fk_rig_pin_mm=round(fk_pin, 2), trunk_bend_deg=tb, seconds=0.0))
        for which, tgt in (("tester_target", T), ("oracle_point", Tr)):
            reset(); X0 = mesh_world()
            rec = run_drag(dname, evs(smooth(a, tgt, 60), 400), pins=pinspec(pins), cap_ms=250.0, exact=False)
            sm = summarize(rec, pin_shorts(pinspec(pins)))
            tj = [B.j(x) for x in ("hips", "spine1", "spine2", "spine3", "chest") if B.has(x)]  # REV: the trunk only (free parts hang anywhere in the oracle, which has no springs)
            dpose = float(np.linalg.norm(rec["P1"][tj] - po.P[tj], axis=1).max() / MM)
            row[which] = dict(miss_release_mm=sm["miss_release_mm"], slip_max_mm=sm["slip_max_mm"], pops=sm["pops"], pop_max_mm=sm["pop_max_mm"], trunk_vs_oracle_max_mm=round(dpose, 1),
                              trunk_bend_deg={s: round(float(np.degrees(np.linalg.norm(rec["sess"].pose.rv[B.j(s)]))), 1) for s in tb})
            CAPS["reach_%s_%s" % (lab.split()[0], which)] = dict(X0=X0, X1=mesh_world(), P1=rec["P1"] / m, target=tgt / m)
        rows.append(row); log("REACH", json.dumps(row))
    for k in list(CAPS):
        if CAPS[k].get("X0") is None: CAPS[k]["X0"] = CAPS[k]["X1"]
    RES["reach"] = rows



# ---------------------------------------------------------------------------------- REV: long session (30 drags in a row, no reset), start pose made by hand with FK first
def t_session():  # REV
    from mathutils import Quaternion as Qn
    m = MM * 1000; rows = []; rng = np.random.default_rng(int(OPT.get("seed", "11")))
    reset()
    # a start pose made by hand with the rig's own (FK) controls: neck turned, head down, a front leg bent at the elbow, tail up, hips turned a little
    hand = [("neck", (0, 0, 1), 20), ("head", (1, 0, 0), 15), ("fel_L", (1, 0, 0), -35 if OPT.get("badelbow") == "1" else 35), ("tail2", (1, 0, 0), 25), ("hips", (0, 0, 1), 8)]  # REV: badelbow=1: the elbow turned backwards (outside the hinge)
    for sname, ax, deg in hand:
        if not B.has(sname): continue
        bn = S.names[B.j(sname)]; c = R.map["fk"].get(bn, {}).get("control") or (R.map.get("translate", {}).get("control") if R.map.get("translate", {}).get("anchor") == bn else None)
        if not c: continue
        pb_ = R.pb[c]; q = Qn(ax, np.radians(deg))
        if pb_.rotation_mode == 'QUATERNION': pb_.rotation_quaternion = q
        else: pb_.rotation_euler = q.to_euler(pb_.rotation_mode)
    R.vl.update()
    pr, _ = R.read_pose()[0], None
    pr_nc = R.read_pose(clamp=False)[0]
    Prig = R.joint_world()[0]
    start = dict(read_vs_rig_mm=round(float(np.linalg.norm(pr.P - Prig, axis=1).max() / MM), 2), read_unclamped_vs_rig_mm=round(float(np.linalg.norm(pr_nc.P - Prig, axis=1).max() / MM), 2))
    X_start = mesh_world()
    joints = ["hips", "chest", "head_end", "tail_end", "fpaw_L", "fpaw_R", "hpaw_L", "hpaw_R", "hknee_L", "fel_R", "neck2"]
    pinsets = [[], pw("HL"), pw("HL", "HR"), pw("HL", "HR", "FL", "FR"), pw("HL", "HR", "FL", "FR") + [("hips", "loc")], pw("FL", "FR")]
    first_jump = []
    for k in range(int(OPT.get("n", "30"))):
        dn = joints[int(rng.integers(len(joints)))]
        ps = [p for p in pinsets[int(rng.integers(len(pinsets)))]]
        own = {"fpaw_L": "pawFL", "fpaw_R": "pawFR", "hpaw_L": "pawHL", "hpaw_R": "pawHR"}.get(dn)
        ps = [p for p in ps if p[0] != own and not (dn == "hips" and p[0] == "hips")]
        a = R.joint_world()[0][B.j(dn)]; off = rng.normal(size=3) * 0.08; off[2] = abs(off[2]) * (1 if dn in ("hpaw_L", "hpaw_R", "fpaw_L", "fpaw_R") else rng.choice([-1, 1]))
        ev = hand_events(a, [a + off * m], rng, jump_p=0.5)
        mid = None
        if rng.random() < 0.3:  # a pin switched on or off in the middle
            mvk = [q for q, e in enumerate(ev) if e[0] == "mv"]; kk = mvk[len(mvk) // 2]
            if ps and rng.random() < 0.5: tgt_ = ps[-1][0]; mid = {kk: (lambda s, t=tgt_: [s.clear_pin(B.n(x)) for x in ((["%s_%s" % ("hpaw" if t[3] == "H" else "fpaw", t[4]), "%s_end_%s" % ("hpaw" if t[3] == "H" else "fpaw", t[4])]) if t.startswith("paw") else [t])])}
            elif dn != "chest": mid = {kk: (lambda s: s.set_pin(B.n("chest"), "loc"))}
        rec = run_drag(dn, ev, pins=pinspec(ps), mid=mid, cap_ms=250.0, exact=False)
        sm = summarize(rec, pin_shorts(pinspec(ps)))
        fr = rec["frames"]; first_jump.append(fr["jump"][0] if fr["jump"] else 0.0)
        rows.append(dict(k=k, dragged=dn, pins=[p[0] for p in ps], mid=bool(mid), pops=sm["pops"], pop_max=sm["pop_max_mm"], slip=sm["slip_max_mm"], miss=sm["miss_release_mm"], gap=sm["gap_frames_mm"]["max"],
                         first_frame_jump=round(first_jump[-1], 2), flips=sum((b["opposite_frames"] or 0) for b in sm["bend"].values()), wrong_side=sum((a_.get("wrong_side_frames") or 0) for a_ in sm["anat"].values()), unfollowed=sm["unfollowed"]))
        log("SESSION", json.dumps(rows[-1]))
    # end state: rig vs read pose, control values
    pr = R.read_pose()[0]; pr_nc = R.read_pose(clamp=False)[0]; Prig = R.joint_world()[0]
    ang = []
    for it in R.plan(MODE):
        pb_ = R.pb[it[0]]
        if pb_.rotation_mode == 'QUATERNION':
            q = pb_.rotation_quaternion; ang.append((it[0], round(float(np.degrees(2 * np.arccos(min(1.0, abs(q.w) / max(q.magnitude, 1e-12))))), 1), round(q.magnitude, 4), bool(q.w < 0)))
        else: ang.append((it[0], [round(float(np.degrees(x)), 1) for x in pb_.rotation_euler], None, None))
    lim_unclamped = float(np.degrees(np.maximum(pr_nc.rv - HI, LO - pr_nc.rv).max()))
    end = dict(read_vs_rig_mm=round(float(np.linalg.norm(pr.P - Prig, axis=1).max() / MM), 2), read_unclamped_vs_rig_mm=round(float(np.linalg.norm(pr_nc.P - Prig, axis=1).max() / MM), 2),
               box_limit_violation_of_rig_deg=round(max(0.0, lim_unclamped), 2), controls_over_150deg=[a_ for a_ in ang if isinstance(a_[1], float) and a_[1] > 150], negative_w=[a_[0] for a_ in ang if a_[3]],
               quat_len_off=[a_[0] for a_ in ang if a_[2] is not None and abs(a_[2] - 1.0) > 1e-3])
    CAPS["session_end"] = dict(X0=X_start, X1=mesh_world(), P1=Prig / m, target=Prig[B.j("hips")] / m)
    RES["session"] = dict(start=start, drags=rows, end=end, totals=dict(pops=sum(r["pops"] for r in rows), pop_max=max(r["pop_max"] for r in rows), slip_max=max(r["slip"] for r in rows), flips=sum(r["flips"] for r in rows),
                          wrong_side=sum(r["wrong_side"] for r in rows), first_frame_jump_max=max(first_jump), unfollowed=sum(1 for r in rows if r["unfollowed"])))
    log("SESSION_END", json.dumps(dict(start=start, end=end, totals=RES["session"]["totals"])))


T = dict(tasks=t_tasks, revisit=t_revisit, carry=t_carry, toggle=t_toggle, harm=t_harm, reach=t_reach, session=t_session)  # REV: reach
for t in TESTS:
    t0 = time.time()
    try: T[t]()
    except Exception as e:
        import traceback; traceback.print_exc(); RES.setdefault("errors", []).append("%s: %r" % (t, e))
    RES.setdefault("seconds", {})[t] = 0.0
json.dump(RES, open(os.path.join(OUT, "r_%s_%s_%s.json" % (KIND, VER, TAG)), "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else (int(o) if isinstance(o, np.integer) else (float(o) if isinstance(o, np.floating) else (bool(o) if isinstance(o, np.bool_) else str(o)))))
if RAW: np.savez_compressed(os.path.join(OUT, "raw_%s_%s_%s.npz" % (KIND, VER, TAG)), **{"%s##%s" % (k, f): v for k, d in RAW.items() for f, v in d.items()})
if CAPS:
    arr = {}
    for key, c in CAPS.items():
        for f_, v in c.items(): arr["%s|%s" % (key, f_)] = np.asarray(v, np.float32)
    arr["FACES"] = FACES if FACES is not None else np.zeros((0, 3), int); arr["parent"] = S.parent; arr["names"] = np.array(S.names)
    np.savez_compressed(os.path.join(OUT, "caps_%s_%s_%s.npz" % (KIND, VER, TAG)), **arr)
log("DONE")
