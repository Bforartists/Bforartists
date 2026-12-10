"""W5 / M51 / M52 NEW FILE. Automated window run (M52: v5.2 window edition, scenarios s1..s13 as in v5.1 plus s14 flick tick by tick, s15 erratic 300 moves, s16 Esc while settling, s17 Esc on the settled flick and release of a flick) of the Puppet Pose tool with simulated events (own Bforartists window, started by launch_test_window.ps1 with --enable-event-simulate).
bforartists --factory-startup --enable-event-simulate -p 100 100 1400 850 <rig.blend> --python win_test.py -- <plain|rigify> <results dir> <screens dir> <tmp dir> [only]
Six scenarios per rig, each with a screenshot during the drag and after it. Quits by itself; a watchdog timer quits after 500 s (the launcher stops its own PID at 570 s)."""
import sys, os, time, json, math, traceback
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import bpy
from bpy_extras import view3d_utils
from mathutils import Vector
import puppet as pp
import window_setup as WS

A = sys.argv[sys.argv.index("--") + 1:]
KIND, RESDIR, SCRDIR, TMP = A[:4]; ONLY = A[4].split(",") if len(A) > 4 else None
os.makedirs(RESDIR, exist_ok=True); os.makedirs(SCRDIR, exist_ok=True)
OUT = dict(kind=KIND, blender=bpy.app.version_string)
perf = time.perf_counter
LOG = open(os.path.join(TMP, "win_test_%s.log" % KIND), "w")
def log(*a):
    s = " ".join(str(x) for x in a); LOG.write(s + "\n"); LOG.flush(); print(s, flush=True)

def until(fn, timeout=3.0): return ("until", fn, timeout)
def sleep(s): return ("sleep", s)
def sm(t): return t * t * (3 - 2 * t)

def send(type_, value, x, y, **kw): bpy.context.window_manager.windows[0].event_simulate(type=type_, value=value, x=int(x), y=int(y), **kw)

def to_window(pos3):
    win, a, r, sp = WS.win_area(); p2 = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, Vector(pos3)); return (r.x + p2.x, r.y + p2.y)

def screenshot(name):
    win, a, r, sp = WS.win_area()
    try:
        with WS.override(): bpy.ops.screen.screenshot(filepath=os.path.join(SCRDIR, name))
    except Exception as e: log("screenshot failed", name, repr(e))

# ---- state comparison ------------------------------------------------------------------------------------------------------------------------
def state():
    import puppet_window as PW
    C = PW.CORE; R = C.R; R.rebind(); P, D = R.joint_world(); return dict(P=P.copy(), D=D.copy(), chan=C.snap_all())

def cmp(a, b):
    import puppet_window as PW
    R = PW.CORE.R; dj = np.linalg.norm(a["P"] - b["P"], axis=1) * 1e3; worst = 0.0
    for k in a["chan"]:
        if isinstance(k, tuple): worst = max(worst, abs(float(a["chan"][k]) - float(b["chan"][k]))); continue
        for x, y in zip(a["chan"][k], b["chan"][k]): worst = max(worst, float(np.abs(np.array(x) - np.array(y)).max()))
    return dict(joint_mm=float(dj.max()), channel_abs=worst)

def jpos(jn):
    import puppet_window as PW
    C = PW.CORE; C.dirty = True; return C.joint_positions()[C.R.S.idx[jn]].copy()   # scene units (M51)

def RESET_CLICK(ui):  # M51: window pixel of the sidebar button "Reset pose to start" (set from the ready screenshot, see results)
    import puppet_window as PW
    return (1045, 850 - 622)         # M52: the two tuning rows added 40 px: with one pin in the list the button is at 622 px from the top of the window         # window pixel read from the screenshot of the ready window with one pin in the list (the button moves down 40 px with each pin or lock entry)

def vec(name, dist):
    import puppet_window as PW
    R = PW.CORE.R; return {"up": R.up, "down": -R.up, "fwd": R.fwd, "back": -R.fwd, "right": -R.lat, "left": R.lat}[name] * dist

# ---- gestures ---------------------------------------------------------------------------------------------------------------------------------
def rigP():  # M51: the rig's joints in scene units (read from the rig, not from the solver)
    import puppet_window as PW
    R = PW.CORE.R; R.rebind(); P, D = R.joint_world(); return R.to_world(P), D.copy()

def hover(jn):
    import puppet_window as PW
    p = to_window(jpos(jn)); send('MOUSEMOVE', 'NOTHING', p[0] + 9, p[1] + 7); yield sleep(0.15); send('MOUSEMOVE', 'NOTHING', *p); yield until(lambda: PW.CORE.hover == jn, 1.5)
    if PW.CORE.hover != jn: log("HOVER FAILED", jn, p, PW.CORE.hover)
    return p

def key(k, jn=None, ctrl=False):
    p = to_window(jpos(jn)) if jn else (700, 400)
    send(k, 'PRESS', *p, ctrl=ctrl); send(k, 'RELEASE', *p, ctrl=ctrl)
    yield sleep(0.15)

def place(jn, k):
    import puppet_window as PW
    yield from hover(jn); yield from key(k, jn); log("place", jn, k, "pins=", sorted(PW.CORE.pins), "msg=", PW.CORE.msg)

