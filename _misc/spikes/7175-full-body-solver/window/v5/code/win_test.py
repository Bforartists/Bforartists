"""W5 NEW FILE. Automated window run of the Puppet Pose tool with simulated events (own Bforartists window, started by launch_test_window.ps1 with --enable-event-simulate).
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
    C = PW.CORE; C.dirty = True; return C.joint_positions()[C.R.S.idx[jn]].copy()

def vec(name, dist):
    import puppet_window as PW
    R = PW.CORE.R; return {"up": R.up, "down": -R.up, "fwd": R.fwd, "back": -R.fwd, "right": -R.lat, "left": R.lat}[name] * dist

# ---- gestures ---------------------------------------------------------------------------------------------------------------------------------
def hover(jn):
    import puppet_window as PW
    p = to_window(jpos(jn)); send('MOUSEMOVE', 'NOTHING', p[0] + 9, p[1] + 7); yield sleep(0.15); send('MOUSEMOVE', 'NOTHING', *p); yield until(lambda: PW.CORE.hover == jn, 1.5)
    if PW.CORE.hover != jn: log("HOVER FAILED", jn, p, PW.CORE.hover,  [r.type for r in WS.win_area()[1].regions], WS.win_area()[2].x, WS.win_area()[2].y)
    return p

def key(k, jn=None, ctrl=False):
    p = to_window(jpos(jn)) if jn else (700, 400)
    send(k, 'PRESS', *p, ctrl=ctrl); send(k, 'RELEASE', *p, ctrl=ctrl)
    yield sleep(0.15)

def place(jn, k):
    import puppet_window as PW
    yield from hover(jn); yield from key(k, jn); log("place", jn, k, "hover=", PW.CORE.hover, "pins=", sorted(PW.CORE.pins), "msg=", PW.CORE.msg)

def drag(jn, offsets, n=14, label="", shot=None, burst=False, esc=False):
    """left drag on joint jn by the world offsets; shot: name for a screenshot taken before the release; esc: press Esc instead of releasing. result in RES"""
    import puppet_window as PW
    C = PW.CORE; j0 = jpos(jn); tot = sum((vec(a, b) for a, b in offsets), np.zeros(3)); p0 = to_window(j0); before = state()
    send('MOUSEMOVE', 'NOTHING', *p0); yield sleep(0.1); ev0 = C.events
    send('LEFTMOUSE', 'PRESS', *p0); yield until(lambda: C.drag is not None, 2.0)
    ok = C.drag is not None; px = p0
    if burst:
        for k in range(1, n * 4 + 1):
            px = to_window(j0 + tot * sm(k / (n * 4))); send('MOUSEMOVE', 'NOTHING', *px)
        yield until(lambda: C.drag is not None and abs(C.solved) >= 1, 2.0); yield sleep(0.5)
    else:
        for k in range(1, n + 1):
            px = to_window(j0 + tot * sm(k / n)); s0 = C.solved; send('MOUSEMOVE', 'NOTHING', *px); yield until(lambda: C.solved > s0, 1.5)
    yield sleep(0.25)
    if shot: screenshot(shot)
    d = C.drag
    if esc:
        send('ESC', 'PRESS', *px); send('ESC', 'RELEASE', *px)
    else: send('LEFTMOUSE', 'RELEASE', *px)
    yield until(lambda: C.drag is None, 3.0); yield sleep(0.3)
    ld = C.last_drag; times = list(ld.times) if ld else []
    r = dict(label=label, started=ok, n_moves=len(times), events=C.events, solved=C.solved, step_median_ms=float(np.median(times)) if times else None, step_worst_ms=float(max(times)) if times else None,
             miss_mm=float(np.linalg.norm(jpos(jn) - (j0 + tot)) * 1e3), cancelled=esc, result=ld.result if (ld and not esc) else None); r["_times"] = times
    RES.append(r); return r

def clear_all():
    yield from key('C'); 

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
                    foot_R="mixamorig:RightFoot", chest="mixamorig:Spine2", elbow_R="mixamorig:RightForeArm")
    return dict(hips="hips", head="head", neck="neck", hand_R="hand_R", hand_L="hand_L", foot_L="foot_L", foot_R="foot_R", chest="spine3", elbow_R="farm_R")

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
    OUT["window"] = dict(area_px=(area.width, area.height), regions={r.type: (r.width, r.height) for r in area.regions}, tool=bpy.context.workspace.tools.from_space_view3d_mode('POSE', create=False).idname)
    area.tag_redraw(); yield sleep(0.5)
    if os.environ.get("W5_NOSHOT") is None: screenshot("%s_00_ready.png" % KIND)
    base = state(); T = OUT.setdefault("scenarios", {})
    def want(n): return ONLY is None or n in ONLY

    # hover + key check
    yield from hover(N["hips"]); OUT["hover_works"] = (C.hover == N["hips"]); area.tag_redraw()
    # ---- 1 hold the hips, pull an arm
    if want("s1"):
        yield from reset_pose(); yield from key('C'); b = state()
        yield from place(N["hips"], 'P'); pins_after_place = sorted(C.pins); toggle_moved = cmp(b, state())
        r = yield from drag(N["hand_R"], [("up", 0.35), ("right", 0.15)], shot="%s_s1_middrag.png" % KIND, label="s1 pull right hand, hips pinned")
        yield sleep(0.3); screenshot("%s_s1_after.png" % KIND)
        T["s1"] = dict(pins=pins_after_place, toggle_moved=toggle_moved, hips_pin_drift_mm=float(np.linalg.norm(jpos(N["hips"]) - C.pins[N["hips"]]["loc"]) * 1e3), drag=RES[-1])
    # ---- 2 pin the head too: the back arches
    if want("s2"):
        yield from reset_pose(); yield from key('C')
        yield from place(N["hips"], 'P'); yield from place(N["head"], 'P')
        yield from drag(N["hand_R"], [("up", 0.35), ("right", 0.10)], shot="%s_s2_middrag.png" % KIND, label="s2 pull right hand, hips and head pinned")
        yield sleep(0.3); screenshot("%s_s2_after.png" % KIND)
        T["s2"] = dict(pins=sorted(C.pins), hips_drift_mm=float(np.linalg.norm(jpos(N["hips"]) - C.pins[N["hips"]]["loc"]) * 1e3), head_drift_mm=float(np.linalg.norm(jpos(N["head"]) - C.pins[N["head"]]["loc"]) * 1e3), drag=RES[-1])
    # ---- 3 four anchors, shift the weight
    if want("s3"):
        yield from reset_pose(); yield from key('C')
        for jn in ("hand_L", "hand_R", "foot_L", "foot_R"): yield from place(N[jn], 'P')
        yield from drag(N["hips"], [("left", 0.12), ("down", 0.08)], shot="%s_s3_middrag.png" % KIND, label="s3 hips toward left, four anchors")
        yield sleep(0.3); screenshot("%s_s3_after_left.png" % KIND)
        yield from drag(N["hips"], [("right", 0.24)], shot="%s_s3_middrag2.png" % KIND, label="s3 hips toward right, four anchors")
        yield sleep(0.3); screenshot("%s_s3_after.png" % KIND)
        T["s3"] = dict(pins=sorted(C.pins), drift_mm={jn: float(np.linalg.norm(jpos(N[jn]) - C.pins[N[jn]]["loc"]) * 1e3) for jn in ("hand_L", "hand_R", "foot_L", "foot_R")}, drags=RES[-2:])
    # ---- 4 lock the neck, pull the hips: everything sweeps like a doll (the same drag without the lock for comparison)
    if want("s4"):
        out4 = {}
        for variant in ("nolock", "neck_locked"):
            yield from reset_pose(); yield from key('C')
            yield from place(N["foot_L"], 'P'); yield from place(N["foot_R"], 'P')
            if variant == "neck_locked": yield from place(N["neck"], 'L'); yield from place(N["neck"], 'J')
            h0 = state(); hi = R.S.idx[N["head"]]; ni = R.S.idx[N["neck"]]; ci = R.S.idx[N["chest"]]; hp = R.S.idx[N["hips"]]
            yield from drag(N["hips"], [("left", 0.18), ("down", 0.10)], shot="%s_s4_middrag.png" % KIND if variant == "neck_locked" else None, label="s4 hips pulled, " + variant)
            yield sleep(0.3); screenshot("%s_s4_after_%s.png" % (KIND, variant)); s_ = state()
            out4[variant] = dict(head_turn_deg=float(pp.rot_angle_deg(h0["D"][hi], s_["D"][hi])), chest_turn_deg=float(pp.rot_angle_deg(h0["D"][ci], s_["D"][ci])), neck_to_head_dir_turn_deg=ang(h0["P"][hi] - h0["P"][ni], s_["P"][hi] - s_["P"][ni]),
                                 head_moved_mm=float(np.linalg.norm(h0["P"][hi] - s_["P"][hi]) * 1e3), hips_moved_mm=float(np.linalg.norm(h0["P"][hp] - s_["P"][hp]) * 1e3), drag=RES[-1])
        T["s4"] = out4
    # ---- 5 PIN rotation on the wrist only: the hand keeps pointing the same way while the elbow moves
    if want("s5"):
        yield from reset_pose(); yield from key('C')
        h0 = state(); hi = R.S.idx[N["hand_R"]]
        yield from place(N["hand_R"], 'O')
        yield from drag(N["elbow_R"], [("up", 0.20), ("right", 0.05)], shot="%s_s5_middrag.png" % KIND, label="s5 elbow moved, wrist rotation pinned")
        yield sleep(0.3); screenshot("%s_s5_after.png" % KIND); s_ = state()
        T["s5"] = dict(pins=sorted(C.pins), wrist_turn_deg=float(pp.rot_angle_deg(h0["D"][hi], s_["D"][hi])), wrist_moved_mm=float(np.linalg.norm(h0["P"][hi] - s_["P"][hi]) * 1e3), drag=RES[-1])
    # ---- 6 undo, cancel, remove a pin, reset
    if want("s6"):
        yield from reset_pose(); yield from key('C'); yield from place(N["hips"], 'P'); yield from place(N["foot_L"], 'P')
        s_start = state()
        yield from drag(N["hand_R"], [("up", 0.3), ("right", 0.1)], label="s6 drag 1"); s1 = state()
        yield from drag(N["hand_L"], [("up", 0.25), ("left", 0.1)], label="s6 drag 2"); s2 = state()
        # Esc during a drag restores exactly
        r = yield from drag(N["hand_R"], [("down", 0.4), ("fwd", 0.2)], shot="%s_s6_middrag_esc.png" % KIND, label="s6 drag 3 cancelled with Esc", esc=True)
        s_esc = state(); yield sleep(0.3); screenshot("%s_s6_after_esc.png" % KIND)
        # Ctrl+Z once: back to after drag 1
        yield from key('Z', None, ctrl=True); yield sleep(0.6); s_u1 = state()
        yield from key('Z', None, ctrl=True); yield sleep(0.6); s_u2 = state(); screenshot("%s_s6_after_undo2.png" % KIND)
        # a drag after the undo reads the rig again
        pose, _, _, _, fm = C.get_pose()
        r2 = yield from drag(N["hand_R"], [("up", 0.1)], label="s6 drag after undo")
        # remove one pin with the key, then everything with C
        yield from hover(N["foot_L"]); yield from key('X', N["foot_L"]); pins_after_x = sorted(C.pins)
        yield from reset_pose(); s_reset = state()
        T["s6"] = dict(esc_restores=cmp(s2, s_esc), one_undo_returns_to_before_drag2=cmp(s1, s_u1), two_undos_return_to_before_drag1=cmp(s_start, s_u2), after_undo_pose_from_memory=fm,
                       pose_used_vs_rig_mm=float(np.linalg.norm(pose.P - state()["P"], axis=1).max() * 1e3) if False else None, pins_after_X_on_foot_L=pins_after_x, reset_vs_start=cmp(base, s_reset))
    # ---- all four markers on screen
    if want("s8"):
        yield from reset_pose(); yield from key('C')
        yield from place(N["hips"], 'P'); yield from place(N["hips"], 'O'); yield from place(N["neck"], 'L'); yield from place(N["neck"], 'J'); yield from place(N["head"], 'P'); yield from place(N["head"], 'J')
        yield from place(N["hand_R"], 'P'); yield from place(N["elbow_R"], 'O'); yield from place(N["chest"], 'L'); yield from place(N["foot_L"], 'P'); yield from place(N["foot_L"], 'O')
        yield from hover(N["hips"]); yield sleep(0.3); screenshot("%s_s8_markers.png" % KIND)
        T["s8"] = dict(pins={k: {a: (v[a] is not None if a in ("loc", "rot") else bool(v[a])) for a in v} for k, v in C.pins.items()})
        yield from key('C')
    # ---- auto key on: keys are made, one Ctrl+Z takes drag and keys away
    if want("s9"):
        yield from reset_pose(); yield from key('C'); ts = bpy.context.scene.tool_settings; k0 = R.count_keys(); ts.use_keyframe_insert_auto = True
        before_ak = state()
        yield from drag(N["hand_R"], [("up", 0.25)], label="s9 drag with auto key on"); k1 = R.count_keys(); ts.use_keyframe_insert_auto = False
        yield from key('Z', None, ctrl=True); yield sleep(0.6); k2 = R.count_keys()
        T["s9"] = dict(keys_before=k0, keys_after_drag_autokey_on=k1, keys_after_ctrl_z=k2, keyed_channels_reported=RES[-1]["result"]["keyed_channels"] if RES[-1]["result"] else None, pose_after_undo_vs_before=cmp(before_ak, state()))
        R.rebind(); R.clear_animation(); yield from reset_pose()
    # ---- coalescing: a burst of mouse moves
    if want("s7"):
        yield from reset_pose(); yield from key('C')
        r = yield from drag(N["hand_R"], [("up", 0.3), ("right", 0.1)], n=20, burst=True, label="burst: 80 mouse moves sent at once, nothing pinned (reachable target)")
        T["burst"] = dict(mouse_moves=r["events"], solved=r["solved"], final_miss_mm=r["miss_mm"], worst_step_ms=r["step_worst_ms"])
        yield from reset_pose(); yield from key('C')
    # step times
    allt = [t for r in RES for t in r["_times"]]
    OUT["step_ms"] = dict(median=float(np.median(allt)) if allt else None, worst=float(max(allt)) if allt else None, n=len(allt))
    OUT["autokey_off_keys"] = R.count_keys(); OUT["drags"] = [{k: v for k, v in r.items() if k != "_times"} for r in RES]
    screenshot("%s_99_end.png" % KIND)
    log("script finished")

GEN = script(); ST = dict(until=None, deadline=0.0, wake=0.0, done=False)
def finish():
    try: pp.dumpj(os.path.join(RESDIR, "win_%s.json" % KIND), OUT)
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
    try: pp.dumpj(os.path.join(RESDIR, "win_%s.json" % KIND), OUT)
    except Exception: pass
    bpy.ops.wm.quit_blender(); return None

bpy.app.timers.register(tick, first_interval=2.0, persistent=True)
bpy.app.timers.register(watchdog, first_interval=500.0, persistent=True)
