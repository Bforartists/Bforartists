"""Window part: scripted drag with simulated events. Started as
bforartists --factory-startup --enable-event-simulate -p 100 100 1280 800 <rig file> --python drag_run.py -- <map.json> <results dir> <screens dir> <tmp dir>
Everything is driven from an app timer (a generator that yields waits). A watchdog timer quits after 500 s."""
import sys, os, time, json, math, traceback
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
from bpy_extras import view3d_utils
from mathutils import Vector, Euler
import puppet as pp
import drag_op
from drag_op import CTX

A = sys.argv[sys.argv.index("--") + 1:]
MAP, RESDIR, SCRDIR, TMP = A[0], A[1], A[2], A[3]
os.makedirs(RESDIR, exist_ok=True); os.makedirs(SCRDIR, exist_ok=True)
OUT = {"info": dict(blender=bpy.app.version_string, build=str(bpy.app.build_hash), gpu=None)}
perf = time.perf_counter
LOG = open(os.path.join(TMP, "drag_run.log"), "w")
def log(*a):
    s = " ".join(str(x) for x in a); LOG.write(s + "\n"); LOG.flush(); print(s, flush=True)

def win_area():
    wm = bpy.context.window_manager; win = wm.windows[0]
    for a in win.screen.areas:
        if a.type == 'VIEW_3D':
            r = [r for r in a.regions if r.type == 'WINDOW'][0]
            return win, a, r, a.spaces.active
    raise RuntimeError("no 3D view")

def screenshot(name):
    win, a, r, sp = win_area()
    path = os.path.join(SCRDIR, name)
    try:
        with bpy.context.temp_override(window=win, area=a, region=r):
            bpy.ops.screen.screenshot(filepath=path)
        return path
    except Exception as e:
        log("screenshot failed", name, repr(e)); return None

def to_window(pos3):
    win, a, r, sp = win_area(); rv3d = sp.region_3d
    p2 = view3d_utils.location_3d_to_region_2d(r, rv3d, Vector(pos3))
    return (int(r.x + p2.x), int(r.y + p2.y))

# ---------------------------------------------------------------- generator based script
def until(fn, timeout=3.0): return ("until", fn, timeout)
def sleep(s): return ("sleep", s)
TIMEOUTS = []

def send(type_, value, x, y, **kw):
    win = bpy.context.window_manager.windows[0]
    win.event_simulate(type=type_, value=value, x=x, y=y, **kw)

def redraw_wait(n=1):
    """tag a redraw and wait for n draw callbacks"""
    CTX.draw_flag = False
    win, a, r, sp = win_area(); a.tag_redraw()
    return until(lambda: CTX.draw_flag, 2.0)

def sm(t): return t * t * (3 - 2 * t)

def one_drag(label, variant, mode, nmoves, start_from, joint_id, path_px, shots=()):
    """press on a joint, nmoves simulated MOUSEMOVE events along path_px (dx, dy in pixels), release. Yields waits, returns result dict via CTX"""
    R = CTX.R; R.rebind(); S = R.S
    CTX.variant = variant; CTX.mode = mode; CTX.start_from = start_from
    P_pre, D_pre = R.joint_world()
    res = dict(label=label, variant=variant, mode=mode, start_from=start_from, nmoves=nmoves)
    pose0 = CTX.pose if (start_from == "memory" and CTX.pose is not None) else R.read_pose()[0]
    x0, y0 = to_window(pose0.P[S.idx[joint_id]])
    # cursor onto the joint, then press
    CTX.started_before = CTX.started
    send('MOUSEMOVE', 'NOTHING', x0, y0); yield sleep(0.15)
    CTX.handler_flag = False
    send('LEFTMOUSE', 'PRESS', x0, y0)
    yield until(lambda: CTX.active, 2.0)
    res["press_started_operator"] = bool(CTX.active)
    if not CTX.active:
        res["failed"] = "operator did not start from the simulated press"; OUT.setdefault("failures", []).append(res["failed"] + " " + label)
        CTX.result = res
        yield "abort"; return
    recs = []
    for k in range(1, nmoves + 1):
        t = sm(k / nmoves); x = int(x0 + path_px[0] * t); y = int(y0 + path_px[1] * t)
        CTX.handler_flag = False; CTX.draw_flag = False; CTX.t_sent = perf()
        send('MOUSEMOVE', 'NOTHING', x, y)
        t_s = CTX.t_sent
        yield until(lambda: CTX.handler_flag and CTX.draw_flag, 2.0)
        t_end = perf()
        ok = CTX.handler_flag and CTX.draw_flag
        L = CTX.log[-1] if CTX.log and CTX.log[-1]["t_sent"] == t_s else None
        recs.append(dict(k=k, delivered=bool(CTX.handler_flag), drawn=bool(CTX.draw_flag), total_ms=(t_end - t_s) * 1e3, to_draw_start_ms=(CTX.t_draw - t_s) * 1e3 if CTX.draw_flag else None,
                         **({kk: L[kk] for kk in ("deliver_ms", "solve_ms", "write_ms", "update_ms", "handler_ms", "iters")} if L else {})))
        if k == 1:
            P1, D1 = R.joint_world() if True else (None, None)
            dd = np.linalg.norm(P1 - P_pre, axis=1) * 1e3
            res["after_first_move_vs_before_mm_max"] = float(dd.max()); res["after_first_move_worst_joint"] = S.names[int(dd.argmax())]
        if k in shots:
            screenshot("%s_move%02d.png" % (label, k))
    res["moves"] = recs
    # release
    CTX.handler_flag = False; CTX.t_sent = perf()
    send('LEFTMOUSE', 'RELEASE', x, y)
    yield until(lambda: not CTX.active, 3.0)
    res["release"] = CTX.release
    yield sleep(0.2)
    yield redraw_wait()
    R.rebind()
    P_post, D_post = R.joint_world()
    res["rig_state_post"] = (P_post, D_post)
    res["rig_state_pre"] = (P_pre, D_pre)
    CTX.result = res
    yield "done"