def drag(jn, offsets, n=14, label="", shot=None, burst=False, esc=False, mid=None, back=False, shot_at=None):
    """left drag on joint jn by the world offsets; shot: screenshot name before the release; esc: Esc instead of release; mid: {step: (key, joint name)} keys sent while the button is held;
    back: after the way out come back along the same path to the start pixel (M51 out-and-back); result in RES"""
    import puppet_window as PW
    C = PW.CORE; R = C.R; j0 = jpos(jn); tot = sum((vec(a, b) for a, b in offsets), np.zeros(3)); p0 = to_window(j0); before = state(); Pb0, _ = rigP()
    send('MOUSEMOVE', 'NOTHING', *p0); yield sleep(0.1); ev0 = C.events
    send('LEFTMOUSE', 'PRESS', *p0); yield until(lambda: C.drag is not None, 2.0)
    ok = C.drag is not None; px = p0; mids = []; at_out = None
    fr = [sm(k / (n * 4)) for k in range(1, n * 4 + 1)] if burst else [sm(k / n) for k in range(1, n + 1)]
    if back: fr = fr + [1.0 - sm(k / n) for k in range(1, n + 1)]
    if burst:
        for f in fr: px = to_window(j0 + tot * f); send('MOUSEMOVE', 'NOTHING', *px)
        yield until(lambda: C.drag is not None and abs(C.solved) >= 1, 2.0); yield sleep(0.5)
    else:
        for i, f in enumerate(fr, 1):
            px = to_window(j0 + tot * f); s0 = C.solved; send('MOUSEMOVE', 'NOTHING', *px); yield until(lambda: C.solved > s0, 1.5)
            if back and i == n: at_out = float(np.linalg.norm(rigP()[0][R.S.idx[jn]] - Pb0[R.S.idx[jn]]) * 1e3)
            if shot and shot_at is not None and i == shot_at: yield sleep(0.2); screenshot(shot); shot = None
            if mid and i in mid:
                k_, jn2 = mid[i]; Pb, Db = rigP(); j2 = R.S.idx[jn2]; pk = to_window(Pb[j2]); st_before = sorted(C.pins)
                send(k_, 'PRESS', *pk); send(k_, 'RELEASE', *pk); yield sleep(0.2)
                s0 = C.solved; send('MOUSEMOVE', 'NOTHING', *px); yield until(lambda: C.solved > s0, 1.5); yield sleep(0.05)
                Pa, Da = rigP(); st = C.pins.get(jn2)
                mids.append(dict(step=i, key=k_, joint=jn2, state=None if st is None else dict(loc=st["loc"] is not None, rot=st["rot"] is not None, stop=bool(st["stop"]), lrot=bool(st["lrot"])), msg=C.msg,
                                 toggled_joint_jump_mm=float(np.linalg.norm(Pa[j2] - Pb[j2]) * 1e3), all_joints_jump_mm=float(np.linalg.norm(Pa - Pb, axis=1).max() * 1e3),
                                 toggled_joint_turn_deg=float(pp.rot_angle_deg(Db[j2], Da[j2])), P_at_toggle=Pb[j2].copy()))
    yield sleep(0.25)
    back_err = None
    if back: back_err = cmp(before, state())["joint_mm"]                       # before the release: how far is the body from the start pose, with the mouse back on the press pixel
    if shot: screenshot(shot)
    if esc:
        send('ESC', 'PRESS', *px); send('ESC', 'RELEASE', *px)
    else: send('LEFTMOUSE', 'RELEASE', *px)
    yield until(lambda: C.drag is None, 3.0); yield sleep(0.3)
    ld = C.last_drag; times = list(ld.times) if ld else []; rounds = list(ld.rounds) if ld else []; stimes = list(ld.settle_times) if ld else []  # M52
    Pe, _ = rigP()
    for m in mids: m["slip_after_release_mm"] = float(np.linalg.norm(Pe[R.S.idx[m["joint"]]] - m["P_at_toggle"]) * 1e3); m.pop("P_at_toggle")
    r = dict(label=label, started=ok, n_moves=len(times), events=C.events, solved=C.solved, step_median_ms=float(np.median(times)) if times else None, step_p95_ms=float(np.percentile(times, 95)) if times else None,
             step_worst_ms=float(max(times)) if times else None, rounds_median=float(np.median(rounds)) if rounds else None, rounds_max=int(max(rounds)) if rounds else None,
             miss_mm=float(np.linalg.norm(jpos(jn) - (j0 + tot * (fr[-1] if fr else 1))) * 1e3), cancelled=esc, result=ld.result if (ld and not esc) else None, mid=mids,
             out_and_back_error_mm=back_err, at_far_point_moved_mm=at_out, settle_calls=len(stimes), settle_median_ms=float(np.median(stimes)) if stimes else None, settle_worst_ms=float(max(stimes)) if stimes else None,
             substeps_per_step_median=float(np.median(ld.sub_counts)) if ld and ld.sub_counts else None, unfollowed=(ld.result.get("unfollowed") if (ld and getattr(ld, "result", None)) else None)); r["_times"] = times; r["_stimes"] = stimes  # M52
    RES.append(r); return r

