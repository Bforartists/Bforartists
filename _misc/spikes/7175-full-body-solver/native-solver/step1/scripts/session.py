# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""(c) / (d) A long emulated session through the window's own drag path, headless Bforartists. Used twice: in SHADOW mode (the shim runs Python and C++ side by side and logs the differences) and for timing.
-- <out dir> <plain|rigify|tentacle|steps> [scales=1.0,0.6,1.4] [ops=1] [holds=1] [rounds=1] [timing=0] [tag=x]
Gestures (all through the window's Core / Drag / operator code, nothing of the solver is called directly):
  G1  scenario drags (Core.begin_drag + Drag.move per mouse event + settle / polish + finish = release): joint drags, pins (location, location+rotation), LOCK joint / rotation / stop, pins and locks switched on and
      off in the MIDDLE of a drag, flicks (3 big mouse jumps), skin drags with a grab point (a point of the bone off its axis), drags that are cancelled and drags that are released
  G2  the window's operators (ev61: keymap dispatch, PUPPET_OT_drag.invoke / modal): press on a joint dot, Ctrl (rotate) and Alt (twist) on a dot, press on the SKIN (surface drag, grab point), release
  G3  Live contact holds: the animation with contacts (made as an animator does), Live on, frame_set over every quarter frame, forwards and backwards, with the Live cache cleared so every frame is a first visit
timing=1: the same gestures, per step wall times are written (drag step = Drag.move, hold frame = frame_set of a first visit) to <out>/timing_<tag>.json
"""
import sys, os, json, math, time, traceback, random
W = os.environ["PUPPET_WIN"]
sys.path.insert(0, W + "/tests/p61")
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; KIND = A[1]; OPT = dict(a.split("=", 1) for a in A[2:])
SCALES = [float(x) for x in OPT.get("scales", "1.0,0.6,1.4").split(",")]; OPS = OPT.get("ops", "1") == "1"; HOLDS = OPT.get("holds", "1") == "1"; ROUNDS = int(OPT.get("rounds", "1")); TIMING = OPT.get("timing", "0") == "1"; TAG = OPT.get("tag", "x")
import numpy as np, bpy, rv, scn61
G = scn61.open_scene({"plain": "blind_plain", "rigify": "blind_rigify", "tentacle": "tentacle", "steps": "steps"}[KIND], OUT)
C, R, S, E, PW = G["C"], G["R"], G["S"], G["E"], G["PW"]
import solve_puppet as SP, puppet_v61_live as LIVE
sc = rv.sc(); up = np.array(R.up, float); fwd = np.array(R.fwd, float); lat = np.cross(up, fwd); H = R.height_world
pc = time.perf_counter; ST = dict(hold_calls=0, gestures=0, failed=0, errors=[], drag_steps=[], hold_frames=[], ops=0)
def log(*a): print("SESSION", *a, flush=True)
def smooth(t): return t * t * (3 - 2 * t)
LIVE.S["on"] = False; rv.autokey(False)


# ------------------------------------------------------------------------------------------------------------------------------ G1
def timed_move(d, tgt):
    t0 = pc(); d.move(tgt); dt = pc() - t0
    if TIMING: ST["drag_steps"].append(dt * 1e3)


def ncalls():
    ns = sys.modules.get("native_shim"); return ns._TOTAL["calls"] if ns is not None else 0


CAT = {}   # gesture category -> [gestures, solver calls]


def gesture(name, fn):
    ST["gestures"] += 1; c0 = ncalls(); cat = name.split()[0] if name.split()[0] in ("op", "skin") else "g1"
    if name.startswith("op "): cat = "op " + name.split()[-1]
    try: fn()
    except Exception as e:
        ST["failed"] += 1; ST["errors"].append("%s: %s" % (name, repr(e)[:200])); log("GESTURE FAILED", name, traceback.format_exc()[-600:])
        try:
            if C.drag is not None: C.drag.cancel(); C.end_drag()
        except Exception: pass
    e = CAT.setdefault(cat, [0, 0]); e[0] += 1; e[1] += ncalls() - c0


def run(name, pins=(), dj=None, delta=None, events=(), nm=40, settle=False, grab=None, flick=False):
    snap = C.snap_all()
    for jn, what in pins: C.toggle(jn, what)
    j = S.idx[dj]; d = C.begin_drag(j); sess = d.sess
    if grab is not None:
        kids = [c for c in range(S.N) if S.parent[c] == j]; c = kids[0] if kids else j; P0 = sess.pose0.P
        pw = R.to_world(P0[j] + grab[0] * (P0[c] - P0[j])) + np.asarray(grab[1], float)
        sess.grab = np.asarray(R.grab_from_world(sess.pose0, j, pw), float).copy()
    p0 = np.asarray(R.to_world(sess._pt(sess.pose0)), float)
    ks = [nm // 3, 2 * nm // 3, nm] if flick else range(1, nm + 1)
    for k in ks:
        for (kk, jn, what) in events:
            if kk == k: d.apply(jn, what)
        timed_move(d, p0 + np.asarray(delta, float) * smooth(k / nm))
    if settle: rv.rest(d); d.finish(False, sc.frame_current)
    else: d.cancel()
    C.end_drag(); C.restore_all(snap); C.toggle(S.names[0], "CLEAR_ALL"); R.rebind(); R.vl.update()


def fj(*cands):
    for c in cands:
        for n in S.names:
            if n.split(":")[-1].lower() == c.lower(): return n
    raise KeyError(cands)


def g1(scale, flip):
    f = flip
    if KIND == "tentacle":
        tip = "t12.tip"; L = lat * f
        gesture("t1", lambda: run("pins t03 + tip, drag t08", [("t03", "PIN_LOC"), (tip, "PIN_LOC")], "t08", L * 0.15 * H * scale, settle=True))
        gesture("t2", lambda: run("lock stop t05, drag tip", [("t05", "LOCK_STOP")], tip, (fwd + up) * 0.2 * H * scale, settle=True))
        gesture("t3", lambda: run("lock rot t08, drag tip side", [("t08", "LOCK_ROT")], tip, L * 0.25 * H * scale))
        gesture("t4", lambda: run("pin loc+rot tip, drag t10", [(tip, "PIN_LOC"), (tip, "PIN_ROT")], "t10", fwd * 0.1 * H * scale, settle=True))
        gesture("t5", lambda: run("lock joint t06, drag t09", [("t06", "LOCK_JOINT")], "t09", L * 0.12 * H * scale))
        gesture("t6", lambda: run("mid-drag pin t04 on/off", [], tip, -up * 0.25 * H * scale, events=[(12, "t04", "PIN_LOC"), (28, "t04", "PIN_LOC")]))
        gesture("t7", lambda: run("flick tip", [], tip, (L - up) * 0.3 * H * scale, flick=True, settle=True))
        gesture("t8", lambda: run("grab t06 off axis, pull side", [], "t06", L * 0.12 * H * scale, grab=(0.5, fwd * 0.03 * H), settle=True))
        gesture("t9", lambda: run("grab t10 off axis, pull up", [("t03", "PIN_LOC")], "t10", up * 0.15 * H * scale, grab=(0.5, L * 0.02 * H)))
        gesture("t10", lambda: run("tip free drag release", [], tip, (fwd * 0.3 + up * 0.1) * H * scale, settle=True))
        return
    lf, rf, lh, rh = (scn61.jname(S, k) for k in ("lfoot", "rfoot", "lhand", "rhand")); hips, chest, head = (scn61.jname(S, k) for k in ("hips", "chest", "head"))
    larm = fj("LeftArm", "uarm_L"); lfa = fj("LeftForeArm", "farm_L"); lleg = fj("LeftLeg", "shin_L"); lup = fj("LeftUpLeg", "thigh_L")
    FEET = [(lf, "PIN_LOC"), (rf, "PIN_LOC")]; FOUR = FEET + [(lh, "PIN_LOC"), (rh, "PIN_LOC")]; Lf = lat * f; s = scale
    gesture("h1", lambda: run("four pins, hips down", FOUR, hips, -up * 0.10 * H * s, settle=True))
    gesture("h2", lambda: run("four pins, hips fwd", FOUR, hips, fwd * 0.08 * H * s))
    gesture("h3", lambda: run("feet + right hand loc+rot, chest side", FEET + [(rh, "PIN_LOC"), (rh, "PIN_ROT")], chest, Lf * 0.12 * H * s, settle=True))
    gesture("h4", lambda: run("feet + lock joint elbow, drag left hand", FEET + [(lfa, "LOCK_JOINT")], lh, (fwd + up) * 0.25 * H * s))
    gesture("h5", lambda: run("feet + lock stop chest, drag head", FEET + [(chest, "LOCK_STOP")], head, (fwd + Lf) * 0.08 * H * s, settle=True))
    gesture("h6", lambda: run("right foot pinned + lock rot knee, drag left foot", [(rf, "PIN_LOC"), (lleg, "LOCK_ROT")], lf, (fwd + up) * 0.10 * H * s))
    gesture("h7", lambda: run("four pins, drag head back", FOUR, head, -fwd * 0.10 * H * s))
    gesture("h8", lambda: run("feet + hips pinned, chest fwd", FEET + [(hips, "PIN_LOC")], chest, fwd * 0.12 * H * s, settle=True))
    gesture("h9", lambda: run("feet + chest pinned, hips side", FEET + [(chest, "PIN_LOC")], hips, Lf * 0.10 * H * s))
    gesture("h10", lambda: run("feet, drag rh, pin lh on/off, lock chest mid-drag", FEET, rh, (fwd + up) * 0.3 * H * s, events=[(10, lh, "PIN_LOC"), (25, lh, "PIN_LOC"), (30, chest, "LOCK_STOP")], settle=True))
    gesture("h11", lambda: run("feet, flick left hand", FEET, lh, (Lf + up) * 0.4 * H * s, flick=True, settle=True))
    gesture("h12", lambda: run("feet, drag left foot rot-pinned", FEET + [(lf, "PIN_ROT")], lf, fwd * 0.08 * H * s))
    gesture("h13", lambda: run("grab chest off axis, pull side (feet + hips pinned)", FEET + [(hips, "PIN_LOC")], chest, Lf * 0.12 * H * s, grab=(0.5, fwd * 0.08 * H), settle=True))
    gesture("h14", lambda: run("grab chest off axis, pull side (feet pinned)", FEET, chest, -Lf * 0.10 * H * s, grab=(0.3, fwd * 0.08 * H)))
    gesture("h15", lambda: run("grab upper arm mid-bone, pull fwd", FEET, larm, fwd * 0.15 * H * s, grab=(0.5, up * 0.02 * H), settle=True))
    gesture("h16", lambda: run("grab thigh, pull fwd", [(rf, "PIN_LOC")], lup, fwd * 0.12 * H * s, grab=(0.5, fwd * 0.04 * H)))
    gesture("h17", lambda: run("grab head off axis, pull side", FEET, head, Lf * 0.08 * H * s, grab=(0.5, fwd * 0.06 * H), settle=True))
    gesture("h18", lambda: run("grab hips off axis, pull fwd", FEET, hips, fwd * 0.08 * H * s, grab=(0.0, Lf * 0.08 * H)))
    gesture("h19", lambda: run("hand free drag release", [], lh, (fwd + up) * 0.35 * H * s, settle=True))
    gesture("h20", lambda: run("head free drag, hips pinned", [(hips, "PIN_LOC")], head, (fwd + Lf) * 0.12 * H * s, settle=True))


# ------------------------------------------------------------------------------------------------------------------------------ G2
def g2(seed):
    import ev61
    P = C.joint_positions().copy(); cam = ev61.Cam(R, P, yaw=0.0); region, rv3d = ev61.install(PW, cam); ctx = ev61.Ctx(G, region, rv3d)
    bpy.context.window_manager.puppet_w5.surface_drag = True; rs = np.random.RandomState(seed)
    def reset():
        C.restore_all(C.init_snap); C.dirty = True; R.rebind(); R.vl.update(); C.skin.invalidate(); C.hover = None; C.hover_sec = None; C.drag = None
    names = [n for n in S.names if not S.is_end[S.idx[n]]]
    # dots: plain / Ctrl / Alt on a handful of joints, each with a different drag direction
    for jn in [names[i] for i in rs.permutation(len(names))[:6]]:
        j = S.idx[jn]
        for tag, kw in (("plain", {}), ("ctrl", dict(ctrl=True)), ("alt", dict(alt=True))):
            def f():
                reset(); x, y = [round(v) for v in cam.to2(P[j])]; dx, dy = rs.randint(-80, 80), rs.randint(-80, 80)
                ev61.run_drag(PW, ctx, x, y, (x + dx, y + dy), steps=8, rest=rv.rest, **kw); C.drag = None; ST["ops"] += 1
            gesture("op %s %s" % (jn, tag), f)
    # skin presses (surface drag, grab point): mesh points away from every dot
    dg = bpy.context.evaluated_depsgraph_get(); pts = []; scr = [cam.to2(p) for p in P]
    for mn in R.map["meshes"]:
        ob = bpy.data.objects[mn].evaluated_get(dg); me = ob.data; M = np.array(ob.matrix_world)
        vs = np.array([v.co[:] for v in me.vertices]); w = vs @ M[:3, :3].T + M[:3, 3]
        for i in rs.permutation(len(w))[:3000]:
            x, y = cam.to2(w[i])
            if min(math.hypot(x - a, y - b) for a, b in scr) > 35.0: pts.append((x, y))
    n_ok = 0
    for idx in rs.permutation(len(pts))[:60]:
        if n_ok >= 14: break
        mx, my = [float(round(c)) for c in pts[idx]]
        o, v = cam.ray(mx, my); hit = C.skin_ray(np.array(o), np.array(v))
        if hit is None or hit["joint"] is None: continue
        n_ok += 1
        def f():
            reset(); dx, dy = rs.randint(-90, 90), rs.randint(-90, 90)
            ev61.run_drag(PW, ctx, mx, my, (mx + dx, my + dy), steps=8, rest=rv.rest); C.drag = None; ST["ops"] += 1
        gesture("skin %d,%d" % (mx, my), f)
    reset()


# ------------------------------------------------------------------------------------------------------------------------------ G3
def g3():
    c0 = ncalls(); cons = E.holding(); allf = sorted({round(t, 6) for c in cons for t in [c["a"] + 0.25 * k for k in range(0, int(round(4 * (c["e"] - c["a"]))) + 1)]})
    def fs(t): sc.frame_set(int(math.floor(t + 1e-9)), subframe=float(t - math.floor(t + 1e-9)))
    LIVE.S["on"] = True; LIVE.mark_dirty(); fs(allf[0])
    for ps in range(2):
        for t in (allf if ps % 2 == 0 else allf[::-1]):
            LIVE.CACHE.clear()   # every visit is a first visit
            n0 = LIVE.S["solved"]; h0 = LIVE.S.get("hits", 0); t0 = pc(); fs(t); dt = pc() - t0
            if TIMING and LIVE.S["solved"] - n0 - (LIVE.S.get("hits", 0) - h0) > 0: ST["hold_frames"].append(dt * 1e3)
    LIVE.S["on"] = False; log("hold frames", len(allf), "x2, solved", LIVE.S["solved"]); ST["hold_calls"] = ncalls() - c0


# ------------------------------------------------------------------------------------------------------------------------------ main
t_start = pc()
try:
    g1(1.0, 1); g1(1.0, 1)  # warm up: imports, caches, the first native objects
    ST["drag_steps"].clear(); CAT.clear(); ST["gestures"] = 0; ST["failed"] = 0; ST["errors"].clear(); ST["ops"] = 0
    for rd in range(ROUNDS):
        for k, sc_ in enumerate(SCALES): g1(sc_, 1 if (k + rd) % 2 == 0 else -1)
        if OPS: g2(seed=11 + rd)
        if HOLDS: g3()
except Exception:
    ST["failed"] += 1; ST["errors"].append("main: " + traceback.format_exc()[-800:]); log("MAIN FAILED", traceback.format_exc()[-800:])
ST["secs"] = pc() - t_start
res = dict(kind=KIND, tag=TAG, N=S.N, scales=SCALES, rounds=ROUNDS, ops=OPS, holds=HOLDS, gestures=ST["gestures"], failed=ST["failed"], errors=ST["errors"][:10], op_gestures=ST["ops"], solver_calls_by_gesture_kind=CAT, hold_solver_calls=ST["hold_calls"], secs=ST["secs"],
           native_mode=os.environ.get("PUPPET_NATIVE", "0"), drag_steps_ms=ST["drag_steps"], hold_frames_ms=ST["hold_frames"], cpu=os.cpu_count())
os.makedirs(OUT, exist_ok=True); json.dump(res, open(os.path.join(OUT, "session_%s_%s.json" % (KIND, TAG)), "w"))
log("DONE", KIND, "gestures", ST["gestures"], "failed", ST["failed"], "ops", ST["ops"], "secs %.1f" % ST["secs"])
