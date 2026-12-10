"""Independent review harness for puppet kit v5.2 vs v5.1 (inside Bforartists, headless). Own code; imports the kit under test (PUPPET_CODE: v5_1/code or v5_2/code, read only) and the
builder's scen5.py / plain5.py (v5_2/scripts) only for joint names and the plain biped's auto map.

Every number is measured on the evaluated rig (R.joint_world() after the call, i.e. what a window draws) after EVERY call the window would make: step() per mouse event, and for v5.2 settle()
from a simulated 30 ms timer (mouse events 16.7 ms apart; a timer tick that falls while the pose is `pending` calls settle()). v5.1 has no timer: step() per mouse event, nothing during pauses.

bforartists -b --factory-startup <copy.blend> --python rv52r.py -- <plain|rigify> <out dir> <test[,test]> [k=v ...]
"""
import sys, os, json, math, time
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_3")
W2 = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_3")
CODE = os.environ.get("PUPPET_CODE", W2 + "/code").replace("\\", "/")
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
VER = OPT.get("ver") or ("v51" if "/v5_1/" in CODE + "/" else ("v52" if "/v5_2/" in CODE + "/" else ("v53" if "/v5_3/" in CODE + "/" else os.path.basename(os.path.dirname(CODE.rstrip("/"))))))
TAG = OPT.get("tag", "_".join(TESTS))
TMP = os.environ.get("TEMP", OUT)
ONLY = OPT.get("only")
TIMER = OPT.get("timer", "1") != "0"     # v5.2: simulated settle() timer
EV_MS, TICK_MS = 16.7, 30.0


def log(*a): print(*a, flush=True)


if KIND == "plain":
    import plain5
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
    mp = OUT + "/map_plain_%d.json" % os.getpid(); json.dump(plain5.auto_map(arm, meshes), open(mp, "w"), indent=1)
else:
    mp = CODE + "/maps/rigify__biped_light.json"
R = pp.Rig(mp, TMP); S = R.S; K = R.K
B = SC.Subject(KIND, S, R.fwd, R.up)
FWD, UP, RIGHT, LEFT = B.FWD, B.UP, B.RIGHT, B.LEFT
SOL = {"puppet": R.make_solver("puppet")}
if OPT.get("carry") and hasattr(SOL["puppet"], "carry_mode"): SOL["puppet"].carry_mode = OPT["carry"]      # V53: rigid | hang | room
if "old" in OPT.get("solvers", ""): SOL["old"] = R.make_solver("press_e+")
MODE = "fk"
mesh_objs = [bpy.data.objects[n] for n in R.map["meshes"]]
MM = K * 1e-3                                  # puppet units per mm
SJ = [B.j(s) for s in SC.SHORT]                # the 27 named joints (same on both rigs)
SN = list(SC.SHORT)
RES = dict(kind=KIND, ver=VER, code=CODE, K=K, height_m=R.height / K, puppet_sha=__import__("hashlib").sha256(open(pp.__file__, "rb").read()).hexdigest()[:16],
           solver_sha=__import__("hashlib").sha256(open(os.path.join(CODE, "solver", "solve_puppet.py"), "rb").read()).hexdigest()[:16])
FACES = None
CAPS = {}
RAW = {}
log("VER", VER, "CODE", CODE, "K", K, "height", R.height / K)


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
def jmm(P1, P0, idx=None):
    d = np.linalg.norm(P1 - P0, axis=1) / MM
    return float(d.max() if idx is None else d[idx].max())
def reset(): R.clear_animation(); R.reset_pose(MODE); R.vl.update()
def pct(v, q): v = np.asarray(v, float); return float(np.percentile(v, q)) if v.size else 0.0
def dist(v):
    v = np.asarray(v, float)
    return dict(median=round(pct(v, 50), 3), p95=round(pct(v, 95), 3), max=round(float(v.max()) if v.size else 0.0, 3), n=int(v.size))
def want(lab): return ONLY is None or any(lab.startswith(x) for x in ONLY.split(","))


NOT_END = np.array([not S.is_end[i] for i in range(S.N)])
LIMBS = {"Right": ["RightArm", "RightForeArm", "RightHand", "RightHandTip"], "Left": ["LeftArm", "LeftForeArm", "LeftHand", "LeftHandTip"],
         "RightLeg": ["RightUpLeg", "RightLeg", "RightFoot", "RightToeBase", "RightToeTip"], "LeftLeg": ["LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase", "LeftToeTip"]}
TRUNK = ["Hips", "Spine", "Spine1", "Spine2", "Neck", "Head", "HeadTop", "LeftShoulder", "RightShoulder"]


def limb_of(short):
    for k, v in LIMBS.items():
        if short in v: return v
    return [short]


def pinspec(lst):
    """[(short, kind)] -> pin specs. kind loc | rot | both; a 'foot' pin = foot + toe base + toe tip (loc), foot both"""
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


# ------------------------------------------------------------------------------------------------ hand-like mouse paths (puppet units)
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
    # smooth wobble, zero at both ends
    w = np.cumsum(rng.normal(size=(n, 2)), 0); w -= np.linspace(0, 1, n)[:, None] * w[-1]; w /= max(np.abs(w).max(), 1e-9)
    env = np.sin(np.pi * s)[:, None]; pts = pts + env * noise_mm * MM * (w[:, :1] * e1 + w[:, 1:] * e2)
    pts += rng.normal(size=pts.shape) * 0.25 * MM * env       # hand tremor
    pts[-1] = b
    return [p.copy() for p in pts]


def hand_events(a, waypoints, rng, bulge=0.0, jump_p=0.35, overshoot=True, hold_ms=300):
    """events: ("mv", point, label) / ("pause", ms). Smooth min-jerk motion 8-15 mm per move at peak, small wobble, overshoot and correct at the last waypoint, a 60-150 mm jump with probability jump_p"""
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
    # one quick 60-150 mm jump inside the main motion
    if rng.random() < jump_p:
        idx = [k for k, e in enumerate(ev) if e[0] == "mv" and e[2] == "main"]
        if len(idx) > 12:
            k0 = idx[int(rng.uniform(0.15, 0.6) * len(idx))]; J = rng.uniform(60.0, 150.0); p0 = ev[k0][1]; k1 = k0 + 1
            while k1 < len(ev) and ev[k1][0] == "mv" and ev[k1][2] == "main" and float(np.linalg.norm(ev[k1][1] - p0)) / MM < J: k1 += 1
            if k1 < len(ev) and ev[k1][0] == "mv" and ev[k1][2] == "main" and k1 - k0 > 1:
                ev = ev[:k0 + 1] + [("mv", ev[k1][1], "jump")] + ev[k1 + 1:]
    return ev