def flick(jn, right, up, label="", shot=None, shot_after=None, esc_after=None, release_after=None, cap_s=4.0):
    """M52: press on joint jn, send ONE mouse move that is far away (right / up in metres in the view plane), then nothing. Samples the rig after every step() / settle() call (the window timer does the settle calls):
    distance of the dragged joint to the target, largest joint jump since the previous sample, call time, wall time. esc_after=k: Esc after k settle ticks while still pending (exact restore is checked);
    release_after=k: release after k settle ticks while still pending; otherwise waits until settled, then releases."""
    import puppet_window as PW
    C = PW.CORE; R = C.R; j0 = jpos(jn); jj = R.S.idx[jn]; p0 = to_window(j0); before = state(); Pprev = rigP()[0]
    tgt_nominal = j0 + vec("right", right) + vec("up", up); p1 = to_window(tgt_nominal)
    send('MOUSEMOVE', 'NOTHING', *p0); yield sleep(0.1); send('LEFTMOUSE', 'PRESS', *p0); yield until(lambda: C.drag is not None, 2.0)
    d = C.drag; samples = []; shot_done = False; esc_pending = None
    if d is None: RES.append(dict(label=label, started=False, _times=[])); return dict(started=False)
    key_ = lambda: (d.n_moves, len(d.settle_times))
    last = key_(); t0 = perf(); send('MOUSEMOVE', 'NOTHING', *p1)
    while perf() - t0 < cap_s:
        yield sleep(0.004)
        if key_() != last:
            first = len(samples) == 0; last = key_()
            Pn = rigP()[0]; tg = np.asarray(d.target_draw) if d.target_draw is not None else None
            jump = float(np.linalg.norm(Pn - Pprev, axis=1).max() * 1e3); Pprev = Pn
            kind = "step" if first else "settle"; ms = d.times[-1] if first else d.settle_times[-1]
            samples.append(dict(kind=kind, t_ms=round((perf() - t0) * 1e3), call_ms=round(ms, 1), dist_mm=None if tg is None else round(float(np.linalg.norm(Pn[jj] - tg) * 1e3), 1), max_joint_jump_mm=round(jump, 1), pending=bool(d.pending)))
            nset = len(d.settle_times)
            if shot and not shot_done and shot_after is not None and nset >= shot_after and d.pending: screenshot(shot); shot_done = True
            if esc_after is not None and nset >= esc_after: esc_pending = bool(d.pending); break
            if release_after is not None and nset >= release_after: esc_pending = bool(d.pending); break
        if not d.pending and samples and perf() - t0 > 0.1 and key_() == last: break
    yield sleep(0.1)
    if shot and not shot_done: screenshot(shot)
    settled_pose = rigP()[0]; tg = np.asarray(d.target_draw) if d.target_draw is not None else None
    final_miss = None if tg is None else float(np.linalg.norm(settled_pose[jj] - tg) * 1e3)
    if esc_after is not None:
        send('ESC', 'PRESS', *p1); send('ESC', 'RELEASE', *p1)
    else: send('LEFTMOUSE', 'RELEASE', *p1)
    ts = perf(); yield until(lambda: C.drag is None, 8.0); rel_ms = (perf() - ts) * 1e3; yield sleep(0.3)
    ld = C.last_drag; times = list(ld.times); stimes = list(ld.settle_times)
    r = dict(label=label, started=True, n_moves=len(times), events=C.events, solved=C.solved, step_median_ms=float(np.median(times)), step_p95_ms=float(np.percentile(times, 95)), step_worst_ms=float(max(times)),
             settle_calls=len(stimes), settle_median_ms=float(np.median(stimes)) if stimes else None, settle_worst_ms=float(max(stimes)) if stimes else None, rounds_median=float(np.median(ld.rounds)), rounds_max=int(max(ld.rounds)),
             pending_when_esc_or_release=esc_pending, final_miss_mm=final_miss, release_wall_ms=rel_ms, cancelled=esc_after is not None, result=None if esc_after is not None else ld.result, mid=[], out_and_back_error_mm=None, at_far_point_moved_mm=None,
             unfollowed=None if esc_after is not None else ld.result.get("unfollowed"))
    r["_times"] = times; r["_stimes"] = stimes
    r["samples"] = samples; r["n_ticks"] = len([s for s in samples if s["kind"] == "settle"]); r["worst_tick_ms_call"] = max([s["call_ms"] for s in samples if s["kind"] == "settle"], default=None)
    r["worst_jump_any_sample_mm"] = max([s["max_joint_jump_mm"] for s in samples], default=None); dd = [s["dist_mm"] for s in samples if s["dist_mm"] is not None]; r["dist_series_mm"] = dd
    r["worst_distance_increase_mm"] = max([dd[i + 1] - dd[i] for i in range(len(dd) - 1)], default=0.0)
    if esc_after is not None: r["esc_restores"] = cmp(before, state())
    RES.append(r); return r

