"""RV66 reviewer, live window test (event simulation) of the soft-limits dial with the REAL solver setter, on a biped (Rigify by default).
  A  wheel without a drag zooms and leaves Soft limits alone; the start state (level solve on/off, setter = the module the solver uses, the status / slider text)
  P  P over the right foot (Auto key off): a pin
  B  knee drag (left knee out and up past the hip limit, right foot pinned): the level solve runs; while the mouse is STILL the wheel goes up 3 steps (0.65) and Ctrl+wheel down 2 (0.63):
     the value in the solver module, the pose change caused by the wheel alone, view distance unchanged, drag still running; the wheel down 15 steps (floor); screenshots of the status bar
  T  timing: the same knee drag three times at fixed strengths (0.5, 1.0, 0 = off), Esc each time; Drag.move ms per mouse step (solve + write + update, what the animator waits for)
  S  the sidebar slider (screenshot), and the wheel after the release zooms again
bforartists --factory-startup --enable-event-simulate -p X Y W H <rig copy.blend> --python win_test_rv66.py -- <results dir> <screens dir> <tmp dir> <kind: rigify|plain>"""
import sys, os, time, json, math, traceback
A = sys.argv[sys.argv.index("--") + 1:]; RESDIR, SCRDIR, TMP, KIND = A[:4]
CODE = os.environ.get("PUPPET_CODE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kit_rv", "code")
sys.path.insert(0, CODE)
import numpy as np
import bpy
from bpy_extras import view3d_utils
from mathutils import Vector
import window_setup as WS
os.makedirs(RESDIR, exist_ok=True); os.makedirs(SCRDIR, exist_ok=True)
OUT = dict(blender=bpy.app.version_string, code=CODE, kind=KIND, env={k: v for k, v in os.environ.items() if k.startswith("PUPPET_")}, checks={})
perf = time.perf_counter; T0 = perf(); LOG = open(os.path.join(TMP, "win_test_rv66.log"), "w", encoding="utf-8")
def log(*a): s = " ".join(str(x) for x in a); LOG.write("%8.2f  %s\n" % (perf() - T0, s)); LOG.flush(); print(s, flush=True)
def chk(name, cond, val=None): OUT["checks"][name] = bool(cond); log("CHECK", name, "PASS" if cond else "FAIL", "" if val is None else val)
def until(fn, timeout=3.0): return ("until", fn, timeout)
def sleep(s): return ("sleep", s)
def sm(t): return t * t * (3 - 2 * t)
def send(type_, value, x, y, **kw): bpy.context.window_manager.windows[0].event_simulate(type=type_, value=value, x=int(x), y=int(y), **kw)
def to_window(pos3):
    win, a, r, sp = WS.win_area(); p2 = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, Vector(pos3)); return (r.x + p2.x, r.y + p2.y)
def screenshot(name):
    try:
        with WS.override(): bpy.ops.screen.screenshot(filepath=os.path.join(SCRDIR, name))
        log("screenshot", name)
    except Exception as e: log("screenshot failed", name, repr(e))
def jpos(jn):
    import puppet_window as PW
    C = PW.CORE; C.dirty = True; return C.joint_positions()[C.R.S.idx[jn]].copy()
def rigP():
    import puppet_window as PW
    R = PW.CORE.R; R.rebind(); return R.to_world(R.joint_world()[0]).copy()
def hover(jn):
    import puppet_window as PW
    p = to_window(jpos(jn)); send('MOUSEMOVE', 'NOTHING', p[0] + 9, p[1] + 7); yield sleep(0.15); send('MOUSEMOVE', 'NOTHING', *p); yield until(lambda: PW.CORE.hover == jn, 1.5)
    if PW.CORE.hover != jn: log("HOVER FAILED", jn, p, PW.CORE.hover)
J = dict(rigify=dict(knee="shin_L", foot_R="foot_R", head="head", hips="hips"), plain=dict(knee="mixamorig:LeftLeg", foot_R="mixamorig:RightFoot", head="mixamorig:Head", hips="mixamorig:Hips"))[KIND]
LVL = []; MOVE_MS = []