def run_drag(label, **kw):
    """helper to drive one_drag as a sub generator and return its result"""
    g = one_drag(label, **kw)
    for item in g:
        if item == "done" or item == "abort": break
        yield item
    return CTX.result

def summarise(res):
    ms = res["moves"]
    def col(k): return np.array([m[k] for m in ms if m.get(k) is not None])
    d = dict(label=res["label"], variant=res["variant"], mode=res["mode"], n_moves=len(ms),
             delivered=int(sum(m["delivered"] for m in ms)), drawn=int(sum(m["drawn"] for m in ms)))
    for k in ("solve_ms", "write_ms", "update_ms", "handler_ms", "deliver_ms", "to_draw_start_ms", "total_ms"):
        a = col(k)
        if len(a): d[k] = dict(median=float(np.median(a)), mean=float(a.mean()), p95=float(np.percentile(a, 95)), max=float(a.max()))
    a = np.array([m["total_ms"] - m["deliver_ms"] for m in ms if m.get("deliver_ms") is not None])
    if len(a): d["total_minus_delivery_ms"] = dict(median=float(np.median(a)), mean=float(a.mean()), p95=float(np.percentile(a, 95)), max=float(a.max()))
    d["release"] = {k: v for k, v in (res.get("release") or {}).items()}
    d["moves_raw"] = [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in m.items()} for m in ms]
    return d

def compare_states(R, a, b):
    P1, D1 = a; P2, D2 = b
    d = np.linalg.norm(P1 - P2, axis=1) * 1e3
    ang = max(pp.rot_angle_deg(D1[i], D2[i]) for i in range(R.S.N) if not R.S.is_end[i])
    return dict(dist_mm_max=float(d.max()), angle_deg_max=float(ang))

