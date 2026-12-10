"""V54 NEW FILE. Automated window run for v5.4: Ctrl+Z with real key events (feet and pins), tool switching (bones hidden with the Puppet tool, back with the Move tool), select and move a rig control (key W), come back and drag.
bforartists --factory-startup --enable-event-simulate -p 100 100 1400 850 <rig.blend> --python win_test_v54.py -- <plain|rigify> <results dir> <screens dir> <tmp dir> [v1,v2]"""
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
LOG = open(os.path.join(TMP, "win_test_v54_%s.log" % KIND), "w")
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

# ---- gestures from win_test.py continue ----
def clear_all():
    yield from key('C')

def reset_pose():
    with WS.override():
        bpy.ops.puppet.reset_pose('INVOKE_DEFAULT')
    yield sleep(0.4)

# ---- V54 scenarios ----------------------------------------------------------------------------------------------------------------------------------
def names():
    if KIND == "plain":
        return dict(hips="mixamorig:Hips", head="mixamorig:Head", hand_R="mixamorig:RightHand", hand_L="mixamorig:LeftHand", foot_L="mixamorig:LeftFoot", foot_R="mixamorig:RightFoot", chest="mixamorig:Spine2")
    return dict(hips="hips", head="head", hand_R="hand_R", hand_L="hand_L", foot_L="foot_L", foot_R="foot_R", chest="spine3")

def pins_snap():
    import puppet_window as PW
    return {jn: dict(loc=None if st["loc"] is None else np.array(st["loc"], float), rot=None if st["rot"] is None else np.array(st["rot"], float), stop=bool(st["stop"]), lrot=bool(st["lrot"])) for jn, st in PW.CORE.pins.items()}

def pins_diff(a, b):
    import puppet_window as PW
    R = PW.CORE.R
    if set(a) != set(b): return dict(mm=None, set_differs=sorted(set(a) ^ set(b)))
    w = 0.0
    for jn in a:
        x, y = a[jn], b[jn]
        if (x["loc"] is None) != (y["loc"] is None) or x["stop"] != y["stop"] or x["lrot"] != y["lrot"]: return dict(mm=None, set_differs=[jn])
        if x["loc"] is not None: w = max(w, float(np.linalg.norm(R.to_world(x["loc"]) - R.to_world(y["loc"])) * 1e3))
    return dict(mm=w, set_differs=[])

def set_tool(idname):
    with WS.override(): bpy.ops.wm.tool_set_by_id(name=idname)

def space_bones():
    win, a, r, sp = WS.win_area(); return bool(sp.overlay.show_bones)