def erratic(jn, n=300, seed=3, label=""):
    """M52: left drag on joint jn with a random walk of the mouse (n moves, each waits until it is solved), the rig sampled after every move: step time, pops (a joint jumps more than 5x the mouse step and 3 mm)"""
    import puppet_window as PW
    C = PW.CORE; R = C.R; j0 = jpos(jn); jj = R.S.idx[jn]; p0 = np.array(to_window(j0)); rng = np.random.RandomState(seed)
    send('MOUSEMOVE', 'NOTHING', *p0); yield sleep(0.1); send('LEFTMOUSE', 'PRESS', *p0); yield until(lambda: C.drag is not None, 2.0)
    d = C.drag; q = np.zeros(2); sp = np.zeros(2); Pprev = rigP()[0]; pops = 0; worst = 0.0; px = p0
    pxm = R.height_world * 1e3 / 330.0                    # about mm per pixel in the view plane (the character is about 330 px high at this zoom; only used to scale the pop rule)
    for k in range(n):
        sp = 0.6 * sp + 0.4 * rng.randn(2) * 12.0; q = np.clip(q + sp, -170, 170); px = p0 + q; s0 = C.solved
        send('MOUSEMOVE', 'NOTHING', *px); yield until(lambda: C.solved > s0, 1.5)
        Pn = rigP()[0]; jm = float(np.linalg.norm(Pn - Pprev, axis=1).max() * 1e3); mouse_mm = float(np.linalg.norm(sp) * pxm); Pprev = Pn
        if jm > max(5 * mouse_mm, 3.0): pops += 1
        worst = max(worst, jm)
    yield sleep(0.3)
    send('LEFTMOUSE', 'RELEASE', *px); yield until(lambda: C.drag is None, 8.0); yield sleep(0.3)
    ld = C.last_drag; times = list(ld.times); stimes = list(ld.settle_times)
    r = dict(label=label, started=True, n_moves=len(times), events=C.events, solved=C.solved, step_median_ms=float(np.median(times)), step_p95_ms=float(np.percentile(times, 95)), step_worst_ms=float(max(times)), settle_calls=len(stimes),
             settle_median_ms=float(np.median(stimes)) if stimes else None, settle_worst_ms=float(max(stimes)) if stimes else None, rounds_median=float(np.median(ld.rounds)), rounds_max=int(max(ld.rounds)), substeps_per_step_median=float(np.median(ld.sub_counts)),
             substeps_max=int(max(ld.sub_counts)), pops=pops, worst_jump_mm=worst, result=ld.result, mid=[], out_and_back_error_mm=None, at_far_point_moved_mm=None, unfollowed=ld.result.get("unfollowed"))
    r["_times"] = times; r["_stimes"] = stimes; RES.append(r); return r

def clear_all():
    yield from key('C')

def reset_pose():
    with WS.override():
        bpy.ops.puppet.reset_pose('INVOKE_DEFAULT')
    yield sleep(0.4)

# ---- scenarios -----------------------------------------------------------------------------------------------------------------------------------
def ang(a, b):
    a = a / np.linalg.norm(a); b = b / np.linalg.norm(b); return float(np.degrees(np.arccos(np.clip(a @ b, -1, 1))))

def names():
    if KIND == "plain":
        return dict(hips="mixamorig:Hips", head="mixamorig:Head", neck="mixamorig:Neck", hand_R="mixamorig:RightHand", hand_L="mixamorig:LeftHand", foot_L="mixamorig:LeftFoot",
                    foot_R="mixamorig:RightFoot", chest="mixamorig:Spine2", elbow_R="mixamorig:RightForeArm", toe_R="mixamorig:RightToeBase", uarm_R="mixamorig:RightArm")
    return dict(hips="hips", head="head", neck="neck", hand_R="hand_R", hand_L="hand_L", foot_L="foot_L", foot_R="foot_R", chest="spine3", elbow_R="farm_R", toe_R="toe_R", uarm_R="uarm_R")

def drift(jn, N):
    import puppet_window as PW
    C = PW.CORE; return float(np.linalg.norm(rigP()[0][C.R.S.idx[N[jn]]] - C.R.to_world(C.pins[N[jn]]["loc"])) * 1e3)