# ------------------------------------------------------------------------------------------------ one drag as the window would run it
def run_drag(dname, events, pins=(), locks=(), mid=None, cap_frames=False):
    """mid: {event index: fn(sess)} (pins switched mid-drag). Returns a record with per-frame arrays and summary numbers."""
    dj = B.j(dname); dshort = dname
    pose = R.read_pose()[0]; P0, D0 = R.joint_world()
    sess = pp.DragSession(R, SOL["puppet"], MODE, pinned=[]).press(pose.copy(), dj, pin_specs=list(pins), locks=list(locks), authored=False)
    has_settle = hasattr(sess, "settle")
    fr = dict(kind=[], mouse=[], jump=[], jumpj=[], deg=[], degj=[], djmove=[], miss=[], slip=[], slip_deg=[], ms=[], pending=[], at_goal=[], tgt=[], wall=[], arr=[], att=[])      # V53: wall = simulated timeline + compute time spent so far (ms); arr = wall at the arrival of the mouse event of this frame (settle frames: -1); att = the newest target was attempted (solve cut or not)
    cumc = [0.0]; arr_ = [0.0]
    Pprev, Dprev = P0, D0; tprev = pose.P[dj].copy(); tgt = tprev.copy(); clock = 0.0; nev = 0
    rotpins = lambda: list(sess.extra.get("pin_rot", []))
    rot0 = {j: D0[j].copy() for j in range(S.N)}

    def record(kind, ms, mouse):
        nonlocal Pprev, Dprev
        P, D = R.joint_world()
        d = np.linalg.norm(P - Pprev, axis=1) / MM; dm = float(d[dj]); d[dj] = 0.0
        ang = np.array([rot_angle_deg(D[i], Dprev[i]) if NOT_END[i] else 0.0 for i in range(S.N)])
        fr["kind"].append(kind); fr["mouse"].append(mouse); fr["jump"].append(float(d.max())); fr["jumpj"].append(S.names[int(np.argmax(d))])
        fr["deg"].append(float(ang.max())); fr["degj"].append(S.names[int(np.argmax(ang))]); fr["djmove"].append(dm)
        fr["miss"].append(float(np.linalg.norm(P[dj] - tgt) / MM)); fr["ms"].append(ms); fr["pending"].append(bool(getattr(sess, "pending", False)))
        g_ = getattr(sess, "_goal", None); l_ = getattr(sess, "_last_t", None)       # v5.2: has the newest mouse target been solved at all (loose), or is the shown pose a sub-step on the way?
        fr["at_goal"].append(True if g_ is None else bool(l_ is not None and np.array_equal(l_, g_) and getattr(sess, "_complete", True)))
        fr["att"].append(True if g_ is None else bool(l_ is not None and np.array_equal(l_, g_))); fr["wall"].append(clock + cumc[0]); fr["arr"].append(arr_[0] if kind != "settle" else -1.0)       # V53
        fr["slip"].append(max([float(np.linalg.norm(pin_pt(P, pn) - pn[1]) / MM) for pn in sess.pins], default=0.0))
        fr["slip_deg"].append(max([float(rot_angle_deg(D[j], rot0[j])) for j in rotpins()], default=0.0)); fr["tgt"].append(tgt.copy())
        Pprev, Dprev = P, D

    last_ev = [0.0]
    def tick(dt, is_event=False):
        nonlocal clock
        n0 = int(clock // TICK_MS); c_start = clock; clock += dt; n1 = int(clock // TICK_MS)
        if is_event: last_ev[0] = c_start
        if not (has_settle and TIMER) or OPT.get("api") == "move": return
        for q in range(n0 + 1, n1 + 1):
            tt = q * TICK_MS; idle = (tt - last_ev[0]) >= TICK_MS      # V53: the window's timer: settle while pending; polish (tight solve) only when the mouse was idle since the last tick
            if hasattr(sess, "tick"):
                if not (sess.pending or (idle and not sess.is_tight)): continue
                t0 = time.perf_counter(); sess.tick(idle); ms = (time.perf_counter() - t0) * 1e3; cumc[0] += ms
            else:
                if not sess.pending: break
                t0 = time.perf_counter(); sess.settle(); ms = (time.perf_counter() - t0) * 1e3; cumc[0] += ms
            record("settle", ms, 0.0)

    for k, e in enumerate(events):
        if mid and k in mid:
            mid[k](sess); rot0.update({j: R.joint_world()[1][j].copy() for j in rotpins() if j not in rot0})
        if e[0] == "mv":
            t = np.asarray(e[1], float); m = float(np.linalg.norm(t - tgt) / MM); tgt = t.copy(); arr_[0] = clock + cumc[0]
            t0 = time.perf_counter()
            if OPT.get("api") == "move": sess.move_world(R.to_world(t)); sess.write_step()     # what drag_op.py calls (exact, no budget)
            else: sess.step(R.to_world(t))
            ms = (time.perf_counter() - t0) * 1e3; cumc[0] += ms
            record(e[2], ms, m); nev += 1; last_ev[0] = clock; tick(EV_MS, True)
        elif e[0] == "pause": tick(float(e[1]))
    Plast = R.joint_world()[0]; pend_at_release = bool(getattr(sess, "pending", False))
    t0 = time.perf_counter(); rel = sess.release(); rel_ms = (time.perf_counter() - t0) * 1e3
    P1, D1 = R.joint_world()
    # pin slip at release
    slip_rel = max([float(np.linalg.norm(pin_pt(P1, pn) - pn[1]) / MM) for pn in sess.pins], default=0.0)
    rec = dict(dragged=dname, n_events=nev, frames=fr, P0=P0, P1=P1, Plast=Plast, D1=D1, D0=D0, tgt=tgt, dj=dj, release_ms=rel_ms, pending_at_release=pend_at_release,
               release_jump_mm=jmm(P1, Plast), miss_release_mm=float(np.linalg.norm(P1[dj] - tgt) / MM), slip_release_mm=slip_rel,
               release_info=(rel.get("release") if isinstance(rel, dict) else None), unfollowed=(rel.get("unfollowed") if isinstance(rel, dict) else None), pins=[S.names[pn[0]] for pn in sess.pins], sess=sess)
    return rec


def pops(fr):
    out = []
    for k in range(len(fr["kind"])):
        j = fr["jump"][k]; dg = fr["deg"][k]
        if fr["kind"][k] == "settle":
            m = fr["djmove"][k]; bad = (j > max(5 * m, 3.0)) or (m <= 10 and dg > 4.0)
        else:
            m = fr["mouse"][k]; bad = (m <= 50 and j > max(5 * m, 3.0)) or (m <= 10 and dg > 4.0)
        if bad:
            inr = fr["miss"][k] < 10.0
            lag = not fr["at_goal"][k]
            out.append(dict(f=k, kind=fr["kind"][k], mouse=round(m, 2), mm=round(j, 1), joint=fr["jumpj"][k], deg=round(dg, 1), deg_joint=fr["degj"][k], miss=round(fr["miss"][k], 1),
                            pending=fr["pending"][k], at_goal=fr["at_goal"][k], where=("in reach" if inr else ("lagging" if lag else "out of reach"))))
    return out


def lag_ms(fr, key="at_goal"):
    """V53: per mouse event, the real time (compute included) from its arrival until a frame at or after it shows a complete solve of the newest target (or a later one); never caught up = until the last frame"""
    ev = [k for k in range(len(fr["kind"])) if fr["kind"][k] != "settle"]; out = []; n = len(fr["kind"])
    nxt = [None] * (n + 1); nxt[n] = None
    for k in range(n - 1, -1, -1): nxt[k] = fr["wall"][k] if fr[key][k] else nxt[k + 1]
    last = fr["wall"][-1] if n else 0.0
    for k in ev:
        w = nxt[k] if nxt[k] is not None else last
        out.append(max(0.0, w - fr["arr"][k]))
    return out


def summarize(rec, pins_short):
    fr = rec["frames"]; lg = lag_ms(fr); lga = lag_ms(fr, "att"); pp_ = pops(fr); dj = rec["dj"]; dshort = SN[SJ.index(dj)] if dj in SJ else S.names[dj]
    limb = limb_of(dshort) if dshort not in TRUNK else [dshort]
    free = [s for s in SN if s not in limb and s not in pins_short]
    d = np.linalg.norm(rec["P1"] - rec["P0"], axis=1) / MM
    fl = [s for s in free if s not in TRUNK]
    mv = [k for k in range(len(fr["kind"])) if fr["kind"][k] != "settle"]; st = [k for k in range(len(fr["kind"])) if fr["kind"][k] == "settle"]
    return dict(dragged=dshort, events=rec["n_events"], settle_calls=len(st), pops=len(pp_), pops_in_reach=sum(1 for p in pp_ if p["where"] == "in reach"),
                pops_out=sum(1 for p in pp_ if p["where"] == "out of reach"), pops_lag=sum(1 for p in pp_ if p["where"] == "lagging"),
                pop_max_mm=max([p["mm"] for p in pp_], default=0.0), pop_max_deg=max([p["deg"] for p in pp_], default=0.0), pop_list=pp_[:12],
                jump_max_mm=round(max(fr["jump"]) if fr["jump"] else 0, 1), slip_max_mm=round(max(fr["slip"], default=0), 2), slip_max_deg=round(max(fr["slip_deg"], default=0), 2),
                slip_release_mm=round(rec["slip_release_mm"], 2), miss_release_mm=round(rec["miss_release_mm"], 2), miss_before_release_mm=round(fr["miss"][-1], 2) if fr["miss"] else None,
                release_jump_mm=round(rec["release_jump_mm"], 2), pending_at_release=rec["pending_at_release"],
                free_moved_mm=round(float(max([d[B.j(s)] for s in free], default=0)), 1), free_limbs_moved_mm=round(float(max([d[B.j(s)] for s in fl], default=0)), 1),
                free_worst=(max(free, key=lambda s: d[B.j(s)]) if free else None), hips_moved_mm=round(float(d[B.j("Hips")]), 1), chest_moved_mm=round(float(d[B.j("Spine2")]), 1),
                step_ms=dist([fr["ms"][k] for k in mv]), settle_ms=dist([fr["ms"][k] for k in st]) if st else None, release_ms=round(rec["release_ms"], 1),
                miss_moving=dist([fr["miss"][k] for k in mv]), unfollowed=rec["unfollowed"],
                lag_ms_max=round(max(lg, default=0.0), 1), lag_ms_p95=round(pct(lg, 95), 1), lag_att_ms_max=round(max(lga, default=0.0), 1), lag_mm_max=round(max([fr["miss"][k] for k in mv if not fr["at_goal"][k]], default=0.0), 1),
                pending_frac=round(float(np.mean([fr["pending"][k] for k in mv])) if mv else 0.0, 3), over33_frac=round(float(np.mean([(fr["ms"][k] + sum(fr["ms"][q] for q in range(k + 1, (mv[mv.index(k) + 1] if mv.index(k) + 1 < len(mv) else len(fr["ms"]))) if fr["kind"][q] == "settle")) > 33 for k in mv])) if mv else 0.0, 3),
                release_stopped_early=bool(rec.get("release_info", {}).get("stopped_early")) if isinstance(rec.get("release_info"), dict) else None)


# ------------------------------------------------------------------------------------------------ tasks
def geo():
    p = B.p; sh = p("RightArm"); tip = p("RightHandTip"); L = float(np.linalg.norm(tip - sh)); el = p("RightForeArm"); fl = float(np.linalg.norm(tip - el))
    floor = min(float(p(s) @ UP) for s in ("LeftToeTip", "RightToeTip", "LeftFoot", "RightFoot"))
    return p, sh, tip, L, el, fl, floor


def tasks():
    p, sh, tip, L, el, fl, floor = geo(); m = MM * 1000.0      # m: puppet units per metre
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
                    mid = {kk: (lambda s, js=js, kd=kd: s.set_pin(B.n(js), kd))}
                rec = run_drag(dg["j"], ev, pins=pins, locks=dg.get("locks", []), mid=mid)
                sm = summarize(rec, pin_shorts(pins) + ([dg["mid"][2]] if dg.get("mid") else []))
                sm["drag"] = di; sm["P1"] = (rec["P1"][SJ] / MM).round(2).tolist(); sm["target"] = (np.asarray(dg["to"][-1]) / MM).round(2).tolist()
                out.append(sm)
                RAW["%s|%s|%d" % (name.split()[0], rt, di)] = dict(**{k: np.array(v) for k, v in rec["frames"].items() if k not in ("jumpj", "degj", "kind", "tgt")}, kind=np.array([{"settle": 0, "main": 1, "correct": 2, "jump": 3}[x] for x in rec["frames"]["kind"]]))
                log("DRAG", name.split()[0], rt, di, json.dumps({k: v for k, v in sm.items() if k not in ("P1", "target", "pop_list")}))
                if sm["pop_list"]: log("  POPS", json.dumps(sm["pop_list"][:6]))
            CAPS["%s_%s" % (name.split()[0], rt)] = dict(X0=X0, X1=mesh_world(), P0=Pstart / MM / 1000.0, P1=R.joint_world()[0] / MM / 1000.0, target=np.asarray(drags[-1]["to"][-1]) / MM / 1000.0)
            rows.append(dict(task=name, route=rt, drags=out, seconds=round(time.time() - t0, 1)))
    RES["tasks"] = rows


def smooth(a, b, n):
    t = np.linspace(0, 1, n + 1)[1:]; s = t * t * (3 - 2 * t); a = np.asarray(a, float); b = np.asarray(b, float)
    return [a + x * (b - a) for x in s]


def evs(pts, pause_ms=600): return [("mv", np.asarray(x, float), "main") for x in pts] + ([("pause", pause_ms)] if pause_ms else [])


def tw(n): return math.degrees(math.acos(max(-1.0, min(1.0, (float(np.trace(n)) - 1) / 2))))


# ---------------------------------------------------------------------------------- 2c: how far must the mouse overshoot to place the hand on a target near the arm's reach (hips pinned)
def t_overshoot():
    p, sh, tip, L, el, fl, floor = geo(); rows = []; dj = B.j("RightHandTip")
    for dl, u in [("fwd+up+out", unit(FWD + 0.3 * UP + 0.4 * RIGHT)), ("fwd", unit(FWD + 0.1 * UP))]:
        for f in (0.95, 1.0, 1.05, 1.15):
            T_ = sh + f * L * u; res = []
            for e in (0, 2, 5, 10, 15, 20, 30, 40, 60, 80, 120, 160, 240):
                reset(); a = R.joint_world()[0][dj]; M = T_ + e * MM * u
                rec = run_drag("RightHandTip", evs(smooth(a, M, 30)), pins=pinspec([("Hips", "both")]))
                res.append(dict(over_mm=e, hand_to_target_mm=round(float(np.linalg.norm(rec["P1"][dj] - T_) / MM), 2), hand_to_mouse_mm=round(rec["miss_release_mm"], 2),
                                along_mm=round(float((rec["P1"][dj] - T_) @ u / MM), 2), chest_mm=round(float(np.linalg.norm(rec["P1"][B.j("Spine2")] - rec["P0"][B.j("Spine2")]) / MM), 1)))
            need = {thr: next((r_["over_mm"] for r_ in res if r_["hand_to_target_mm"] <= thr), None) for thr in (2.0, 5.0)}
            rows.append(dict(direction=dl, fraction=f, arm_len_mm=round(L / MM, 1), overshoot_needed_2mm=need[2.0], overshoot_needed_5mm=need[5.0], best_mm=min(r_["hand_to_target_mm"] for r_ in res), probes=res))
            log("OVER", json.dumps({k: v for k, v in rows[-1].items() if k != "probes"}), json.dumps(res[:6]))
    RES["overshoot"] = rows


# ---------------------------------------------------------------------------------- 2a/2b: elbow and knee drags
def t_limbmid():
    rows = []; feet = [("footL", "both"), ("footR", "both")]; m = MM * 1000
    cases = [("elbow up 50", "RightForeArm", feet, 0.05 * UP), ("elbow fwd 80", "RightForeArm", feet, 0.08 * FWD), ("elbow up 150", "RightForeArm", feet, 0.15 * UP),
             ("elbow fwd150 up100", "RightForeArm", feet, 0.15 * FWD + 0.10 * UP), ("elbow down200 in100", "RightForeArm", feet, -0.20 * UP + 0.10 * LEFT), ("elbow up 150, nothing pinned", "RightForeArm", [], 0.15 * UP),
             ("knee up80 fwd80", "LeftLeg", [("footR", "both")], 0.08 * UP + 0.08 * FWD), ("knee up150 fwd150", "LeftLeg", [("footR", "both")], 0.15 * UP + 0.15 * FWD),
             ("knee fwd250", "LeftLeg", [("footR", "both")], 0.25 * FWD), ("knee up300 fwd200", "LeftLeg", [("footR", "both")], 0.30 * UP + 0.20 * FWD)]
    for lab, dname, pins, off in cases:
        if not want(lab): continue
        reset(); dj = B.j(dname); a = R.joint_world()[0][dj]; X = a + off * m
        rec = run_drag(dname, evs(smooth(a, X, 40)), pins=pinspec(pins)); sm = summarize(rec, pin_shorts(pinspec(pins)))
        P0, P1, D0, D1 = rec["P0"], rec["P1"], rec["D0"], rec["D1"]
        dd = lambda s: round(float(np.linalg.norm(P1[B.j(s)] - P0[B.j(s)]) / MM), 1)
        turn = lambda s: round(float(rot_angle_deg(D1[B.j(s)], D0[B.j(s)])), 1)
        side = "Right" if "Right" in dname else "Left"
        row = dict(case=lab, miss_mm=sm["miss_release_mm"], miss_moving=sm["miss_moving"], pops=sm["pops"], pop_max_mm=sm["pop_max_mm"], free_moved_mm=sm["free_moved_mm"], free_worst=sm["free_worst"],
                   moved=dict(head=dd("HeadTop"), chest=dd("Spine2"), hips=dd("Hips"), other_hand=dd("LeftHandTip"), shoulder=dd(side + "Arm"), other_foot=dd("LeftFoot"), this_foot=dd(side + "Foot") if "Leg" in dname else None),
                   turn=dict(clavicle=turn(side + "Shoulder"), spine1=turn("Spine1"), chest=turn("Spine2"), neck=turn("Neck"), hips=turn("Hips")), step_ms=sm["step_ms"], slip=sm["slip_max_mm"])
        rows.append(row); log("LIMBMID", json.dumps(row))
        CAPS["limbmid_%s" % lab.replace(" ", "_").replace(",", "")] = dict(X0=None, X1=mesh_world(), P0=P0 / m, P1=P1 / m, target=X / m) if False else dict(X1=mesh_world(), P1=P1 / m, target=X / m)
    RES["limbmid"] = rows


# ---------------------------------------------------------------------------------- 4: anytime step and settle with a simulated timer
def p_erratic(a, rng, n, box_m, jump_p=0.03, rev_p=0.08, step_med=6.0):
    pts = []; p = np.asarray(a, float).copy(); v = unit(rng.normal(size=3)); box = box_m * MM * 1000
    for k in range(n):
        r = rng.random()
        if r < jump_p:
            Lj = rng.uniform(0.06, 0.15) * MM * 1000; dd = unit(rng.normal(size=3)); q = p + dd * Lj
            if np.linalg.norm(q - a) > 1.3 * box: q = p - dd * Lj
            p = q
        else:
            if r < jump_p + rev_p: v = -v
            else: v = unit(v + 0.5 * rng.normal(size=3))
            if np.linalg.norm(p - a) > box: v = unit(a - p + 0.2 * box * unit(rng.normal(size=3)))
            p = p + v * float(np.clip(rng.lognormal(math.log(step_med), 0.7), 1.0, 40.0)) * MM
        pts.append(p.copy())
    return pts


def t_settle():
    feet = [("footL", "both"), ("footR", "both")]; m = MM * 1000; rows = []
    cases = [("hand | feet, 150 in reach", "RightHandTip", feet, 0.15 * unit(FWD + 0.5 * UP)), ("hand | feet, 300 (trunk)", "RightHandTip", feet, 0.30 * unit(FWD + 0.5 * UP)),
             ("hand | hips, 250 in reach", "RightHandTip", [("Hips", "both")], 0.25 * unit(FWD + UP)), ("hand | 0 pins, 600 far", "RightHandTip", [], 0.60 * unit(UP + RIGHT)),
             ("hips | feet, 200", "Hips", feet, 0.20 * unit(-UP + 0.5 * FWD)), ("foot | other foot, 300", "LeftFoot", [("footR", "both")], 0.30 * unit(FWD + UP)),
             ("chest | feet, 200", "Spine2", feet, 0.20 * FWD), ("head | feet, 300", "Head", feet, 0.30 * unit(FWD + RIGHT)), ("elbow | feet, 150", "RightForeArm", feet, 0.15 * UP)]
    for lab, dname, pins, off in cases:
        if not want(lab): continue
        dj = B.j(dname)
        reset(); a = R.joint_world()[0][dj]; X = a + off * m
        rec = run_drag(dname, [("mv", X, "jump"), ("pause", 3000)], pins=pinspec(pins))
        fr = rec["frames"]; dist_t = [float(np.linalg.norm(x)) for x in []]
        miss = fr["miss"]; up = [miss[k] - miss[k - 1] for k in range(1, len(miss))]
        pp_ = pops(fr)
        Pset = rec["Plast"]
        # the same target as 40 small moves (window: one step per move, timer while the mouse is still)
        reset(); r40 = run_drag(dname, evs(smooth(a, X, 40)), pins=pinspec(pins))
        row = dict(case=lab, frames=len(miss), settle_calls=fr["kind"].count("settle"), first_call_ms=round(fr["ms"][0], 1), max_call_ms=round(max(fr["ms"]), 1), first_frame_miss=round(miss[0], 1),
                   miss_series=[round(x, 1) for x in miss[:40]], miss_increases_over_0p5=sum(1 for x in up if x > 0.5), worst_increase=round(max(up, default=0), 2), pops=len(pp_), pop_list=pp_[:5],
                   worst_frame_ratio=round(max(fr["jump"][k] / max(fr["djmove"][k], 1.0) for k in range(len(miss))), 2), worst_frame_jump=round(max(fr["jump"]), 1), pending_at_release=rec["pending_at_release"],
                   release_jump_mm=round(rec["release_jump_mm"], 3), settled_vs_40moves_mm=round(jmm(rec["P1"], r40["P1"]), 3), settled_vs_40_before_release_mm=round(jmm(Pset, r40["Plast"]), 3),
                   miss_settled=round(rec["miss_release_mm"], 2), miss_40=round(r40["miss_release_mm"], 2))
        rows.append(row); log("SETTLE", json.dumps(row))
    RES["settle"] = rows
    # (b) the target changes in the middle of settling
    rows = []
    for lab, dname, pins, off, off2 in [("hand | feet: 300 then 200 sideways", "RightHandTip", feet, 0.30 * unit(FWD + 0.5 * UP), 0.2 * RIGHT), ("hips | feet: 200 down then 150 fwd", "Hips", feet, -0.20 * UP, 0.15 * FWD),
                                        ("hand | 0 pins: 600 then back 400", "RightHandTip", [], 0.60 * unit(UP + RIGHT), -0.4 * unit(UP + RIGHT))]:
        if not want(lab): continue
        dj = B.j(dname); reset(); a = R.joint_world()[0][dj]; X1 = a + off * m; X2 = X1 + off2 * m
        rec = run_drag(dname, [("mv", X1, "jump"), ("pause", 40), ("mv", X2, "jump"), ("pause", 3000)], pins=pinspec(pins))
        fr = rec["frames"]; k2 = [k for k in range(len(fr["kind"])) if fr["kind"][k] != "settle"][1]
        reset(); r40 = run_drag(dname, evs(smooth(a, X2, 40)), pins=pinspec(pins))
        reset(); r2 = run_drag(dname, evs(smooth(a, X1, 40), 0) + evs(smooth(X1, X2, 30)), pins=pinspec(pins))
        row = dict(case=lab, frames=len(fr["kind"]), jump_at_new_target=round(fr["jump"][k2], 1), ratio_at_new_target=round(fr["jump"][k2] / max(fr["djmove"][k2], 1.0), 2), pops=len(pops(fr)), pop_list=pops(fr)[:4],
                   max_frame_jump=round(max(fr["jump"]), 1), release_jump=round(rec["release_jump_mm"], 3), vs_direct_40_mm=round(jmm(rec["P1"], r40["P1"]), 2), vs_same_route_slow_mm=round(jmm(rec["P1"], r2["P1"]), 2),
                   miss=round(rec["miss_release_mm"], 2), miss_direct=round(r40["miss_release_mm"], 2))
        rows.append(row); log("RETARGET", json.dumps(row))
    RES["retarget"] = rows
    # (c) erratic 300-move paths with jumps: lag of the dragged joint behind the mouse, settle load, revisits
    rows = []
    for lab, dname, pins, box in [("hand | feet", "RightHandTip", feet, 0.40), ("hips | feet", "Hips", feet, 0.20), ("hand | 0 pins", "RightHandTip", [], 0.45), ("foot | other foot", "LeftFoot", [("footR", "both")], 0.35),
                                  ("chest | feet", "Spine2", feet, 0.25), ("elbow | feet", "RightForeArm", feet, 0.30)]:
        if not want(lab): continue
        dj = B.j(dname); reset(); a = R.joint_world()[0][dj]; rng = np.random.default_rng(77)
        pts = p_erratic(a, rng, 300, box); ev = [("mv", x, "main") for x in pts] + [("pause", 600)]
        rec = run_drag(dname, ev, pins=pinspec(pins)); fr = rec["frames"]
        mv = [k for k in range(len(fr["kind"])) if fr["kind"][k] != "settle"]; lag = np.array([fr["miss"][k] for k in mv]); pend = np.array([fr["pending"][k] for k in mv])
        ms_all = np.array(fr["ms"]); work_per_event = [fr["ms"][mv[i]] + sum(fr["ms"][q] for q in range(mv[i] + 1, mv[i + 1] if i + 1 < len(mv) else len(fr["ms"])) if fr["kind"][q] == "settle") for i in range(len(mv))]
        row = dict(case=lab, events=len(mv), settle_calls=fr["kind"].count("settle"), lag_mm=dist(lag), lag_first100=dist(lag[:100]), lag_last100=dist(lag[-100:]), pending_frac=round(float(pend.mean()), 3),
                   step_ms=dist([fr["ms"][k] for k in mv]), settle_ms=dist([fr["ms"][k] for k in range(len(fr["ms"])) if fr["kind"][k] == "settle"]),
                   cpu_ms_per_event=dist(work_per_event), pops=len(pops(fr)), pops_in_reach=sum(1 for p_ in pops(fr) if p_["where"] == "in reach"), pop_max=max([p_["mm"] for p_ in pops(fr)], default=0),
                   release_jump_mm=round(rec["release_jump_mm"], 3), miss_release=round(rec["miss_release_mm"], 2))
        rows.append(row); log("ERRATIC", json.dumps(row))
        RAW["erratic|%s" % lab] = dict(lag=lag, pend=pend, ms=ms_all, jump=np.array(fr["jump"]), mouse=np.array(fr["mouse"]), kind=np.array([0 if x == "settle" else 1 for x in fr["kind"]]))
    RES["erratic"] = rows


# ---------------------------------------------------------------------------------- 4: do no harm through the budgeted step()
def t_harm52():
    feet = [("footL", "both"), ("footR", "both")]; m = MM * 1000; out = {}; sc = bpy.context.scene
    rows = []
    for dname, pins in ([] if OPT.get("keyedonly") else [("RightHandTip", []), ("RightHandTip", [("Hips", "both")]), ("Hips", feet), ("HeadTop", feet), ("LeftFoot", [])]):
        reset(); dj = B.j(dname); Xs = mesh_world(); a = R.joint_world()[0][dj]; nk0 = R.count_keys()
        pose = R.read_pose()[0]; sess = pp.DragSession(R, SOL["puppet"], MODE, pinned=[]).press(pose.copy(), dj, pin_specs=pinspec(pins), locks=[], authored=False); during = 0.0
        for k in range(6):
            sess.step(R.to_world(a)); during = max(during, float(np.linalg.norm(mesh_world() - Xs, axis=1).max() * 1e3))
            if hasattr(sess, "settle"):
                for _ in range(3): sess.settle(); during = max(during, float(np.linalg.norm(mesh_world() - Xs, axis=1).max() * 1e3))
        fr_ = sess.release(); after = float(np.linalg.norm(mesh_world() - Xs, axis=1).max() * 1e3)
        rows.append(dict(dragged=dname, pins=[x[0] for x in pins], mesh_during_mm=round(during, 4), mesh_after_mm=round(after, 4), keys_added=R.count_keys() - nk0, touch=fr_.get("session", {}).get("touch")))
        log("TOUCH52", rows[-1])
    out["touch"] = rows
    rows = []
    for dname, pins, off in ([] if OPT.get("keyedonly") else [("RightHandTip", [("Hips", "both")], 0.3 * UP + 0.3 * FWD), ("RightHandTip", [], 0.6 * FWD + 0.2 * UP), ("Hips", feet, -0.12 * UP + 0.06 * FWD)]):
        reset(); dj = B.j(dname); a = R.joint_world()[0][dj]; Xs = mesh_world(); items = R.plan(MODE); snap = R.snapshot([it[0] for it in items])
        pose = R.read_pose()[0]; sess = pp.DragSession(R, SOL["puppet"], MODE, pinned=[]).press(pose.copy(), dj, pin_specs=pinspec(pins), locks=[], authored=False)
        for t in smooth(a, a + off * m, 10): sess.step(R.to_world(t))
        sess.step(R.to_world(a + 1.6 * off * m)); pend = bool(getattr(sess, "pending", False))       # a jump: cancelled while pending
        R.restore(snap); R.clear_base(); cancel = float(np.linalg.norm(mesh_world() - Xs, axis=1).max() * 1e3)
        res = []
        for rep in range(3):
            reset(); rng = np.random.default_rng(5); ev = hand_events(a, [a + off * m], rng, jump_p=1.0)
            rec = run_drag(dname, ev, pins=pinspec(pins)); res.append(mesh_world())
        rows.append(dict(dragged=dname, pins=[x[0] for x in pins], cancel_while_pending=pend, cancel_mesh_mm=round(cancel, 4), repeat2_vs_1_mm=round(float(np.linalg.norm(res[1] - res[0], axis=1).max() * 1e3), 4),
                         repeat3_vs_1_mm=round(float(np.linalg.norm(res[2] - res[0], axis=1).max() * 1e3), 4)))
        log("CANCEL52", rows[-1])
    out["cancel_repeat"] = rows
    # keyed frames: every plan control keyed at 1, 11, 21, 31 (rotation + location); drag at 16 through step() with a jump released while pending, then the key step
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
    for f, dname, pins, off, how in [(16, "RightHandTip", [("Hips", "both")], 0.2 * UP + 0.2 * FWD, "timer"), (16, "RightHandTip", [("Hips", "both")], 0.5 * UP + 0.4 * FWD, "jump, release pending"),
                                     (11, "Hips", feet, -0.1 * UP + 0.05 * FWD, "jump, release pending")]:
        build(); A0 = frames(); sc.frame_set(f); R.vl.update(); dj = B.j(dname); a = R.joint_world()[0][dj]
        if how == "timer": rec = run_drag(dname, evs(smooth(a, a + off * m, 30)), pins=pinspec(pins))
        else: rec = run_drag(dname, [("mv", a + off * m, "jump")], pins=pinspec(pins))
        n = R.key_controls(rec["sess"].controls, f, switch_props=False); A1 = frames(); ch = {g: float(np.linalg.norm(A1[g] - A0[g], axis=1).max() * 1e3) for g in FR}
        rows.append(dict(frame=f, dragged=dname, how=how, pending_at_release=rec["pending_at_release"], keys=n, at_drag_frame_mm=round(ch[f], 1), keyed_frames_mm={g: round(ch[g], 4) for g in (1, 11, 21, 31) if g != f},
                         after_last_key_max=round(max(ch[g] for g in range(32, 41)), 4)))
        log("KEYED52", rows[-1])
    out["keyed"] = rows
    RES["harm52"] = out


# ---------------------------------------------------------------------------------- 5: toggles mid-drag
def t_toggles():
    feet = [("footL", "both"), ("footR", "both")]; m = MM * 1000; rows = []; dj = B.j("RightHandTip")
    kinds = [("PIN loc", lambda s, j: s.set_pin(j, "loc")), ("PIN rot", lambda s, j: s.set_pin(j, "rot")), ("LOCK stop", lambda s, j: s.set_lock(j, stop=True)),
             ("LOCK rot", lambda s, j: s.set_lock(j, rot=True)), ("lock_joint", lambda s, j: s.lock_joint(j))]
    joints = ["Hips", "Spine1", "Neck", "LeftHand", "LeftForeArm", "RightShoulder"]
    for where, off in [("in reach", 0.20 * FWD + 0.15 * UP), ("out of reach", 0.45 * FWD + 0.45 * UP)]:
        for jn in joints:
            for kl, fn in kinds:
                lab = "%s | %s | %s" % (where, jn, kl)
                if not want(where): continue
                reset(); a = R.joint_world()[0][dj]; X = a + off * m; near = a + 0.002 * m * FWD
                ev = evs(smooth(a, X, 40), 300) + [("mv", X, "still")] + [("pause", 300)] + evs(smooth(X, near, 40), 600)
                kt = 41      # the event index of the still move right after the pause (the toggle comes just before it)
                rec = run_drag("RightHandTip", ev, pins=pinspec(feet), mid={kt: (lambda s, jn=jn, fn=fn: fn(s, B.n(jn)))})
                fr = rec["frames"]; kinds_ = fr["kind"]
                mvk = [k for k in range(len(kinds_)) if kinds_[k] != "settle"]; f_t = mvk[40]          # the frame of the still move after the toggle
                f_end = mvk[41] if len(mvk) > 41 else len(kinds_)
                jump_first = fr["jump"][f_t]; tot = jmm(np.zeros(1), np.zeros(1)) if False else None
                # total body change from before the toggle to the settled pose after it
                rows.append(dict(where=where, joint=jn, kind=kl, toggle_frame_jump_mm=round(jump_first, 2), toggle_frame_joint=fr["jumpj"][f_t], toggle_frame_deg=round(fr["deg"][f_t], 2),
                                 frames_after=[round(x, 2) for x in fr["jump"][f_t + 1:f_end][:8]], sum_after_toggle_mm=round(float(sum(fr["jump"][f_t:f_end])), 1),
                                 miss_before=round(fr["miss"][f_t - 1], 1), miss_after=round(fr["miss"][f_end - 1], 1), back_at_press_body_mm=round(jmm(rec["Plast"], rec["P0"]), 1), pops=len(pops(fr)),
                                 slip_max=round(max(fr["slip"]), 2)))
                log("TOG", json.dumps(rows[-1]))
    RES["toggles"] = rows
    # the 18.5 mm case: Rigify hips pin switched on, mouse still, hand out of reach, feet pinned / nothing pinned; which joints move, settle frames
    rows = []
    for base, pins in [("feet pinned", feet), ("nothing pinned", [])]:
        for kd in ("loc", "both"):
            reset(); a = R.joint_world()[0][dj]; X = a + (0.35 * FWD + 0.35 * UP) * m
            ev = evs(smooth(a, X, 40), 300) + [("mv", X, "still"), ("pause", 600)]
            rec = run_drag("RightHandTip", ev, pins=pinspec(pins), mid={41: (lambda s, kd=kd: s.set_pin(B.n("Hips"), kd))})
            fr = rec["frames"]; mvk = [k for k in range(len(fr["kind"])) if fr["kind"][k] != "settle"]; f_t = mvk[40]
            Pb = None
            rows.append(dict(base=base, kind=kd, jump_frames=[round(x, 2) for x in fr["jump"][f_t:f_t + 10]], joints=fr["jumpj"][f_t:f_t + 4], miss_before=round(fr["miss"][f_t - 1], 1), miss_after=round(fr["miss"][-1], 1)))
            log("HIPSPIN", json.dumps(rows[-1]))
    RES["hipspin"] = rows


# ---------------------------------------------------------------------------------- V53: a pin switched OFF in the middle of a drag (the pin was placed before the drag)
def t_pinoff():
    feet = [("footL", "both"), ("footR", "both")]; m = MM * 1000; rows = []; dj = B.j("RightHandTip")
    for where, off in [("in reach", 0.20 * FWD + 0.15 * UP), ("out of reach", 0.45 * FWD + 0.45 * UP)]:
        for jn, kd in [("Hips", "loc"), ("Hips", "rot"), ("Hips", "both"), ("Spine1", "loc"), ("Neck", "loc"), ("LeftHand", "both"), ("LeftForeArm", "loc"), ("RightShoulder", "loc"), ("LeftLeg", "loc")]:
            reset(); a = R.joint_world()[0][dj]; X = a + off * m
            ev = evs(smooth(a, X, 40), 300) + [("mv", X, "still")] + [("pause", 1800)]
            kt = 41
            pins = pinspec(feet + [(jn, kd)])
            rec = run_drag("RightHandTip", ev, pins=pins, mid={kt: (lambda s, jn=jn: s.clear_pin(B.n(jn)))})
            fr = rec["frames"]; kinds_ = fr["kind"]; mvk = [k for k in range(len(kinds_)) if kinds_[k] != "settle"]; f_t = mvk[40]; f_end = len(kinds_)
            rows.append(dict(where=where, joint=jn, kind=kd, toggle_frame_jump_mm=round(fr["jump"][f_t], 2), toggle_frame_joint=fr["jumpj"][f_t], toggle_frame_deg=round(fr["deg"][f_t], 2),
                             frames_after=[round(x, 2) for x in fr["jump"][f_t + 1:f_t + 11]], max_frame_after=round(max(fr["jump"][f_t:]), 2), frames_to_rest=int(sum(1 for x in fr["pending"][f_t:] if x)),
                             release_jump_mm=round(rec["release_jump_mm"], 2), pops=len(pops(fr))))
            log("PINOFF", json.dumps(rows[-1]))
    RES["pinoff"] = rows



# ---------------------------------------------------------------------------------- V53: step() with the old solver, release() time cap
def t_oldstep():
    feet = [("footL", "both"), ("footR", "both")]; m = MM * 1000; rows = []
    old = R.make_solver("press_e+")
    for dname, pins, off in [("RightHandTip", feet, 0.25 * unit(FWD + UP)), ("Hips", feet, -0.15 * UP + 0.05 * FWD), ("LeftFoot", [("footR", "both")], 0.3 * unit(FWD + UP))]:
        res = {}
        for api in ("move", "step"):
            reset(); dj = B.j(dname); a = R.joint_world()[0][dj]; pose = R.read_pose()[0]
            sess = pp.DragSession(R, old, MODE, pinned=[]).press(pose.copy(), dj, pin_specs=pinspec(pins), locks=[], authored=False)
            err = None; pend = []
            try:
                for t in smooth(a, a + off * m, 20):
                    if api == "move": sess.move_world(R.to_world(t)); sess.write_step()
                    else:
                        sess.step(R.to_world(t)); pend.append(bool(sess.pending)); sess.settle(); sess.tick(True)
                fr = sess.release()
            except Exception as e:
                import traceback; traceback.print_exc(); err = repr(e); fr = {}
            res[api] = (R.joint_world()[0].copy(), err, pend, fr.get("release") if isinstance(fr, dict) else None)
        rows.append(dict(dragged=dname, error=res["step"][1], pending_any=any(res["step"][2]), max_diff_step_vs_move_mm=(round(jmm(res["step"][0], res["move"][0]), 6) if res["step"][1] is None else None), release=res["step"][3]))
        log("OLDSTEP", json.dumps(rows[-1]))
    RES["oldstep"] = rows


def t_relcap():
    feet = [("footL", "both"), ("footR", "both")]; m = MM * 1000; rows = []
    cases = [("hand | feet, 600 far", "RightHandTip", feet, 0.60 * unit(UP + RIGHT)), ("hand | 0 pins, 600 far", "RightHandTip", [], 0.60 * unit(UP + RIGHT)), ("head | hips, 400 fwd", "HeadTop", [("Hips", "both")], 0.40 * FWD),
             ("knee | foot, 500", "LeftLeg", [("footR", "both")], 0.50 * unit(FWD + UP)), ("hips | feet, 500 down", "Hips", feet, -0.5 * UP)]
    for lab, dname, pins, off in cases:
        for cap in (250.0, 20.0, None):
            reset(); dj = B.j(dname); a = R.joint_world()[0][dj]; pose = R.read_pose()[0]
            sess = pp.DragSession(R, SOL["puppet"], MODE, pinned=[]).press(pose.copy(), dj, pin_specs=pinspec(pins), locks=[], authored=False)
            sess.step(R.to_world(a + off * m)); Pl = R.joint_world()[0].copy()
            t0 = time.perf_counter(); fr = sess.release(max_ms=cap) if cap is not None else sess.release(max_ms=1e9); ms = (time.perf_counter() - t0) * 1e3
            P1 = R.joint_world()[0]; ri = fr.get("release", {})
            rows.append(dict(case=lab, cap=cap, total_release_ms=round(ms, 1), solve_ms=ri.get("solve_ms"), stopped_early=ri.get("stopped_early"), substeps=ri.get("substeps"), jump_at_release_mm=round(jmm(P1, Pl), 1), miss_mm=round(float(np.linalg.norm(P1[dj] - (a + off * m)) / MM), 1)))
            log("RELCAP", json.dumps(rows[-1]))
    RES["relcap"] = rows


def t_carry3():
    m = MM * 1000; rows = []; feet = [("footL", "both"), ("footR", "both")]
    cases = [("hips side 300, L hand pinned", "Hips", [("handL", "both")], 0.30 * RIGHT), ("hips side 300, R hand pinned (carried side)", "Hips", [("handR", "both")], 0.30 * RIGHT),
             ("hips side 300 down 100, L hand + feet pinned", "Hips", [("handL", "both")] + feet, 0.30 * RIGHT - 0.10 * UP), ("chest fwd 200, nothing pinned", "Spine2", [], 0.20 * FWD),
             ("chest side 200, nothing pinned", "Spine2", [], 0.20 * RIGHT), ("head top fwd 250, hips pinned", "HeadTop", [("Hips", "both")], 0.25 * FWD), ("hips down 250, L hand pinned", "Hips", [("handL", "both")], -0.25 * UP)]
    for lab, dname, pins, off in cases:
        if not want(lab): continue
        reset(); dj = B.j(dname); a = R.joint_world()[0][dj]; X0 = mesh_world()
        rec = run_drag(dname, evs(smooth(a, a + off * m, 60)), pins=pinspec(pins)); sm = summarize(rec, pin_shorts(pinspec(pins)))
        P0, P1, D0, D1 = rec["P0"], rec["P1"], rec["D0"], rec["D1"]; C = B.j("Spine2")
        vs = lambda s: round(float(rot_angle_deg(D1[C].T @ D1[B.j(s)], D0[C].T @ D0[B.j(s)])), 1)
        hh = lambda s: round(float((P1[B.j(s)] - P0[B.j(s)]) @ UP / MM), 1)
        dd = lambda s: [round(float(x), 1) for x in (P1[B.j(s)] - P0[B.j(s)]) / MM]
        row = dict(case=lab, chest_tilt_deg=round(float(rot_angle_deg(D1[C], D0[C])), 1), free_arm_vs_chest_deg=dict(R_upper=vs("RightArm"), R_fore=vs("RightForeArm"), L_upper=vs("LeftArm")),
                   head_vs_chest_deg=vs("Head"), hand_height_mm=dict(R=hh("RightHandTip"), L=hh("LeftHandTip")), feet_moved=dict(L=dd("LeftFoot"), R=dd("RightFoot")), hips_moved=dd("Hips"),
                   slip_max=sm["slip_max_mm"], slip_release=sm["slip_release_mm"], slip_deg=sm["slip_max_deg"], miss=sm["miss_release_mm"], pops=sm["pops"], pop_max=sm["pop_max_mm"])
        rows.append(row); log("CARRY", json.dumps(row))
        CAPS["carry_%d" % len(rows)] = dict(X0=X0, X1=mesh_world(), P1=P1 / m, target=(a + off * m) / m)
    RES["carry3"] = rows


T = dict(oldstep=t_oldstep, relcap=t_relcap, pinoff=t_pinoff, carry3=t_carry3, tasks=t_tasks,overshoot=t_overshoot, limbmid=t_limbmid, settle=t_settle, harm52=t_harm52, toggles=t_toggles)
extra = OPT.get("extra")
if extra: exec(open(extra).read())
for t in TESTS:
    t0 = time.time()
    try: T[t]()
    except Exception as e:
        import traceback; traceback.print_exc(); RES.setdefault("errors", []).append("%s: %r" % (t, e))
    RES.setdefault("seconds", {})[t] = round(time.time() - t0, 1)
json.dump(RES, open(os.path.join(OUT, "r_%s_%s_%s.json" % (KIND, VER, TAG)), "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else (int(o) if isinstance(o, np.integer) else str(o)))
if RAW: np.savez_compressed(os.path.join(OUT, "raw_%s_%s_%s.npz" % (KIND, VER, TAG)), **{"%s##%s" % (k, f): v for k, d in RAW.items() for f, v in d.items()})
if CAPS:
    arr = {}
    for key, c in CAPS.items():
        for f_, v in c.items():
            if f_ == "lab": continue
            arr["%s|%s" % (key, f_)] = np.asarray(v, np.float32)
    arr["FACES"] = FACES if FACES is not None else np.zeros((0, 3), int); arr["parent"] = S.parent; arr["names"] = np.array(S.names)
    np.savez_compressed(os.path.join(OUT, "caps_%s_%s_%s.npz" % (KIND, VER, TAG)), **arr)
log("DONE")