def script():
    # close the first-run splash and the "scripts disabled" notice that block input
    for i in range(4):
        send('MOUSEMOVE', 'NOTHING', 30 + 40 * i, 20 + 400 * (i % 2)); yield sleep(0.3)
        send('ESC', 'PRESS', 640, 30); send('ESC', 'RELEASE', 640, 30); yield sleep(0.5)
    win, area, region, space = win_area()
    OUT["info"]["gpu"] = __import__("gpu").platform.renderer_get(); OUT["info"]["backend"] = __import__("gpu").platform.backend_type_get()
    # ---- setup of the scene for the window
    scene = bpy.context.scene
    rig_name = json.load(open(MAP))["armature"]
    for ob in bpy.data.objects:
        if ob.type == 'ARMATURE' and ob.name != rig_name:      # metarigs and other armatures out of the way
            try: ob.hide_set(True)
            except Exception: pass
    space.shading.type = 'SOLID'
    space.overlay.show_bones = False        # controls hidden: the user sees the character only
    space.overlay.show_extras = False
    rv3d = space.region_3d
    rv3d.view_perspective = 'PERSP'
    rv3d.view_location = (4.5, 8.0, 0.95); rv3d.view_distance = 4.6
    rv3d.view_rotation = Euler((math.radians(84), 0, math.radians(18)), 'XYZ').to_quaternion()
    scene.tool_settings.use_keyframe_insert_auto = True
    scene.frame_set(1)
    drag_op.init(MAP, TMP)
    drag_op.register()
    R = CTX.R
    R.reset_pose("fk")
    bpy.ops.ed.undo_push(message="puppet setup")
    yield sleep(0.5)
    yield redraw_wait(); yield sleep(0.3)
    OUT["info"]["area_px"] = (area.width, area.height); OUT["info"]["window_px"] = (win.width, win.height)
    screenshot("00_before.png")
    yield sleep(0.2)
    # ---- baseline: a redraw with nothing changed
    base = []
    for i in range(20):
        CTX.draw_flag = False; t0 = perf(); area.tag_redraw()
        yield until(lambda: CTX.draw_flag, 2.0)
        base.append((perf() - t0) * 1e3)
    OUT["redraw_only_ms"] = dict(median=float(np.median(base)), p95=float(np.percentile(base, 95)), max=float(np.max(base)), n=len(base))
    log("redraw only", OUT["redraw_only_ms"])
    # screen path of the drag: right hand moves toward the screen centre and up
    S = R.S
    # ---- (a) every move writes the rig; fk
    def reset_state(mode):
        R.rebind(); R.clear_animation(); R.reset_pose(mode); CTX.pose = None
        bpy.ops.ed.undo_push(message="puppet reset")
    runs = {}
    reset_state("fk")
    yield sleep(0.3)
    g = one_drag("a_fk", variant="a", mode="fk", nmoves=60, start_from="reread", joint_id="hand_R", path_px=(80, 90), shots=(30,))
    for it in g:
        if it in ("done", "abort"): break
        yield it
    res_a = CTX.result; runs["a_fk"] = res_a
    if "failed" in res_a:
        OUT["abort"] = res_a["failed"]; return
    screenshot("02_after_a_fk.png")
    OUT["a_fk"] = summarise(res_a); OUT["a_fk"]["first_move_vs_before_mm_max"] = res_a.get("after_first_move_vs_before_mm_max"); OUT["a_fk"]["first_move_worst_joint"] = res_a.get("after_first_move_worst_joint")
    log("a_fk", json.dumps(OUT["a_fk"])[:600])
    # ---- undo / redo of that drag
    R.rebind(); keys_post = R.count_keys(); P_post, D_post = res_a["rig_state_post"]; P_pre, D_pre = res_a["rig_state_pre"]
    ctrl_pre = None
    def do_op(op):
        with bpy.context.temp_override(window=win, area=area, region=region):
            t0 = perf(); r = op(); t1 = perf()
        return r, (t1 - t0) * 1e3
    r, ms_u = do_op(lambda: bpy.ops.ed.undo())
    yield redraw_wait(); R.rebind()
    st_u = pp.Rig.joint_world(R)
    und = dict(result=str(r), ms=ms_u, vs_pre_drag=compare_states(R, st_u, (P_pre, D_pre)), keys_after_undo=R.count_keys(), keys_after_drag=keys_post)
    r, ms_r = do_op(lambda: bpy.ops.ed.redo())
    yield redraw_wait(); R.rebind()
    st_r = R.joint_world()
    redo = dict(result=str(r), ms=ms_r, vs_post_drag=compare_states(R, st_r, (P_post, D_post)), keys_after_redo=R.count_keys())
    OUT["undo"] = und; OUT["redo"] = redo
    log("undo", und); log("redo", redo)
    # a second undo, then drag again from memory and from a fresh read
    r, ms_u2 = do_op(lambda: bpy.ops.ed.undo())
    yield redraw_wait(); R.rebind()
    OUT["undo_again_ms"] = ms_u2
    again = {}
    for start_from in ("memory", "reread"):
        R.rebind()
        g = one_drag("again_" + start_from, variant="a", mode="fk", nmoves=60, start_from=start_from, joint_id="hand_R", path_px=(80, 90))
        for it in g:
            if it in ("done", "abort"): break
            yield it
        rr = CTX.result
        again[start_from] = dict(after_first_move_vs_before_mm_max=rr.get("after_first_move_vs_before_mm_max"), first_move_worst_joint=rr.get("after_first_move_worst_joint"),
                                 final_vs_first_drag_final=compare_states(R, rr["rig_state_post"], res_a["rig_state_post"]),
                                 total_ms=summarise(rr).get("total_ms"))
        log("again", start_from, again[start_from])
        if start_from == "memory":
            r, _ = do_op(lambda: bpy.ops.ed.undo())
            yield redraw_wait(); R.rebind()
    OUT["drag_after_undo"] = again
    # ---- (b) rig written only on release, skeleton drawn as lines
    reset_state("fk"); yield sleep(0.3)
    g = one_drag("b_fk", variant="b", mode="fk", nmoves=60, start_from="reread", joint_id="hand_R", path_px=(80, 90), shots=(30,))
    for it in g:
        if it in ("done", "abort"): break
        yield it
    screenshot("03_after_b_fk.png")
    OUT["b_fk"] = summarise(CTX.result)
    log("b_fk", json.dumps(OUT["b_fk"])[:600])
    # ---- (a) with IK limbs
    reset_state("ik"); yield sleep(0.3)
    g = one_drag("a_ik", variant="a", mode="ik", nmoves=60, start_from="reread", joint_id="hand_R", path_px=(80, 90), shots=(30,))
    for it in g:
        if it in ("done", "abort"): break
        yield it
    OUT["a_ik"] = summarise(CTX.result)
    log("a_ik", json.dumps(OUT["a_ik"])[:600])
    # ---- (a) dragging the hips (the pinned feet stay)
    reset_state("fk"); yield sleep(0.3)
    g = one_drag("a_fk_hips", variant="a", mode="fk", nmoves=60, start_from="reread", joint_id="hips", path_px=(0, -80), shots=(30,))
    for it in g:
        if it in ("done", "abort"): break
        yield it
    OUT["a_fk_hips"] = summarise(CTX.result)
    screenshot("04_after_a_fk_hips.png")
    # ---- (a) again, solver without the posture prior (it needs fewer iterations)
    reset_state("fk"); yield sleep(0.3)
    CTX.solver = R.make_solver(mu=0.0)
    g = one_drag("a_fk_noprior", variant="a", mode="fk", nmoves=60, start_from="reread", joint_id="hand_R", path_px=(80, 90))
    for it in g:
        if it in ("done", "abort"): break
        yield it
    OUT["a_fk_no_posture_prior"] = summarise(CTX.result)
    CTX.solver = R.make_solver()
    OUT["scene_stats"] = dict(mesh_verts=int(sum(len(bpy.data.objects[m].data.vertices) for m in CTX.R.map["meshes"])), area_px=(area.width, area.height))
    log("script finished")