def script():
    import puppet_window as PW
    global RES
    RES = []
    for i in range(4):
        send('MOUSEMOVE', 'NOTHING', 30 + 40 * i, 20 + 400 * (i % 2)); yield sleep(0.3)
        send('ESC', 'PRESS', 640, 30); send('ESC', 'RELEASE', 640, 30); yield sleep(0.5)       # closes the first-run Quick Setup splash
    info = WS.prepare(KIND, TMP, mode="keep"); OUT["prepare"] = info; log("prepared", json.dumps(info, default=str))
    C = PW.CORE; R = C.R; N = names()
    yield sleep(1.0); win, area, region, space = WS.win_area(); WS.select_category(); log("tool", bpy.context.workspace.tools.from_space_view3d_mode('POSE', create=False).idname)
    OUT["window"] = dict(area_px=(area.width, area.height), regions={r.type: (r.width, r.height) for r in area.regions}, tool=bpy.context.workspace.tools.from_space_view3d_mode('POSE', create=False).idname,
                         ui_region=[(r.x, r.y, r.width, r.height) for r in area.regions if r.type == 'UI'], keys=PW.KEYS)
    area.tag_redraw(); yield sleep(0.5)
    if os.environ.get("W5_NOSHOT") is None: screenshot("%s_00_ready.png" % KIND)
    base = state(); T = OUT.setdefault("scenarios", {})
    def want(n): return ONLY is None or n in ONLY
    yield from hover(N["hips"]); OUT["hover_works"] = (C.hover == N["hips"]); area.tag_redraw()
    def fresh():
        yield from reset_pose(); yield from key('C')
    # ---- 1 hold the hips, pull an arm
    if want("s1"):
        yield from fresh(); b = state()
        yield from place(N["hips"], 'P'); pins_after_place = sorted(C.pins); toggle_moved = cmp(b, state())
        r = yield from drag(N["hand_R"], [("up", 0.35), ("right", 0.15)], shot="%s_s1_middrag.png" % KIND, label="s1 pull right hand, hips pinned")
        T["s1"] = dict(pins=pins_after_place, toggle_moved=toggle_moved, hips_pin_drift_mm=drift("hips", N), drag=RES[-1])
        screenshot("%s_s1_after.png" % KIND)
    # ---- 2 also pin the head: the back arches
    if want("s2"):
        yield from fresh()
        yield from place(N["hips"], 'P'); yield from place(N["head"], 'P')
        yield from drag(N["hand_R"], [("up", 0.35), ("right", 0.10)], shot="%s_s2_middrag.png" % KIND, label="s2 pull right hand, hips and head pinned")
        T["s2"] = dict(pins=sorted(C.pins), hips_drift_mm=drift("hips", N), head_drift_mm=drift("head", N), drag=RES[-1]); screenshot("%s_s2_after.png" % KIND)
    # ---- 3 four anchors, shift the weight
    if want("s3"):
        yield from fresh()
        for jn in ("hand_L", "hand_R", "foot_L", "foot_R"): yield from place(N[jn], 'P')
        yield from drag(N["hips"], [("left", 0.12), ("down", 0.08)], shot="%s_s3_middrag.png" % KIND, label="s3 hips toward left, four anchors")
        yield from drag(N["hips"], [("right", 0.24)], shot="%s_s3_middrag2.png" % KIND, label="s3 hips toward right, four anchors")
        T["s3"] = dict(pins=sorted(C.pins), drift_mm={jn: drift(jn, N) for jn in ("hand_L", "hand_R", "foot_L", "foot_R")}, drags=RES[-2:])
    # ---- 4 pin the ball of a foot and lift the hips
    if want("s4"):
        yield from fresh(); h0 = state(); ti = R.S.idx[N["toe_R"]]; fi = R.S.idx[N["foot_R"]]
        yield from place(N["toe_R"], 'P')
        yield from drag(N["hips"], [("up", 0.15), ("fwd", 0.05)], shot="%s_s4_middrag.png" % KIND, label="s4 hips lifted, ball of right foot pinned")
        s_ = state(); T["s4"] = dict(pins=sorted(C.pins), toe_drift_mm=drift("toe_R", N), ankle_moved_mm=float(np.linalg.norm(h0["P"][fi] - s_["P"][fi]) * 1e3), drag=RES[-1]); screenshot("%s_s4_after.png" % KIND)
    # ---- 5 pin both ankles and the head, sweep the hips; compare: nothing / lock the neck (U) / LOCK stop + LOCK rotation (L, J) / PIN rotation on the head (O)
    if want("s5"):
        out5 = {}
        for variant in ("nolock", "neck_lock_joint_U", "neck_lock_stop_L_plus_J", "head_pin_rotation_O"):
            yield from fresh()
            yield from place(N["foot_L"], 'P'); yield from place(N["foot_R"], 'P'); yield from place(N["head"], 'P')
            if variant == "neck_lock_joint_U": yield from place(N["neck"], 'U')
            if variant == "neck_lock_stop_L_plus_J": yield from place(N["neck"], 'L'); yield from place(N["neck"], 'J')
            if variant == "head_pin_rotation_O": yield from place(N["head"], 'O')
            h0 = state(); hi = R.S.idx[N["head"]]; ni = R.S.idx[N["neck"]]; ci = R.S.idx[N["chest"]]; hp = R.S.idx[N["hips"]]
            yield from drag(N["hips"], [("left", 0.20), ("down", 0.05)], shot="%s_s5_middrag_%s.png" % (KIND, variant), label="s5 hips swept, " + variant); s_ = state()
            out5[variant] = dict(head_turn_in_room_deg=float(pp.rot_angle_deg(h0["D"][hi], s_["D"][hi])), neck_vs_chest_turn_deg=float(pp.rot_angle_deg(h0["D"][ci].T @ h0["D"][ni], s_["D"][ci].T @ s_["D"][ni])),
                                 head_vs_neck_turn_deg=float(pp.rot_angle_deg(h0["D"][ni].T @ h0["D"][hi], s_["D"][ni].T @ s_["D"][hi])), chest_turn_deg=float(pp.rot_angle_deg(h0["D"][ci], s_["D"][ci])),
                                 head_moved_mm=float(np.linalg.norm(h0["P"][hi] - s_["P"][hi]) * 1e3), hips_moved_mm=float(np.linalg.norm(h0["P"][hp] - s_["P"][hp]) * 1e3), drag=RES[-1])
        T["s5"] = out5
    # ---- 6 pin a shoulder (upper arm joint) and sweep the arm, then pin the elbow and place the hand
    if want("s6"):
        yield from fresh(); ui = R.S.idx[N["uarm_R"]]; ei = R.S.idx[N["elbow_R"]]
        yield from place(N["uarm_R"], 'P')
        yield from drag(N["hand_R"], [("up", 0.30), ("right", 0.25)], shot="%s_s6_middrag_a.png" % KIND, label="s6 sweep the arm, shoulder pinned"); d1 = drift("uarm_R", N)
        yield from drag(N["hand_R"], [("fwd", 0.30), ("down", 0.15)], shot="%s_s6_middrag_b.png" % KIND, label="s6 sweep the arm forward, shoulder pinned"); d2 = drift("uarm_R", N)
        yield from key('X', N["uarm_R"]); yield from place(N["elbow_R"], 'P')
        yield from drag(N["hand_R"], [("up", 0.12), ("left", 0.12)], shot="%s_s6_middrag_c.png" % KIND, label="s6 place the hand, elbow pinned")
        T["s6"] = dict(pins=sorted(C.pins), shoulder_drift_mm_after_sweeps=[d1, d2], elbow_drift_mm=drift("elbow_R", N), drags=RES[-3:])
    # ---- 7 switches while the button is held (the pinned joint's jump in the frame of the toggle, and its slip afterwards)
    if want("s7"):
        out7 = {}
        for nm, kk, jn in (("control_no_switch_Q", 'Q', "hips"), ("hips_P", 'P', "hips"), ("foot_L_P", 'P', "foot_L"), ("neck_U", 'U', "neck"), ("hips_O", 'O', "hips"), ("chest_L", 'L', "chest"), ("head_P", 'P', "head")):
            yield from fresh()
            yield from drag(N["hand_R"], [("up", 0.35), ("right", 0.15)], n=16, mid={8: (kk, N[jn])}, shot="%s_s7_middrag_%s.png" % (KIND, nm), shot_at=12, label="s7 pull hand, key %s over %s while holding" % (kk, jn))
            out7[nm] = RES[-1]["mid"]
        T["s7"] = out7
    # ---- 8 out 400 mm and back to the start pixel before the release
    if want("s8"):
        out8 = {}
        for nm, setup in (("free", []), ("hips_pinned", [("hips", 'P')]), ("hips_head_pinned", [("hips", 'P'), ("head", 'P')])):
            yield from fresh()
            for jn, kk in setup: yield from place(N[jn], kk)
            r = yield from drag(N["hand_R"], [("up", 0.28), ("right", 0.28)], n=14, back=True, shot="%s_s8_middrag_%s.png" % (KIND, nm) if nm == "hips_pinned" else None, label="s8 out 400 mm and back, " + nm)
            out8[nm] = dict(out_and_back_error_mm=r["out_and_back_error_mm"], far_point_moved_mm=r["at_far_point_moved_mm"], rounds_max=r["rounds_max"], step_median_ms=r["step_median_ms"])
        T["s8"] = out8
    # ---- 9 Esc cancel, Ctrl+Z once and twice
    if want("s9"):
        yield from fresh(); yield from place(N["hips"], 'P'); yield from place(N["foot_L"], 'P')
        s_start = state()
        yield from drag(N["hand_R"], [("up", 0.3), ("right", 0.1)], label="s9 drag 1"); s1 = state()
        yield from drag(N["hand_L"], [("up", 0.25), ("left", 0.1)], label="s9 drag 2"); s2 = state()
        yield from drag(N["hand_R"], [("down", 0.4), ("fwd", 0.2)], shot="%s_s9_middrag_esc.png" % KIND, label="s9 drag 3 cancelled with Esc", esc=True); s_esc = state()
        yield from key('Z', None, ctrl=True); yield sleep(0.6); s_u1 = state()
        yield from key('Z', None, ctrl=True); yield sleep(0.6); s_u2 = state(); screenshot("%s_s9_after_undo2.png" % KIND)
        yield from drag(N["hand_R"], [("up", 0.1)], label="s9 drag after undo"); P9 = rigP()[0]
        T["s9"] = dict(esc_restores=cmp(s2, s_esc), one_undo_returns_to_before_drag2=cmp(s1, s_u1), two_undos_return_to_before_drag1=cmp(s_start, s_u2), pins_after_undo=sorted(C.pins),
                       hips_pin_drift_after_undo_and_drag_mm=drift("hips", N), foot_L_pin_drift_mm=drift("foot_L", N))
    # ---- 10 all markers on screen, the legend with LOCK joint
    if want("s10"):
        yield from fresh()
        yield from place(N["hips"], 'P'); yield from place(N["hips"], 'O'); yield from place(N["neck"], 'U'); yield from place(N["head"], 'P'); yield from place(N["head"], 'J')
        yield from place(N["hand_R"], 'P'); yield from place(N["elbow_R"], 'O'); yield from place(N["chest"], 'L'); yield from place(N["foot_L"], 'P'); yield from place(N["foot_L"], 'O')
        yield from hover(N["hips"]); yield sleep(0.3); screenshot("%s_s10_markers.png" % KIND)
        T["s10"] = dict(pins={k: {a: (v[a] is not None if a in ("loc", "rot") else bool(v[a])) for a in v} for k, v in C.pins.items()})
        yield from key('C')
    # ---- 11 auto key on: keys are made, one Ctrl+Z takes drag and keys away; auto key off writes nothing
    if want("s11"):
        yield from fresh(); ts = bpy.context.scene.tool_settings; k0 = R.count_keys()
        yield from drag(N["hand_R"], [("up", 0.2)], label="s11 drag with auto key off"); k_off = R.count_keys(); ts.use_keyframe_insert_auto = True
        before_ak = state()
        yield from drag(N["hand_R"], [("up", 0.25)], label="s11 drag with auto key on"); k1 = R.count_keys(); ts.use_keyframe_insert_auto = False
        yield from key('Z', None, ctrl=True); yield sleep(0.6); k2 = R.count_keys()
        T["s11"] = dict(keys_before=k0, keys_after_drag_autokey_off=k_off, keys_after_drag_autokey_on=k1, keys_after_ctrl_z=k2, pose_after_undo_vs_before=cmp(before_ak, state()))
        R.rebind(); R.clear_animation(); yield from reset_pose()
    # ---- 12 Reset pose to start through a click on the sidebar button (the pixel comes from RESET_CLICK, found in the ready screenshot)
    if want("s12"):
        yield from fresh(); yield from place(N["hips"], 'P')
        yield from drag(N["hand_R"], [("up", 0.3), ("right", 0.2)], label="s12 drag before reset"); s_moved = state(); n_undo0 = len(bpy.context.window_manager.operators)
        ui = [r for r in area.regions if r.type == 'UI'][0]; cx, cy = RESET_CLICK(ui)
        send('MOUSEMOVE', 'NOTHING', cx, cy); yield sleep(0.3); send('LEFTMOUSE', 'PRESS', cx, cy); yield sleep(0.05); send('LEFTMOUSE', 'RELEASE', cx, cy); yield sleep(0.6); s_reset = state(); screenshot("%s_s12_after_reset_click.png" % KIND)
        last_op = bpy.context.window_manager.operators[-1].bl_idname if len(bpy.context.window_manager.operators) else None
        yield from key('Z', None, ctrl=True); yield sleep(0.6); s_undo_reset = state()
        T["s12"] = dict(click_at=(cx, cy), reset_vs_start=cmp(base, s_reset), moved_vs_start=cmp(base, s_moved), last_operator=last_op, ctrl_z_after_reset_returns_to_moved=cmp(s_moved, s_undo_reset), msg=C.msg)
    # ---- coalescing: a burst of mouse moves
    if want("s13"):
        yield from fresh()
        r = yield from drag(N["hand_R"], [("up", 0.3), ("right", 0.1)], n=20, burst=True, label="burst: 80 mouse moves sent at once, nothing pinned (reachable target)")
        T["burst"] = dict(mouse_moves=r["events"], solved=r["solved"], final_miss_mm=r["miss_mm"], worst_step_ms=r["step_worst_ms"]); yield from fresh()
    # ---- 14 M52: a 600 mm flick in ONE mouse event, then stillness: the pose after every step / settle call
    if want("s14"):
        out14 = {}
        for nm, setup in (("free", []), ("hips_pinned", [("hips", 'P')])):
            yield from fresh()
            for jn, kk in setup: yield from place(N[jn], kk)
            out14[nm] = yield from flick(N["hand_R"], 0.42, 0.42, label="s14 flick 600 mm, " + nm, shot="%s_s14_settling_%s.png" % (KIND, nm), shot_after=2)
        T["s14"] = out14
    # ---- 15 M52: erratic drag of 300 moves (a random walk of the mouse)
    if want("s15"):
        out15 = {}
        for nm, jn, setup in (("hand_R free", "hand_R", []), ("hand_R hips pinned", "hand_R", [("hips", 'P')]), ("hips feet pinned", "hips", [("foot_L", 'P'), ("foot_R", 'P')])):
            yield from fresh()
            for jn2, kk in setup: yield from place(N[jn2], kk)
            out15[nm] = yield from erratic(N[jn], n=300, label="s15 erratic 300 moves, " + nm)
        T["s15"] = out15
    # ---- 16 M52: Esc while the drag is still settling (flick), exact restore
    if want("s16"):
        out16 = {}
        for nm, setup in (("free", []), ("hips_pinned_foot_pinned", [("hips", 'P'), ("foot_L", 'P')])):
            yield from fresh()
            for jn2, kk in setup: yield from place(N[jn2], kk)
            out16[nm] = yield from flick(N["hand_R"], 0.42, 0.42, label="s16 Esc while settling, " + nm, esc_after=2)
        T["s16"] = out16
    # ---- 17 M52: release in the middle of a flick (still pending), then Ctrl+Z
    if want("s17"):
        yield from key('C'); cx, cy = 1045, 850 - 582; send('MOUSEMOVE', 'NOTHING', cx, cy); yield sleep(0.3); send('LEFTMOUSE', 'PRESS', cx, cy); yield sleep(0.05); send('LEFTMOUSE', 'RELEASE', cx, cy); yield sleep(0.6)
        s0_ = state()       # the reset goes through the real sidebar button: its undo step holds the reset state (s18). The test's own python call of the operator (fresh()) leaves a step with the state before the reset, which would make Ctrl+Z look wrong
        r17 = yield from flick(N["hand_R"], 0.42, 0.42, label="s17 release while pending", release_after=1)
        yield from key('Z', None, ctrl=True); yield sleep(0.6); T["s17"] = dict(flick=r17, ctrl_z_returns_to_start=cmp(s0_, state()))
    # ---- 19 M52: a rig that cannot follow the solver: a COPY_ROTATION constraint on the dragged hand control overrides what the kit writes -> unfollowed after the release (red line in the overlay)
    if want("s19"):
        yield from fresh(); ob = R.ob; pb = ob.pose.bones[N["hand_R"]]; cn = pb.constraints.new('COPY_ROTATION'); cn.target = ob; cn.subtarget = N["head"]; R.rebind(); bpy.context.view_layer.update()
        r19 = yield from drag(N["hand_R"], [("up", 0.30), ("right", 0.15)], label="s19 drag a hand whose rotation is overridden by a constraint", shot="%s_s19_unfollowed_after.png" % KIND)
        yield sleep(0.3); area.tag_redraw(); yield sleep(0.4); screenshot("%s_s19_unfollowed_after.png" % KIND)
        T["s19"] = dict(unfollowed=r19["unfollowed"], overlay_error=getattr(C, "_draw_err", None))
        R.rebind(); ob.pose.bones[N["hand_R"]].constraints.remove(ob.pose.bones[N["hand_R"]].constraints[0]); yield from reset_pose()
    # ---- 18 M52 diagnosis: drag A, Reset pose (operator), drag D, Ctrl+Z: where does the pose go?
    if want("s18"):
        yield from fresh(); s_init = state()
        yield from drag(N["hand_R"], [("up", 0.3), ("right", 0.1)], label="s18 drag A"); sA = state()
        cx, cy = 1045, 850 - 582; send('MOUSEMOVE', 'NOTHING', cx, cy); yield sleep(0.3); send('LEFTMOUSE', 'PRESS', cx, cy); yield sleep(0.05); send('LEFTMOUSE', 'RELEASE', cx, cy); yield sleep(0.6)   # the real button (no pin in the list: 582 px from the top)
        sR = state(); yield sleep(0.2)
        yield from drag(N["hand_R"], [("up", 0.1)], label="s18 drag D"); sD = state()
        yield from key('Z', None, ctrl=True); yield sleep(0.6); sU1 = state()
        yield from key('Z', None, ctrl=True); yield sleep(0.6); sU2 = state()
        T["s18"] = dict(R_vs_init=cmp(s_init, sR), A_vs_init=cmp(s_init, sA), D_vs_R=cmp(sR, sD), U1_vs_R=cmp(sR, sU1), U1_vs_A=cmp(sA, sU1), U2_vs_A=cmp(sA, sU2), U2_vs_R=cmp(sR, sU2), U2_vs_init=cmp(s_init, sU2))
    allt = [t for r in RES for t in r["_times"]]; allr = [r_ for r in RES for r_ in (r.get("rounds_all") or [])]
    allst = [t for r in RES for t in r.get("_stimes", [])]
    OUT["settle_ms"] = dict(median=float(np.median(allst)) if allst else None, p95=float(np.percentile(allst, 95)) if allst else None, worst=float(max(allst)) if allst else None, n=len(allst))  # M52
    OUT["step_ms"] = dict(median=float(np.median(allt)) if allt else None, p95=float(np.percentile(allt, 95)) if allt else None, worst=float(max(allt)) if allt else None, n=len(allt))
    OUT["autokey_off_keys"] = R.count_keys(); OUT["drags"] = [{k: v for k, v in r.items() if k != "_times"} for r in RES]
    screenshot("%s_99_end.png" % KIND)
    log("script finished")