def script():
    import puppet_window as PW
    global RES
    RES = []
    for i in range(4):
        send('MOUSEMOVE', 'NOTHING', 30 + 40 * i, 20 + 400 * (i % 2)); yield sleep(0.3)
        send('ESC', 'PRESS', 640, 30); send('ESC', 'RELEASE', 640, 30); yield sleep(0.5)       # closes the first-run Quick Setup splash
    info = WS.prepare(KIND, TMP, mode="keep"); OUT["prepare"] = info; log("prepared", json.dumps(info, default=str))
    C = PW.CORE; R = C.R; N = names(); T = OUT.setdefault("scenarios", {})
    yield sleep(1.5); win, area, region, space = WS.win_area(); WS.select_category(); area.tag_redraw(); yield sleep(0.8)
    def want(n): return ONLY is None or n in ONLY
    if want("v1"):
        # ---- V1: the feet after Ctrl+Z with real key events
        yield from reset_pose(); yield from key('C')
        yield from place(N["foot_L"], 'P'); yield from place(N["foot_R"], 'P')
        s0 = state(); p0 = pins_snap(); f0 = rigP()[0][R.S.idx[N["foot_L"]]].copy(); screenshot("%s_v54_undo_1_before_drag.png" % KIND)
        yield from drag(N["foot_L"], [("up", 0.15), ("fwd", 0.20)], label="v1 drag pinned foot_L"); s1 = state(); p1 = pins_snap(); f1 = rigP()[0][R.S.idx[N["foot_L"]]].copy(); screenshot("%s_v54_undo_2_after_drag.png" % KIND)
        yield from key('Z', None, ctrl=True); yield sleep(0.8); s2 = state(); p2 = pins_snap(); f2 = rigP()[0][R.S.idx[N["foot_L"]]].copy(); screenshot("%s_v54_undo_3_after_ctrlz.png" % KIND)
        r_undo = dict(pose=cmp(s0, s2), pins=pins_diff(p0, p2), foot_vs_before_mm=float(np.linalg.norm(f2 - f0) * 1e3))
        send('Z', 'PRESS', 700, 400, ctrl=True, shift=True); send('Z', 'RELEASE', 700, 400, ctrl=True, shift=True); yield sleep(0.8); s3 = state(); p3 = pins_snap()
        r_redo = dict(pose=cmp(s1, s3), pins=pins_diff(p1, p3))
        yield from key('Z', None, ctrl=True); yield sleep(0.8)
        yield from drag(N["hand_R"], [("up", 0.25), ("right", 0.10)], label="v1 drag the right hand after undo"); f3 = rigP()[0][R.S.idx[N["foot_L"]]].copy(); g3 = rigP()[0][R.S.idx[N["foot_R"]]].copy()
        screenshot("%s_v54_undo_4_next_drag.png" % KIND)
        T["v1_feet_after_ctrl_z"] = dict(undo=r_undo, redo=r_redo, foot_L_after_next_drag_vs_before_the_undone_drag_mm=float(np.linalg.norm(f3 - f0) * 1e3), foot_L_after_next_drag_vs_after_the_undone_drag_mm=float(np.linalg.norm(f3 - f1) * 1e3),
                                         foot_R_after_next_drag_vs_start_mm=float(np.linalg.norm(g3 - rigP()[0][R.S.idx[N["foot_R"]]]) * 1e3), pins_now=sorted(C.pins))
        # pin placement is its own undo step: place a pin, Ctrl+Z removes it
        yield from key('C'); n_before = len(C.pins); yield from place(N["hand_L"], 'P'); n_placed = len(C.pins)
        yield from key('Z', None, ctrl=True); yield sleep(0.8); n_after = len(C.pins)
        T["v1b_pin_placement_is_one_undo_step"] = dict(pins_before=n_before, pins_after_placing=n_placed, pins_after_ctrl_z=n_after)
        # sidebar checkbox: PIN location of the active joint through the property (undo step pushed by the timer)
        wmp = bpy.context.window_manager.puppet_w5; C.active = N["hand_L"]; k0 = len(C.pins); wmp.pin_loc = True; yield sleep(0.5); k1 = len(C.pins)
        yield from key('Z', None, ctrl=True); yield sleep(0.8); k2 = len(C.pins)
        T["v1c_sidebar_checkbox_pin_is_one_undo_step"] = dict(pins_before=k0, pins_after_checkbox=k1, pins_after_ctrl_z=k2)
        yield from key('C')
    if want("v2"):
        # ---- V2: leave the tool, use the normal rig controls, come back
        yield from reset_pose(); yield from key('C'); yield from place(N["foot_L"], 'P'); yield from place(N["foot_R"], 'P'); yield sleep(0.6)
        R.ob.show_in_front = True            # test only: bones drawn in front of the mesh so that the screenshots show whether they are there
        ob = R.ob; others = [o.name for o in bpy.data.objects if o.type == 'ARMATURE' and o != ob]
        st = lambda: dict(tool=bpy.context.workspace.tools.from_space_view3d_mode('POSE', create=False).idname, show_bones=space_bones(), bones_hidden_by_tool=bool(C.bones_hidden),
                          other_armatures_hidden={n: bpy.data.objects[n].hide_get() for n in others}, mode=ob.mode)
        a_ = st(); screenshot("%s_v54_tool_1_puppet.png" % KIND)
        set_tool("builtin.move"); t0 = perf(); yield until(lambda: not C.bones_hidden, 3.0); t_back = perf() - t0; yield sleep(0.4); b_ = st(); screenshot("%s_v54_tool_2_move_tool.png" % KIND)
        # select the translate control with a real click, move it with G + mouse
        ctrl = R.map["translate"]["control"]; pb = bpy.data.objects[R.map["armature"]].pose.bones[ctrl]; Mw = np.array(bpy.data.objects[R.map["armature"]].matrix_world)
        head = Mw[:3, :3] @ np.array(pb.head) + Mw[:3, 3]; tail = Mw[:3, :3] @ np.array(pb.tail) + Mw[:3, 3]; pc = to_window((head * 0.75 + tail * 0.25).tolist())
        send('MOUSEMOVE', 'NOTHING', *pc); yield sleep(0.2); send('LEFTMOUSE', 'PRESS', *pc); send('LEFTMOUSE', 'RELEASE', *pc); yield sleep(0.5)
        def sel_names():
            with WS.override(): return [b.name for b in (bpy.context.selected_pose_bones or [])]
        act = R.ob.data.bones.active.name if R.ob.data.bones.active else None; clicked = (ctrl in sel_names()); log("click select:", ctrl, "active", act, "selected", sel_names())
        if not clicked:   # another bone sits under the click (Rigify: the hips control): look for a point on the control's own shape
            T["v2_first_click_selected"] = sel_names(); hc = to_window(head.tolist())
            for rad in (40, 60, 80, 100, 130, 160, 200):
                for ang_ in range(0, 360, 20):
                    q = (hc[0] + rad * math.cos(math.radians(ang_)), hc[1] + rad * math.sin(math.radians(ang_)))
                    send('MOUSEMOVE', 'NOTHING', *q); yield sleep(0.03); send('LEFTMOUSE', 'PRESS', *q); send('LEFTMOUSE', 'RELEASE', *q); yield sleep(0.12)
                    if ctrl in sel_names(): clicked = True; pc = q; break
                if clicked: break
            log("scan for", ctrl, "->", clicked, pc)
        if not clicked: T["v2_click_failed"] = dict(active=act, selected=sel_names(), pc=pc)
        P_before_move = rigP()[0].copy(); loc0 = np.array(pb.location)
        # the Move tool's own gizmo: drag its red X arrow (the arrow starts at the bone head and reaches about 85 px to the right)
        g0 = to_window(head.tolist()); log("gizmo origin guess", g0, "click point", pc); gx = (g0[0] + 62, g0[1] + 1)
        send('MOUSEMOVE', 'NOTHING', *gx); yield sleep(0.3); send('LEFTMOUSE', 'PRESS', *gx); yield sleep(0.2)
        for k in range(1, 11): send('MOUSEMOVE', 'NOTHING', gx[0] + 8 * k, gx[1]); yield sleep(0.08)
        yield sleep(0.2); screenshot("%s_v54_tool_3_move_control.png" % KIND)
        send('LEFTMOUSE', 'RELEASE', gx[0] + 80, gx[1]); yield sleep(0.6)
        P_after_move = rigP()[0].copy(); moved = float(np.linalg.norm(P_after_move - P_before_move, axis=1).max() * 1e3)
        pins_kept = sorted(C.pins)
        set_tool("puppet.tool"); t0 = perf(); yield until(lambda: C.bones_hidden, 3.0); t_hide = perf() - t0; yield sleep(0.4); c_ = st(); screenshot("%s_v54_tool_4_back_to_puppet.png" % KIND)
        P_press = rigP()[0].copy(); pin_foot_before = R.to_world(C.pins[N["foot_L"]]["loc"]).copy(); msg_ = C.msg
        yield from drag(N["hand_R"], [("up", 0.20), ("right", 0.10)], label="v2 drag after the Move tool", shot="%s_v54_tool_5_drag_after_move.png" % KIND); ld = C.last_drag
        j0 = ld.pose0.P; press_vs_rig = float(np.linalg.norm(R.to_world(j0) - P_press, axis=1).max() * 1e3)
        T["v2_tool_switch"] = dict(with_puppet_tool=a_, with_move_tool=b_, back_to_puppet=c_, seconds_until_bones_back=t_back, seconds_until_hidden_again=t_hide, selected_by_click=clicked, control=ctrl,
                                   control_moved_joints_mm=moved, pins_kept_while_away=pins_kept, pin_foot_L_vs_rig_foot_after_return_mm=float(np.linalg.norm(pin_foot_before - P_press[R.S.idx[N["foot_L"]]]) * 1e3), message_on_return=msg_, foot_L_moved_by_next_drag_mm=float(np.linalg.norm(rigP()[0][R.S.idx[N["foot_L"]]] - P_press[R.S.idx[N["foot_L"]]]) * 1e3), pins_after_return=sorted(C.pins), drag_started_from_memory=bool(ld.from_mem), drag_start_pose_vs_rig_after_move_mm=press_vs_rig)
        # the hide option off: the bones stay visible with the puppet tool
        wmp = bpy.context.window_manager.puppet_w5; wmp.hide_bones = False; yield until(lambda: not C.bones_hidden, 3.0); yield sleep(0.3); d_ = st(); screenshot("%s_v54_tool_6_option_off.png" % KIND)
        wmp.hide_bones = True; yield until(lambda: C.bones_hidden, 3.0); e_ = st()
        # leave Pose Mode: bones back
        T["v2_option_off"] = dict(option_off=d_, option_on_again=e_)
    allt = [t for r in RES for t in r["_times"]]
    OUT["step_ms"] = dict(median=float(np.median(allt)) if allt else None, worst=float(max(allt)) if allt else None, n=len(allt))
    screenshot("%s_v54_99_end.png" % KIND); log("script finished")

GEN = script(); ST = dict(until=None, deadline=0.0, wake=0.0, done=False)
def finish():
    try: pp.dumpj(os.path.join(RESDIR, "win54_%s%s.json" % (KIND, ("_" + "-".join(ONLY)) if ONLY else "")), OUT)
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
    try: pp.dumpj(os.path.join(RESDIR, "win54_%s%s.json" % (KIND, ("_" + "-".join(ONLY)) if ONLY else "")), OUT)
    except Exception: pass
    bpy.ops.wm.quit_blender(); return None

bpy.app.timers.register(tick, first_interval=2.0, persistent=True)
bpy.app.timers.register(watchdog, first_interval=240.0, persistent=True)
