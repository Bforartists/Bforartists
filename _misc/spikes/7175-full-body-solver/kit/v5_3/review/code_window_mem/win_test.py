"""W5 / M51 / M52 / M53 NEW FILE. Automated window run (M53: kit v5.3 window edition; new scenarios s20 T09 and s21 T12 (the two stall tasks of the independent review on hand-like mouse paths, lag in ms and mm), s22 carry modes, s23 pin switched off / rotation pin switched on while holding, s24 old solver, s25 release stopped early; flick() also waits for polish. M52: v5.2 window edition, scenarios s1..s13 as in v5.1 plus s14 flick tick by tick, s15 erratic 300 moves, s16 Esc while settling, s17 Esc on the settled flick and release of a flick) of the Puppet Pose tool with simulated events (own Bforartists window, started by launch_test_window.ps1 with --enable-event-simulate).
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
    return (1045, 850 - 667)         # M53: 40 px lower than in v5.2 (the carry row has a label line and a row of three buttons, the release cap row is new). M52: the two tuning rows added 40 px: with one pin in the list the button is at 622 px from the top of the window         # window pixel read from the screenshot of the ready window with one pin in the list (the button moves down 40 px with each pin or lock entry)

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
             substeps_per_step_median=float(np.median(ld.sub_counts)) if ld and ld.sub_counts else None, polish_calls=len(ld.polish_times) if ld else None, unfollowed=(ld.result.get("unfollowed") if (ld and getattr(ld, "result", None)) else None)); r["_times"] = times; r["_stimes"] = stimes  # M52
    RES.append(r); return r

def flick(jn, right, up, label="", shot=None, shot_after=None, esc_after=None, release_after=None, cap_s=4.0, shot_release=None):
    """M52: press on joint jn, send ONE mouse move that is far away (right / up in metres in the view plane), then nothing. Samples the rig after every step() / settle() call (the window timer does the settle calls):
    distance of the dragged joint to the target, largest joint jump since the previous sample, call time, wall time. esc_after=k: Esc after k settle ticks while still pending (exact restore is checked);
    release_after=k: release after k settle ticks while still pending; otherwise waits until settled, then releases."""
    import puppet_window as PW
    C = PW.CORE; R = C.R; j0 = jpos(jn); jj = R.S.idx[jn]; p0 = to_window(j0); before = state(); Pprev = rigP()[0]
    tgt_nominal = j0 + vec("right", right) + vec("up", up); p1 = to_window(tgt_nominal)
    send('MOUSEMOVE', 'NOTHING', *p0); yield sleep(0.1); send('LEFTMOUSE', 'PRESS', *p0); yield until(lambda: C.drag is not None, 2.0)
    d = C.drag; samples = []; shot_done = False; esc_pending = None
    if d is None: RES.append(dict(label=label, started=False, _times=[])); return dict(started=False)
    key_ = lambda: (d.n_moves, len(d.calls))  # M53: every solving call (step, settle, polish)
    last = key_(); t0 = perf(); send('MOUSEMOVE', 'NOTHING', *p1)
    while perf() - t0 < cap_s:
        yield sleep(0.004)
        if key_() != last:
            first = len(samples) == 0; last = key_()
            Pn = rigP()[0]; tg = np.asarray(d.target_draw) if d.target_draw is not None else None
            jump = float(np.linalg.norm(Pn - Pprev, axis=1).max() * 1e3); Pprev = Pn
            c_ = d.calls[-1]; kind = "step" if first else c_[0]; ms = d.times[-1] if first else (c_[2] - c_[1]) * 1e3  # M53
            samples.append(dict(kind=kind, t_ms=round((perf() - t0) * 1e3), call_ms=round(ms, 1), dist_mm=None if tg is None else round(float(np.linalg.norm(Pn[jj] - tg) * 1e3), 1), max_joint_jump_mm=round(jump, 1), pending=bool(d.pending)))
            nset = len(d.settle_times)  # M53: settle calls only (polish calls are listed as kind "polish")
            if shot and not shot_done and shot_after is not None and nset >= shot_after and d.pending: screenshot(shot); shot_done = True
            if esc_after is not None and nset >= esc_after: esc_pending = bool(d.pending); break
            if release_after is not None and nset >= release_after: esc_pending = bool(d.pending); break
        if not d.pending and d.is_tight and samples and perf() - t0 > 0.1 and key_() == last: break  # M53: until pending is False and the pose is tight (polished)
    yield sleep(0.1)
    if shot and not shot_done: screenshot(shot)
    settled_pose = rigP()[0]; tg = np.asarray(d.target_draw) if d.target_draw is not None else None
    final_miss = None if tg is None else float(np.linalg.norm(settled_pose[jj] - tg) * 1e3)
    if esc_after is not None:
        send('ESC', 'PRESS', *p1); send('ESC', 'RELEASE', *p1)
    else: send('LEFTMOUSE', 'RELEASE', *p1)
    ts = perf(); yield until(lambda: C.drag is None, 8.0); rel_ms = (perf() - ts) * 1e3; yield sleep(0.3)
    if shot_release: win_ = WS.win_area()[1]; win_.tag_redraw(); yield sleep(0.3); screenshot(shot_release)   # M53: after the release, with the overlay message visible
    ld = C.last_drag; times = list(ld.times); stimes = list(ld.settle_times)
    r = dict(label=label, started=True, n_moves=len(times), events=C.events, solved=C.solved, step_median_ms=float(np.median(times)), step_p95_ms=float(np.percentile(times, 95)), step_worst_ms=float(max(times)),
             settle_calls=len(stimes), settle_median_ms=float(np.median(stimes)) if stimes else None, settle_worst_ms=float(max(stimes)) if stimes else None, rounds_median=float(np.median(ld.rounds)), rounds_max=int(max(ld.rounds)),
             pending_when_esc_or_release=esc_pending, final_miss_mm=final_miss, release_wall_ms=rel_ms, cancelled=esc_after is not None, result=None if esc_after is not None else ld.result, mid=[], out_and_back_error_mm=None, at_far_point_moved_mm=None,
             unfollowed=None if esc_after is not None else ld.result.get("unfollowed"))
    r["_times"] = times; r["_stimes"] = stimes
    r["samples"] = samples; r["polish_calls"] = len([s for s in samples if s["kind"] == "polish"]); r["release_info"] = None if esc_after is not None else ld.result.get("release")
    dd_ = [s_["dist_mm"] for s_ in samples if s_["dist_mm"] is not None]; r["pending_false_ms"] = next((s_["t_ms"] for s_ in samples if not s_["pending"]), None)   # M53: time until the pose is no longer pending (the pose has arrived at the loose tolerance)
    r["arrived_ms"] = next((s_["t_ms"] for s_ in samples if s_["dist_mm"] is not None and final_miss is not None and s_["dist_mm"] <= final_miss + 2.0), None)   # M53: time until the dragged joint is within 2 mm of where it ends up at rest
    r["n_ticks"] = len([s for s in samples if s["kind"] == "settle"]); r["worst_tick_ms_call"] = max([s["call_ms"] for s in samples if s["kind"] == "settle"], default=None)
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
             substeps_max=int(max(ld.sub_counts)), polish_calls=len(ld.polish_times), pops=pops, worst_jump_mm=worst, result=ld.result, mid=[], out_and_back_error_mm=None, at_far_point_moved_mm=None, unfollowed=ld.result.get("unfollowed"))
    r["_times"] = times; r["_stimes"] = stimes; RES.append(r); return r


# ---- M53: hand-like mouse paths in world space (min-jerk, 8-15 mm per event at the peak, 1-2 mm wobble, overshoot of 5-12 % corrected after a 120 ms pause, optionally one 60-150 mm jump in one event) ---------------------------------------
MMS = 0.001    # scene units (metres) per mm
def unit(v): v = np.asarray(v, float); return v / max(float(np.linalg.norm(v)), 1e-12)
def minjerk(n): t = np.linspace(0, 1, n + 1)[1:]; return 10 * t ** 3 - 15 * t ** 4 + 6 * t ** 5
def perp_basis(d, up):
    d = unit(d); a = up if abs(d @ up) < 0.9 else np.array([1.0, 0, 0]); e1 = unit(np.cross(d, a)); return e1, np.cross(d, e1)
def segment(a, b, rng, vpk, noise_mm, up):
    a = np.asarray(a, float); b = np.asarray(b, float); D = float(np.linalg.norm(b - a)) / MMS
    if D < 1e-6: return []
    n = max(2, int(math.ceil(1.875 * D / vpk))); sv = minjerk(n); e1, e2 = perp_basis(b - a, up); rng_w = np.cumsum(rng.normal(size=(n, 2)), 0); rng_w -= np.linspace(0, 1, n)[:, None] * rng_w[-1]; rng_w /= max(np.abs(rng_w).max(), 1e-9)
    pts = a[None, :] * (1 - sv)[:, None] + b[None, :] * sv[:, None]; env = np.sin(np.pi * sv)[:, None]; pts = pts + env * noise_mm * MMS * (rng_w[:, :1] * e1 + rng_w[:, 1:] * e2)
    pts[-1] = b; return [p_.copy() for p_ in pts]
def hand_events(a, waypoints, rng, up, jump=False, overshoot=True, hold_ms=300):
    ev = []; cur = np.asarray(a, float)
    for wi, b in enumerate(waypoints):
        b = np.asarray(b, float); D = float(np.linalg.norm(b - cur)) / MMS; last = wi == len(waypoints) - 1; vpk = rng.uniform(8.0, 15.0)
        if D < 1.0: continue
        dirv = unit(b - cur)
        if last and overshoot:
            o = float(np.clip(rng.uniform(0.05, 0.12) * D, 6.0, 40.0)); e1, e2 = perp_basis(dirv, up); bo = b + (o * dirv + 0.3 * o * (rng.uniform(-1, 1) * e1 + rng.uniform(-1, 1) * e2)) * MMS
            ev += [("mv", p_, "main") for p_ in segment(cur, bo, rng, vpk, rng.uniform(0.8, 2.0), up)] + [("pause", 120)]
            ev += [("mv", p_, "correct") for p_ in segment(bo, b, rng, rng.uniform(2.0, 4.0), 0.3, up)] + [("mv", b.copy(), "correct")] + [("pause", hold_ms)]
        else: ev += [("mv", p_, "main") for p_ in segment(cur, b, rng, vpk, rng.uniform(0.8, 2.0), up)]
        cur = b
    if jump:
        idx = [k for k, e in enumerate(ev) if e[0] == "mv" and e[2] == "main"]
        if len(idx) > 12:
            k0 = idx[int(rng.uniform(0.15, 0.6) * len(idx))]; Jd = rng.uniform(60.0, 150.0); p0_ = ev[k0][1]; k1 = k0 + 1
            while k1 < len(ev) and ev[k1][0] == "mv" and ev[k1][2] == "main" and float(np.linalg.norm(ev[k1][1] - p0_)) / MMS < Jd: k1 += 1
            if k1 < len(ev) and ev[k1][0] == "mv" and ev[k1][2] == "main" and k1 - k0 > 1: ev = ev[:k0 + 1] + [("mv", ev[k1][1], "jump")] + ev[k1 + 1:]
    return ev

def view_normal():
    sp = WS.win_area()[3]; return np.array(sp.region_3d.view_rotation @ Vector((0, 0, -1)))

def to_plane(p, p0, n): p = np.asarray(p, float); return p - n * float((p - p0) @ n)

def pct(a, q): return float(np.percentile(a, q)) if len(a) else None

def hand_drag(jn, make_waypoints, label, seed=1, jump=False, dt=0.016, shot=None, shot_frac=None, overshoot=True, release=True, mid=None):  # shot_frac None: the screenshot is taken at rest, before the release (a screenshot in the middle of the path would block the loop for a moment and spoil the timing)
    """M53: press on joint jn, move the mouse along a hand-like path (events at dt, intended times: a late event is sent at once, as a real mouse would queue it), rest, release. make_waypoints(j0, n) gives the waypoints (scene units, in the drag plane).
    Lag per event k = time from its INTENDED send time (and from the actual send) until the first solving call that is not pending and solved event k or a newer one (the pose shown then reflects a solve of that target or a newer one); events still unresolved at the
    release are censored (counted, lag taken to the release). mm: distance of the dragged joint from the mouse target after every call (own target of a step; the newest mouse position for any call)."""
    import puppet_window as PW, bisect
    C = PW.CORE; R = C.R; jj = R.S.idx[jn]; j0 = jpos(jn); p0px = to_window(j0); n = view_normal(); rng = np.random.RandomState(seed)
    wps = make_waypoints(j0, n); ev = hand_events(j0, [to_plane(w, j0, n) for w in wps], rng, np.array(R.up, float), jump=jump, overshoot=overshoot)
    win, area, region, space = WS.win_area(); rv3d = space.region_3d; plane_no = Vector(n)
    def ray(px):
        from bpy_extras import view3d_utils as v3
        o = v3.region_2d_to_origin_3d(region, rv3d, (px[0] - region.x, px[1] - region.y)); vv = v3.region_2d_to_vector_3d(region, rv3d, (px[0] - region.x, px[1] - region.y))
        from mathutils import geometry as g; return np.array(g.intersect_line_plane(o, o + vv * 1000.0, Vector(j0), plane_no))
    base_ray = ray(p0px)
    send('MOUSEMOVE', 'NOTHING', *p0px); yield sleep(0.1); send('LEFTMOUSE', 'PRESS', *p0px); yield until(lambda: C.drag is not None, 2.0)
    d = C.drag
    if d is None: RES.append(dict(label=label, started=False, _times=[])); return None
    t_press = perf(); t_int = t_press + dt; sends = []; mid_done = set(); shot_done = (shot is None) or (shot_frac is None); nmv = sum(1 for e in ev if e[0] == "mv"); lastpx = p0px
    for e in ev:
        if e[0] == "pause": t_int += e[1] / 1000.0; continue
        while perf() < t_int: yield sleep(0.001)
        px = to_window(e[1]); lastpx = px; send('MOUSEMOVE', 'NOTHING', *px)
        sends.append(dict(t_int=t_int, t_send=perf(), px=px, kind=e[2], tgt=j0 + (ray(px) - base_ray))); t_int += dt
        if mid and len(sends) in mid and len(sends) not in mid_done: mid_done.add(len(sends)); yield from mid[len(sends)]()
        if not shot_done and len(sends) >= int(nmv * shot_frac): yield sleep(0.05); screenshot(shot); shot_done = True
    yield sleep(0.45)                          # rest: settle and polish ticks run
    d_pending_at_rest = bool(d.pending); tight_at_rest = bool(d.is_tight); P_rest = rigP()[0][jj].copy()
    t_rel = perf(); miss_rest = float(np.linalg.norm(P_rest - sends[-1]["tgt"]) * 1e3)
    if shot and shot_frac is None or (shot and not shot_done): screenshot(shot); shot_done = True
    if release: send('LEFTMOUSE', 'RELEASE', *lastpx); yield until(lambda: C.drag is None, 8.0); yield sleep(0.3)
    ld = C.last_drag if release else d; calls = list(ld.calls); nev = len(sends)
    ts_end = np.array([c[2] for c in calls]); lags_i = []; lags_s = []; cens = 0
    for k, sd in enumerate(sends, 1):
        c_ = next((c for c in calls if c[4] >= k and not c[3] and c[2] >= sd["t_send"]), None)
        if c_ is None: cens += 1; te = t_rel
        else: te = c_[2]
        lags_i.append((te - sd["t_int"]) * 1e3); lags_s.append((te - sd["t_send"]) * 1e3)
    mm_own = [float(np.linalg.norm(c[6] - c[5]) * 1e3) for c in calls if c[0] == "step" and c[5] is not None]
    t_sends = [sd["t_send"] for sd in sends]; mm_mouse = []
    for c in calls:
        i = bisect.bisect_right(t_sends, c[2]) - 1
        if i >= 0: mm_mouse.append(float(np.linalg.norm(c[6] - sends[i]["tgt"]) * 1e3))
    # secondary measure "path lag": for every call, the newest mouse position (sent before the call ended) that is as near to the shown joint as the nearest one (+1.5 mm); lag = call end - send time of that position: how far back along the path the shown pose is
    Tg = np.array([sd["tgt"] for sd in sends]); path_lag = []
    for c in calls:
        i_new = bisect.bisect_right(t_sends, c[2])
        if i_new < 1: continue
        dd_ = np.linalg.norm(Tg[:i_new] - c[6][None, :], axis=1); ok_ = np.where(dd_ <= dd_.min() + 0.0015)[0]; path_lag.append((c[2] - t_sends[int(ok_.max())]) * 1e3)
    st = [c for c in calls if c[0] == "step"]; ts_ = list(ld.times); tse = list(ld.settle_times); tpo = list(ld.polish_times)
    r = dict(label=label, started=True, seed=seed, jump=jump, events_sent=nev, events_received=C.events, events_match=(C.events == nev), solved_steps=len(st), peak_mm_per_event=float(max([np.linalg.norm(sends[i]["tgt"] - sends[i - 1]["tgt"]) for i in range(1, nev)] or [0]) * 1e3),
             jump_events=[round(float(np.linalg.norm(sends[i]["tgt"] - sends[i - 1]["tgt"]) * 1e3), 1) for i in range(1, nev) if sends[i]["kind"] == "jump"],
             lag_ms_from_intended=dict(max=max(lags_i), p95=pct(lags_i, 95), median=pct(lags_i, 50)), lag_ms_from_actual_send=dict(max=max(lags_s), p95=pct(lags_s, 95), median=pct(lags_s, 50)), lag_censored_events=cens, path_lag_ms=dict(max=max(path_lag, default=None), p95=pct(path_lag, 95), median=pct(path_lag, 50)),
             worst_lag_event=dict(k=int(np.argmax(lags_i)) + 1, kind=sends[int(np.argmax(lags_i))]["kind"], lag_ms=float(max(lags_i))),
             mm_behind_own_target_after_step=dict(max=max(mm_own, default=None), p95=pct(mm_own, 95), median=pct(mm_own, 50)), mm_behind_newest_mouse_after_any_call=dict(max=max(mm_mouse, default=None), p95=pct(mm_mouse, 95), median=pct(mm_mouse, 50)),
             step_ms=dict(median=pct(ts_, 50), p95=pct(ts_, 95), worst=max(ts_, default=None), n=len(ts_)), settle_ms=dict(median=pct(tse, 50), p95=pct(tse, 95), worst=max(tse, default=None), n=len(tse)), polish_ms=dict(median=pct(tpo, 50), p95=pct(tpo, 95), worst=max(tpo, default=None), n=len(tpo)),
             pending_after_step_fraction=float(np.mean([c[3] for c in st])) if st else None, substeps_per_step_median=float(np.median(ld.sub_counts)) if ld.sub_counts else None, substeps_max=int(max(ld.sub_counts)) if ld.sub_counts else None,
             pending_at_rest=d_pending_at_rest, tight_at_rest=tight_at_rest, miss_at_rest_mm=miss_rest, release=(ld.result.get("release") if release and getattr(ld, "result", None) else None), unfollowed=(ld.result.get("unfollowed") if release and getattr(ld, "result", None) else None),
             lag_series_ms=[round(x) for x in lags_i], mm_series=[round(x, 1) for x in mm_own],
             calls_log=[(c[0][:2], round((c[1] - t_press) * 1e3), round((c[2] - c[1]) * 1e3, 1), int(c[3]), c[4]) for c in calls], sends_log=[(round((sd["t_send"] - t_press) * 1e3), round((sd["t_int"] - t_press) * 1e3), sd["kind"][:2]) for sd in sends])  # the call log (kind, start ms, duration ms, pending after, event index) and the send times, for diagnosis
    r["_times"] = ts_; r["_stimes"] = tse; RES.append(r); return r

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
                    foot_R="mixamorig:RightFoot", chest="mixamorig:Spine2", elbow_R="mixamorig:RightForeArm", toe_R="mixamorig:RightToeBase", uarm_R="mixamorig:RightArm",
                    tip_R="mixamorig:RightHand.tip", headtop="mixamorig:HeadTop_End.tip")  # M53: tip_R, headtop: the joints the review tasks T09 / T12 drag
    return dict(hips="hips", head="head", neck="neck", hand_R="hand_R", hand_L="hand_L", foot_L="foot_L", foot_R="foot_R", chest="spine3", elbow_R="farm_R", toe_R="toe_R", uarm_R="uarm_R", tip_R="hand_end_R", headtop="head_end")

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
        yield from key('C'); cx, cy = 1045, 850 - 622; send('MOUSEMOVE', 'NOTHING', cx, cy); yield sleep(0.3); send('LEFTMOUSE', 'PRESS', cx, cy); yield sleep(0.05); send('LEFTMOUSE', 'RELEASE', cx, cy); yield sleep(0.6)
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
        cx, cy = 1045, 850 - 622; send('MOUSEMOVE', 'NOTHING', cx, cy); yield sleep(0.3); send('LEFTMOUSE', 'PRESS', cx, cy); yield sleep(0.05); send('LEFTMOUSE', 'RELEASE', cx, cy); yield sleep(0.6)   # the real button (no pin in the list: 582 px from the top)
        sR = state(); yield sleep(0.2)
        yield from drag(N["hand_R"], [("up", 0.1)], label="s18 drag D"); sD = state()
        yield from key('Z', None, ctrl=True); yield sleep(0.6); sU1 = state()
        yield from key('Z', None, ctrl=True); yield sleep(0.6); sU2 = state()
        T["s18"] = dict(R_vs_init=cmp(s_init, sR), A_vs_init=cmp(s_init, sA), D_vs_R=cmp(sR, sD), U1_vs_R=cmp(sR, sU1), U1_vs_A=cmp(sA, sU1), U2_vs_A=cmp(sA, sU2), U2_vs_R=cmp(sR, sU2), U2_vs_init=cmp(s_init, sU2))
    # ---- 20 M53: review task T09 (plain rig): feet pinned (both), the elbow placed up (drag 1, hand-like path), then the elbow pinned and the HAND dragged around it (drag 2, hand-like path in the drag plane, radius 0.9 forearm, three waypoints as in the review)
    def feet_both():
        for jn_ in ("foot_L", "foot_R"): yield from place(N[jn_], 'P'); yield from place(N[jn_], 'O')
    if want("s20"):
        out20 = {}
        for variant, jump, seed in (("no jump", False, 11), ("with one 60-150 mm jump", True, 12)):
            yield from fresh(); yield from feet_both()
            tgt1 = vec("up", 0.15) + vec("fwd", 0.12) + vec("right", 0.05)
            r1 = yield from hand_drag(N["elbow_R"], lambda j0, n: [j0 + tgt1], "s20 T09 drag 1 elbow up, " + variant, seed=seed, jump=False, shot=None)
            yield from place(N["elbow_R"], 'P')
            def wp2(j0, n):
                Pn_ = rigP()[0]; e = Pn_[R.S.idx[N["elbow_R"]]]; fl = float(np.linalg.norm(j0 - e)); e_ = to_plane(e, j0, n); dl = float((e - j0) @ n); rho = math.sqrt(max((0.9 * fl) ** 2 - dl * dl, 0.0)); out = []
                for dv in (vec("fwd", 1) + 0.2 * vec("right", 1), vec("up", 1) + 0.3 * vec("right", 1), 0.4 * vec("fwd", 1) - vec("right", 1)):
                    u_ = to_plane(dv, np.zeros(3), n); out.append(e_ + rho * unit(u_))
                return out
            r2 = yield from hand_drag(N["tip_R"], wp2, "s20 T09 drag 2 hand around the pinned elbow, " + variant, seed=seed + 100, jump=jump, shot="%s_s20_T09_%s.png" % (KIND, "jump" if jump else "nojump"))
            screenshot("%s_s20_T09_%s_after.png" % (KIND, "jump" if jump else "nojump"))
            out20[variant] = dict(drag1=RES[-2], drag2=RES[-1], elbow_pin_drift_mm=drift("elbow_R", N))
        T["s20"] = out20
    # ---- 21 M53: review task T12: feet and hips pinned (both), head top dragged down and forward (route A), then also to the right (route B)
    if want("s21"):
        out21 = {}
        for variant, jump, seed, extra in (("route A no jump", False, 21, []), ("route A with jump", True, 22, []), ("route B no jump", False, 23, [("right", 0.08)])):
            yield from fresh(); yield from feet_both(); yield from place(N["hips"], 'P'); yield from place(N["hips"], 'O')
            dv = vec("fwd", 0.10) + vec("down", 0.12) + sum((vec(a, b) for a, b in extra), np.zeros(3))
            r = yield from hand_drag(N["headtop"], lambda j0, n: [j0 + dv], "s21 T12 head top down-forward, " + variant, seed=seed, jump=jump, shot="%s_s21_T12_%s.png" % (KIND, variant.replace(" ", "_")))
            out21[variant] = RES[-1]
        T["s21"] = out21
    # ---- 22 M53: the three carry modes: hips dragged sideways with the left hand pinned; free right hand height; one screenshot per mode, through the sidebar property (the row)
    if want("s22"):
        out22 = {}; wmp = bpy.context.window_manager.puppet_w5
        for mode in ("rigid", "hang", "room"):
            yield from fresh(); wmp.carry_mode = mode.upper() if False else mode; yield sleep(0.1)
            Pa = rigP()[0]; h0 = Pa[R.S.idx[N["hand_R"]]].copy(); hl0 = Pa[R.S.idx[N["hand_L"]]].copy(); yield from place(N["hand_L"], 'P')
            r = yield from drag(N["hips"], [("right", 0.30)], n=20, shot="%s_s22_carry_%s.png" % (KIND, mode), label="s22 hips 300 mm sideways, left hand pinned, carry " + mode)
            Pb = rigP()[0]; out22[mode] = dict(mode_in_solver=C.solver.carry_mode, mode_in_core=C.carry_mode, sidebar_value=wmp.carry_mode, free_hand_rise_mm=float((Pb[R.S.idx[N["hand_R"]]] - h0) @ np.array(R.up) * 1e3),
                                              free_hand_moved_mm=float(np.linalg.norm(Pb[R.S.idx[N["hand_R"]]] - h0) * 1e3), pinned_hand_drift_mm=float(np.linalg.norm(Pb[R.S.idx[N["hand_L"]]] - hl0) * 1e3), hips_moved_mm=float(np.linalg.norm(Pb[R.S.idx[N["hips"]]] - Pa[R.S.idx[N["hips"]]]) * 1e3), release=r["result"].get("release") if r["result"] else None)
            screenshot("%s_s22_carry_%s_after.png" % (KIND, mode))
        wmp.carry_mode = "rigid"; T["s22"] = out22
    # ---- 23 M53: keys while holding: O (rotation pin) over a joint, and a pin switched OFF (X): the joint jump in the frame of the key; "settling" while the pin fades; Esc while it fades; Ctrl+Z
    if want("s23"):
        out23 = {}
        def one(name, pre, key_, jn, esc=False):
            yield from fresh()
            for jn_, kk_ in pre: yield from place(N[jn_], kk_)
            j0_ = jpos(N["hand_R"]); tot_ = vec("up", 0.35) + vec("right", 0.15); p0_ = to_window(j0_); before_ = state(); Pb0_ = rigP()[0]
            send('MOUSEMOVE', 'NOTHING', *p0_); yield sleep(0.1); send('LEFTMOUSE', 'PRESS', *p0_); yield until(lambda: C.drag is not None, 2.0); d_ = C.drag; px_ = p0_
            for i in range(1, 13):
                f = sm(i / 24); px_ = to_window(j0_ + tot_ * f); s0 = C.solved; send('MOUSEMOVE', 'NOTHING', *px_); yield until(lambda: C.solved > s0, 1.5)
            yield sleep(0.4); Pb, Db = rigP(); jj_ = R.S.idx[N[jn]]; pk = to_window(Pb[jj_]); pend_before = bool(d_.pending); tight_before = bool(d_.is_tight); t_key = perf()
            send(key_, 'PRESS', *pk); send(key_, 'RELEASE', *pk); yield sleep(0.12); st_ = C.pins.get(N[jn]); Pk, Dk = rigP(); fading = len(d_.sess.fading); pend_key = bool(d_.pending)
            s0 = C.solved; send('MOUSEMOVE', 'NOTHING', *px_); yield until(lambda: C.solved > s0, 1.5); Pa, Da = rigP(); pend_frame = bool(d_.pending); settling = bool(C.settling)
            rec = dict(key=key_, joint=jn, pins_state=None if st_ is None else dict(loc=st_["loc"] is not None, rot=st_["rot"] is not None), pending_before_key=pend_before, fading_pins_after_key=fading, pending_after_key=pend_key, pending_after_next_frame=pend_frame, settling_flag_after_next_frame=settling,
                       joint_jump_in_key_frame_mm=float(np.linalg.norm(Pa[jj_] - Pb[jj_]) * 1e3), joint_moved_by_key_itself_mm=float(np.linalg.norm(Pk[jj_] - Pb[jj_]) * 1e3), all_joints_jump_mm=float(np.linalg.norm(Pa - Pb, axis=1).max() * 1e3), joint_turn_deg=float(pp.rot_angle_deg(Db[jj_], Da[jj_])))
            if esc:
                yield sleep(0.05); rec["pending_at_esc"] = bool(d_.pending); screenshot("%s_s23_%s_fading.png" % (KIND, name)); send('ESC', 'PRESS', *px_); send('ESC', 'RELEASE', *px_); yield until(lambda: C.drag is None, 3.0); yield sleep(0.3); rec["esc_restores"] = cmp(before_, state())
            else:
                t1 = perf(); yield until(lambda: not d_.pending, 3.0); rec["fade_time_ms"] = (perf() - t1) * 1e3; rec["settle_calls_so_far"] = len(d_.settle_times); yield sleep(0.3); screenshot("%s_s23_%s.png" % (KIND, name))
                Pr_ = rigP()[0]; send('LEFTMOUSE', 'RELEASE', *px_); yield until(lambda: C.drag is None, 3.0); yield sleep(0.3); rec["shown_at_rest_vs_released_mm"] = float(np.linalg.norm(rigP()[0] - Pr_, axis=1).max() * 1e3)
                rec["step_count"] = len(d_.times); rec["settle_ms_worst"] = max(d_.settle_times, default=None)
            out23[name] = rec
        yield from one("O_over_hips_while_holding", [], 'O', "hips")
        yield from one("O_over_head_while_holding", [], 'O', "head")
        yield from one("X_pin_off_hips", [("hips", 'P')], 'X', "hips")
        yield from one("X_pin_off_foot_L", [("foot_L", 'P')], 'X', "foot_L")
        yield from one("X_pin_off_hips_then_Esc", [("hips", 'P')], 'X', "hips", esc=True)
        T["s23"] = out23
    # ---- 24 M53: the old solver through the same path (sidebar choice "Old"), then back to Puppet
    if want("s24"):
        wmp = bpy.context.window_manager.puppet_w5; yield from fresh(); wmp.solver = "OLD"; yield sleep(0.2); yield from place(N["hips"], 'P')
        r = yield from drag(N["hand_R"], [("up", 0.30), ("right", 0.15)], n=16, shot="%s_s24_old_solver.png" % KIND, label="s24 old solver, hips pinned"); never_pending = not any(c[3] for c in C.last_drag.calls)
        T["s24"] = dict(solver_name=C.solver_name, never_pending=never_pending, drag=RES[-1], overlay_error=getattr(C, "_draw_err", None)); wmp.solver = "PUPPET"; yield sleep(0.2); T["s24"]["back_to"] = C.solver_name
    # ---- 25 M53: release stopped early: a huge far flick released at once (the release has 250 ms at most): the overlay line
    if want("s25"):
        yield from fresh()
        r25 = yield from flick(N["hand_R"], 0.9, 0.9, label="s25 far flick released at once", release_after=0, shot_release="%s_s25_release_stopped_early.png" % KIND)
        T["s25"] = dict(release=r25["release_info"], release_wall_ms=r25["release_wall_ms"], pending_when_released=r25["pending_when_esc_or_release"], overlay_error=getattr(C, "_draw_err", None))
    # ---- 26 M53: Esc right after the step (0 settle ticks) and after one tick, while the pose is still pending (a 600 mm flick): exact restore. (s16 waits two ticks, which on Rigify is already past pending)
    if want("s26"):
        out26 = {}
        for nm, setup in (("free", []), ("hips_pinned_foot_pinned", [("hips", 'P'), ("foot_L", 'P')])):
            for k_ in (0, 1):
                yield from fresh()
                for jn2, kk in setup: yield from place(N[jn2], kk)
                out26["%s, Esc after %d tick(s)" % (nm, k_)] = yield from flick(N["hand_R"], 0.42, 0.42, label="s26 Esc while pending, %s, %d ticks" % (nm, k_), esc_after=k_)
        T["s26"] = {k: dict(pending_at_esc=v["pending_when_esc_or_release"], restores=v["esc_restores"], drag_ended=C.drag is None) for k, v in out26.items()}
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