def instrument():
    import puppet_window as PW
    try:
        import solve_priority as SPm   # the module solve_puppet imports (same sys.modules entry)
        f0 = SPm.level_solve
        def f(*a, **k): LVL.append((round(perf() - T0, 3), round(SPm.soft_limit_strength, 3))); return f0(*a, **k)
        SPm.level_solve = f; OUT["solver_module_file"] = SPm.__file__
    except Exception as e: log("no solve_priority", repr(e))
    m0 = PW.Drag.move
    def mv(self, tw): ms = m0(self, tw); MOVE_MS.append(ms); return ms
    PW.Drag.move = mv
    a0 = PW.soft_limit_apply
    def ap(x): r = a0(x); log("SOFT LIMITS applied", round(float(x), 3), "setter took it:", r, "env", os.environ.get("PUPPET_SOFT_LIMITS")); return r
    PW.soft_limit_apply = ap


def knee_drag(P, C, tot, n, esc=True, wheel=None):
    """press on the knee dot, n mouse steps toward knee + tot (world), optional wheel phase (mouse still) after step n//2... returns dict"""
    j0 = jpos(J["knee"]); p0 = to_window(j0); send('MOUSEMOVE', 'NOTHING', *p0); yield sleep(0.15)
    send('LEFTMOUSE', 'PRESS', *p0); yield until(lambda: C.drag is not None, 2.0)
    res = dict(started=C.drag is not None); px = p0; heads = []; ms0 = len(MOVE_MS); l0 = len(LVL)
    for k in range(1, n + 1):
        px = to_window(j0 + tot * sm(k / n)); s_ = C.solved; send('MOUSEMOVE', 'NOTHING', *px); yield until(lambda: C.solved > s_, 2.0); yield sleep(0.03)
        heads.append(rigP()[C.R.S.idx[J["head"]]])
        if wheel is not None and k == wheel["at"]:
            yield sleep(0.6); h_before = rigP(); lv_before = len(LVL); dist0 = bpy.context.window_manager.windows[0].screen.areas[0].spaces.active.region_3d.view_distance if False else WS.win_area()[3].region_3d.view_distance
            for _ in range(3): send('WHEELUPMOUSE', 'PRESS', *px); yield sleep(0.15)
            yield sleep(0.8); v_up = P.soft_limits; h_after = rigP(); screenshot("rv66_B1_drag_wheel_up_%s.png" % KIND)
            for _ in range(2): send('WHEELDOWNMOUSE', 'PRESS', *px, ctrl=True); yield sleep(0.15)
            yield sleep(0.6); v_ctrl = P.soft_limits
            import solve_priority as SPm
            res.update(v_up=v_up, v_ctrl=v_ctrl, solver_strength_after=SPm.soft_limit_strength, wheel_moved_pose_mm=float(np.linalg.norm(h_after - h_before, axis=1).max() * 1e3),
                       level_calls_during_wheel=len(LVL) - lv_before, view_dist=(dist0, WS.win_area()[3].region_3d.view_distance), drag_alive=C.drag is not None)
            for _ in range(15): send('WHEELDOWNMOUSE', 'PRESS', *px); yield sleep(0.08)
            yield sleep(0.5); res["v_floor"] = P.soft_limits; screenshot("rv66_B2_drag_wheel_floor_%s.png" % KIND)
            for _ in range(int(round((0.5 - P.soft_limits) / 0.05))): send('WHEELUPMOUSE', 'PRESS', *px); yield sleep(0.08)
            yield sleep(0.4); res["v_back"] = P.soft_limits
    yield sleep(0.4)
    res["level_calls"] = len(LVL) - l0; res["strengths_seen"] = sorted(set(s for _, s in LVL[l0:])); res["move_ms"] = MOVE_MS[ms0:]
    H = np.array(heads); res["head_step_max_mm"] = float(np.linalg.norm(H[1:] - H[:-1], axis=1).max() * 1e3) if len(H) > 1 else 0.0
    if esc: send('ESC', 'PRESS', *px); send('ESC', 'RELEASE', *px)
    else: send('LEFTMOUSE', 'RELEASE', *px)
    yield until(lambda: C.drag is None, 3.0); yield sleep(0.5); res["ended"] = C.drag is None
    return res