# ---------------------------------------------------------------- timer driver
GEN = script(); ST = dict(until=None, deadline=0.0, wake=0.0, done=False)
def finish():
    try:
        for k in ("a_fk", "b_fk", "a_ik", "a_fk_hips"): pass
        pp.dumpj(os.path.join(RESDIR, "part2_window.json"), OUT)
    except Exception as e:
        log("dump failed", repr(e))
    bpy.ops.wm.quit_blender()

def tick():
    if ST["done"]: return None
    now = perf()
    try:
        if ST["until"] is not None:
            if ST["until"]():
                ST["until"] = None
            elif now > ST["deadline"]:
                TIMEOUTS.append(now); ST["until"] = None
            else:
                return 0.0
        elif now < ST["wake"]:
            return 0.002
        req = next(GEN)
        if isinstance(req, tuple):
            if req[0] == "until": ST["until"] = req[1]; ST["deadline"] = perf() + req[2]
            elif req[0] == "sleep": ST["wake"] = perf() + req[1]
        return 0.0
    except StopIteration:
        ST["done"] = True; OUT["timeouts"] = len(TIMEOUTS); finish(); return None
    except Exception as e:
        log("ERROR", traceback.format_exc()); OUT["error"] = traceback.format_exc(); ST["done"] = True; finish(); return None

def watchdog():
    log("watchdog quit"); OUT["watchdog"] = True
    try: pp.dumpj(os.path.join(RESDIR, "part2_window.json"), OUT)
    except Exception: pass
    bpy.ops.wm.quit_blender(); return None

bpy.app.timers.register(tick, first_interval=2.0, persistent=True)
bpy.app.timers.register(watchdog, first_interval=500.0, persistent=True)