GEN = script(); ST = dict(until=None, deadline=0.0, wake=0.0, done=False)
def finish():
    try: pp.dumpj(os.path.join(RESDIR, "win_%s%s.json" % (KIND, ("_" + "-".join(ONLY)) if ONLY else "")), OUT)
    except Exception as e: log("dump failed", repr(e))
    bpy.ops.wm.quit_blender()

def tick():
    if ST["done"]: return None
    now = perf()
    try:
        if ST["until"] is not None:
            if ST["until"](): ST["until"] = None
            elif now > ST["deadline"]: OUT.setdefault("timeouts", 0); OUT["timeouts"] += 1; ST["until"] = None
            else: return 0.01
        elif now < ST["wake"]: return 0.002
        req = next(GEN)
        if isinstance(req, tuple):
            if req[0] == "until": ST["until"] = req[1]; ST["deadline"] = perf() + req[2]
            elif req[0] == "sleep": ST["wake"] = perf() + req[1]
        return 0.0
    except StopIteration:
        ST["done"] = True; finish(); return None
    except Exception:
        log("ERROR", traceback.format_exc()); OUT["error"] = traceback.format_exc(); ST["done"] = True; finish(); return None

def watchdog():
    log("watchdog quit"); OUT["watchdog"] = True
    try: pp.dumpj(os.path.join(RESDIR, "win_%s%s.json" % (KIND, ("_" + "-".join(ONLY)) if ONLY else "")), OUT)
    except Exception: pass
    bpy.ops.wm.quit_blender(); return None

bpy.app.timers.register(tick, first_interval=2.0, persistent=True)
bpy.app.timers.register(watchdog, first_interval=500.0, persistent=True)