def script():
    import puppet_window as PW
    info = WS.prepare(KIND, TMP, mode="keep"); log("prepared", info); yield sleep(1.0); WS.select_category(); yield sleep(1.2)
    C = PW.CORE; R = C.R; P = bpy.context.window_manager.puppet_w5; win, area, region, space = WS.win_area(); rv3d = space.region_3d
    instrument()
    sp_ = sys.modules.get("solve_puppet"); OUT["level_solve_on"] = bool(getattr(sp_, "PRIORITY", None)); f = PW.soft_limit_function(); top = sys.modules.get("solve_priority")
    OUT["setter_is_solver_module"] = bool(f is not None and top is not None and f.__globals__ is top.__dict__); OUT["modules"] = sorted(k for k in sys.modules if "solve_priority" in k)
    OUT["slider_text"] = PW.soft_limit_text(P.soft_limits); OUT["L1_FAST"] = getattr(top, "L1_FAST", None); OUT["strength_start"] = (P.soft_limits, getattr(top, "soft_limit_strength", None))
    log("start", {k: OUT[k] for k in ("level_solve_on", "setter_is_solver_module", "modules", "slider_text", "L1_FAST", "strength_start")})
    chk("start: level solve on, slider 0.5, solver module strength 0.5", OUT["level_solve_on"] and abs(P.soft_limits - 0.5) < 1e-9 and abs((OUT["strength_start"][1] or -1) - 0.5) < 1e-9, OUT["strength_start"])
    chk("start: the slider's setter is the module the solver uses", OUT["setter_is_solver_module"], OUT["modules"])
    screenshot("rv66_00_start_%s.png" % KIND)
    # the Rigify file's "automatic execution disabled" popup eats the first events: Esc on it, then move the mouse away
    for _ in range(2): send('ESC', 'PRESS', 700, 420); send('ESC', 'RELEASE', 700, 420); yield sleep(0.3)
    send('MOUSEMOVE', 'NOTHING', 300, 700); yield sleep(0.3); send('MOUSEMOVE', 'NOTHING', 100, 100); yield sleep(0.5); screenshot("rv66_01_after_popup_%s.png" % KIND)
    # A: wheel without a drag
    empty = (region.x + int(0.5 * region.width), region.y + int(0.90 * region.height)); d0 = rv3d.view_distance; s0 = P.soft_limits
    send('MOUSEMOVE', 'NOTHING', *empty); yield sleep(0.2)
    for _ in range(3): send('WHEELUPMOUSE', 'PRESS', *empty); yield sleep(0.15)
    yield sleep(0.5); chk("A wheel without a drag zooms", abs(rv3d.view_distance - d0) > 1e-4 * d0, (d0, rv3d.view_distance)); chk("A wheel without a drag leaves Soft limits", P.soft_limits == s0, P.soft_limits)
    rv3d.view_distance = d0; yield sleep(0.4)
    # P: pin the right foot (Auto key off: a timeless pin)
    yield from hover(J["foot_R"]); p_ = to_window(jpos(J["foot_R"])); send('P', 'PRESS', *p_); send('P', 'RELEASE', *p_); yield sleep(0.5)
    chk("P over the right foot pins it", J["foot_R"] in C.pins and C.pins[J["foot_R"]]["loc"] is not None, (sorted(C.pins), C.msg))
    foot0 = rigP()[R.S.idx[J["foot_R"]]].copy()
    # B: the knee drag with the wheel while the mouse is still
    tot = (np.asarray(R.lat) * 0.55 + np.asarray(R.up) * 0.30) * (R.height_world / 1.75 if hasattr(R, "height_world") else 1.0)
    r = yield from knee_drag(P, C, tot, 30, esc=True, wheel=dict(at=24)); OUT["B"] = {k: v for k, v in r.items() if k != "move_ms"}; log("B", OUT["B"])
    chk("B the level solve ran during the knee drag", r["level_calls"] > 0, r["level_calls"])
    chk("B three wheel steps up: 0.65; two Ctrl steps down: 0.63", abs(r.get("v_up", 0) - 0.65) < 1e-6 and abs(r.get("v_ctrl", 0) - 0.63) < 1e-6, (r.get("v_up"), r.get("v_ctrl")))
    chk("B the solver module has the wheel's value", abs(r.get("solver_strength_after", -1) - 0.63) < 1e-6, r.get("solver_strength_after"))
    chk("B the wheel with the mouse still changes the pose (> 0.5 mm)", r.get("wheel_moved_pose_mm", 0) > 0.5, r.get("wheel_moved_pose_mm"))
    chk("B the view did not zoom during the drag", abs(r["view_dist"][0] - r["view_dist"][1]) < 1e-9, r["view_dist"])
    chk("B the drag kept running through the wheel", r.get("drag_alive"), None)
    OUT["B_floor"] = r.get("v_floor"); chk("B the wheel's lowest value during a drag (0.05 patched, 0.0 v6.6)", r.get("v_floor") is not None, r.get("v_floor"))
    chk("B Esc ended the drag", r["ended"])
    chk("B the pinned foot stayed (< 0.5 mm after Esc)", float(np.linalg.norm(rigP()[R.S.idx[J["foot_R"]]] - foot0) * 1e3) < 0.5, float(np.linalg.norm(rigP()[R.S.idx[J["foot_R"]]] - foot0) * 1e3))
    # T: timing in the real window at fixed strengths
    OUT["T"] = {}
    for s in (0.5, 1.0, 0.0):
        P.soft_limits = s; yield sleep(0.3)
        rr = yield from knee_drag(P, C, tot, 30, esc=True); ms = np.array(rr["move_ms"]) if rr["move_ms"] else np.zeros(1)
        OUT["T"]["%.2f" % s] = dict(n=len(rr["move_ms"]), mean_ms=float(ms.mean()), p95_ms=float(np.percentile(ms, 95)), max_ms=float(ms.max()), level_calls=rr["level_calls"], strengths=rr["strengths_seen"], head_step_max_mm=rr["head_step_max_mm"])
        log("T", s, OUT["T"]["%.2f" % s])
    P.soft_limits = 0.5; yield sleep(0.3)
    # S: wheel after the release zooms; the slider in the sidebar
    d1 = rv3d.view_distance; send('MOUSEMOVE', 'NOTHING', *empty); yield sleep(0.2)
    for _ in range(2): send('WHEELDOWNMOUSE', 'PRESS', *empty); yield sleep(0.15)
    yield sleep(0.5); chk("S after the drags the wheel zooms again", abs(rv3d.view_distance - d1) > 1e-4 * d1, (d1, rv3d.view_distance)); rv3d.view_distance = d1
    ui = [x for x in area.regions if x.type == 'UI'][0]; up_ = (ui.x + 60, ui.y + 200); send('MOUSEMOVE', 'NOTHING', *up_); yield sleep(0.2)
    for _ in range(30): send('WHEELDOWNMOUSE', 'PRESS', *up_); yield sleep(0.04)
    yield sleep(0.8); screenshot("rv66_S_sidebar_slider_%s.png" % KIND)
    for _ in range(45): send('WHEELUPMOUSE', 'PRESS', *up_); yield sleep(0.03)
    yield sleep(0.3); log("script finished")


GEN = script(); ST = dict(until=None, deadline=0.0, wake=0.0, done=False)
def finish():
    try: json.dump(OUT, open(os.path.join(RESDIR, "win_rv66_%s.json" % KIND), "w"), indent=1, default=str)
    except Exception as e: log("dump failed", repr(e))
    log("SUMMARY", sum(OUT["checks"].values()), "of", len(OUT["checks"]), "pass", [k for k, v in OUT["checks"].items() if not v]); bpy.ops.wm.quit_blender()
def tick():
    if ST["done"]: return None
    now = perf()
    try:
        if ST["until"] is not None:
            if ST["until"](): ST["until"] = None
            elif now > ST["deadline"]: OUT["timeouts"] = OUT.get("timeouts", 0) + 1; ST["until"] = None; log("timeout waiting")
            else: return 0.01
        elif now < ST["wake"]: return 0.002
        req = next(GEN)
        if isinstance(req, tuple):
            if req[0] == "until": ST["until"] = req[1]; ST["deadline"] = perf() + req[2]
            elif req[0] == "sleep": ST["wake"] = perf() + req[1]
        return 0.0
    except StopIteration: ST["done"] = True; finish(); return None
    except Exception: log("ERROR", traceback.format_exc()); OUT["error"] = traceback.format_exc(); ST["done"] = True; finish(); return None
def watchdog():
    log("watchdog quit"); OUT["watchdog"] = True
    try: json.dump(OUT, open(os.path.join(RESDIR, "win_rv66_%s.json" % KIND), "w"), indent=1, default=str)
    except Exception: pass
    bpy.ops.wm.quit_blender(); return None
bpy.app.timers.register(tick, first_interval=2.5, persistent=True)
bpy.app.timers.register(watchdog, first_interval=300.0, persistent=True)
