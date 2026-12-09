"""Window part (v2): scripted drags with simulated events. Started by launch_window.ps1 as
bforartists --factory-startup --enable-event-simulate -p 100 100 1280 800 -t 1 <rig file> --python drag_run.py -- <map.json> <results dir> <screens dir> <tmp dir> <part> [preset]
parts: main  = corrected clock (light mesh), write modes, change report, undo steps per drag, selection
       heavy = the same drag on a baked plain mesh with only the Armature modifier at about 170k and 680k vertices
Everything is driven from an app timer (a generator that yields waits). A watchdog timer quits after 500 s (the launcher stops the PID at 570 s)."""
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
PART = A[4] if len(A) > 4 else "main"
PRESET = A[5] if len(A) > 5 else None
os.makedirs(RESDIR, exist_ok=True); os.makedirs(SCRDIR, exist_ok=True)
OUT = {"info": dict(blender=bpy.app.version_string, build=str(bpy.app.build_hash), part=PART, preset=PRESET or pp.DEFAULT_PRESET)}
perf = time.perf_counter
LOG = open(os.path.join(TMP, "drag_run_%s.log" % PART), "w")
def log(*a):
    s = " ".join(str(x) for x in a); LOG.write(s + "\n"); LOG.flush(); print(s, flush=True)

def win_area():
    wm = bpy.context.window_manager; win = wm.windows[0]
    for a in win.screen.areas:
        if a.type == 'VIEW_3D':
            r = [r for r in a.regions if r.type == 'WINDOW'][0]
            return win, a, r, a.spaces.active
    raise RuntimeError("no 3D view")

def ovr():
    win, a, r, sp = win_area(); return bpy.context.temp_override(window=win, area=a, region=r)

def screenshot(name):
    win, a, r, sp = win_area()
    try:
        with ovr(): bpy.ops.screen.screenshot(filepath=os.path.join(SCRDIR, name))
    except Exception as e: log("screenshot failed", name, repr(e))

def to_window(pos3):
    win, a, r, sp = win_area(); p2 = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, Vector(pos3))
    return (int(r.x + p2.x), int(r.y + p2.y))

def until(fn, timeout=3.0): return ("until", fn, timeout)
def sleep(s): return ("sleep", s)
def send(type_, value, x, y): bpy.context.window_manager.windows[0].event_simulate(type=type_, value=value, x=x, y=y)
def sm(t): return t * t * (3 - 2 * t)
def first_after(lst, t):
    for v in lst:
        if v > t: return v
    return None

def jstate():
    R = CTX.R; R.rebind(); return R.joint_world()

def cmp(a, b):
    R = CTX.R; d = np.linalg.norm(a[0] - b[0], axis=1) * 1e3
    ang = max(pp.rot_angle_deg(a[1][i], b[1][i]) for i in range(R.S.N) if not R.S.is_end[i])
    return dict(mm=float(d.max()), worst=R.S.names[int(d.argmax())], deg=float(ang))

def sel_state():
    vl = bpy.context.view_layer
    return dict(active=vl.objects.active.name if vl.objects.active else None, selected=sorted(o.name for o in vl.objects if o.select_get()))

def redraw_wait():
    win, a, r, sp = win_area(); n = len(CTX.post); a.tag_redraw()
    return until(lambda: len(CTX.post) > n, 2.0)

def one_drag(label, joint_id, path_px, nmoves, press_x=None):
    """generator; result in CTX.result. Clock: handler start to the first POST_PIXEL draw callback after the handler ended"""
    R = CTX.R; R.rebind(); S = R.S
    pre = R.joint_world(); sel0 = sel_state()
    res = dict(label=label, joint=joint_id, nmoves=nmoves, variant=CTX.variant, mode=CTX.mode)
    P0 = (CTX.mem[0].P if (CTX.memory and CTX.mem is not None) else pre[0])
    x0, y0 = to_window(pre[0][S.idx[joint_id]])
    send('MOUSEMOVE', 'NOTHING', x0, y0); yield sleep(0.12)
    CTX.handler_flag = False
    send('LEFTMOUSE', 'PRESS', x0, y0)
    yield until(lambda: CTX.active, 2.0)
    res["press_started_operator"] = bool(CTX.active)
    if not CTX.active:
        res["failed"] = "operator did not start from the simulated press"; OUT.setdefault("failures", []).append(res["failed"] + " " + label)
        CTX.result = res; yield "done"; return
    res["press"] = CTX.last_press; res["read_at_press_vs_rig_mm"] = float(np.linalg.norm(CTX.pose.P - pre[0], axis=1).max() * 1e3)
    recs = []; x = x0; y = y0
    for k in range(1, nmoves + 1):
        t = sm(k / nmoves); x = int(x0 + path_px[0] * t); y = int(y0 + path_px[1] * t)
        if nmoves <= 3: x, y = x0, y0
        CTX.handler_flag = False; n_log = len(CTX.log); CTX.t_sent = perf(); t_s = CTX.t_sent; n_pre = len(CTX.pre)
        send('MOUSEMOVE', 'NOTHING', x, y)
        yield until(lambda: len(CTX.log) > n_log and first_after(CTX.post, CTX.log[-1]["t_handler"] + CTX.log[-1]["handler_ms"] / 1e3) is not None, 2.0)
        L = CTX.log[-1] if len(CTX.log) > n_log else None; rec = dict(k=k)
        if L:
            t_h0 = L["t_handler"]; t_h1 = t_h0 + L["handler_ms"] / 1e3
            tp = first_after(CTX.post, t_h1); tpre = first_after(CTX.pre, t_h1)
            rec.update(deliver_ms=(t_h0 - t_s) * 1e3, handler_ms=L["handler_ms"], solve_ms=L["solve_ms"], write_ms=L["write_ms"], update_ms=L["update_ms"], iters=L["iters"],
                       handler_end_to_pre_view_ms=None if tpre is None else (tpre - t_h1) * 1e3,
                       handler_end_to_post_pixel_ms=None if tp is None else (tp - t_h1) * 1e3,
                       handler_start_to_post_pixel_ms=None if tp is None else (tp - t_h0) * 1e3,
                       stale_draw_before_handler=bool(first_after(CTX.post, t_s) is not None and first_after(CTX.post, t_s) < t_h0))
        recs.append(rec)
        if k == 1: res["first_move_vs_before"] = cmp(jstate(), pre)
    res["moves"] = recs
    send('LEFTMOUSE', 'RELEASE', x, y)
    yield until(lambda: not CTX.active, 3.0)
    res["release"] = CTX.release
    yield sleep(0.15)
    post = jstate()
    res["after_vs_before"] = cmp(post, pre)
    dist, ang = CTX.R.shift(CTX.pose)
    res["fit_joint_max_mm"] = float(dist.max() * 1e3)
    res["pins_held_mm"] = [float(np.linalg.norm(post[0][j] - pre[0][j]) * 1e3) for j in [R.S.idx[jn] for pid in R.map["pins"]["default"] for jn in R.map["pins"]["parts"][pid] if R.part_of(S.names[R.S.idx[joint_id]]) != pid]]
    res["selection_before"] = sel0; res["selection_after"] = sel_state()
    res["_pre"] = pre; res["_post"] = post
    CTX.result = res
    yield "done"

def run(g):
    for it in g:
        if it == "done": break
        yield it

def summ(res):
    ms = res.get("moves", []); out = {k: v for k, v in res.items() if not k.startswith("_") and k != "moves"}
    for key in ("deliver_ms", "handler_ms", "solve_ms", "write_ms", "update_ms", "handler_end_to_pre_view_ms", "handler_end_to_post_pixel_ms", "handler_start_to_post_pixel_ms", "iters"):
        a = np.array([m[key] for m in ms if m.get(key) is not None], float)
        if len(a): out[key] = dict(median=float(np.median(a)), p95=float(np.percentile(a, 95)), max=float(a.max()))
    out["stale_draws_before_handler"] = int(sum(1 for m in ms if m.get("stale_draw_before_handler"))); out["n_moves"] = len(ms)
    out["moves_raw"] = [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in m.items()} for m in ms]
    return out

def do_op(op):
    with ovr():
        t0 = perf(); r = op(); t1 = perf()
    return str(r), (t1 - t0) * 1e3

def setup_view():
    win, area, region, space = win_area()
    rig_name = json.load(open(MAP))["armature"]
    for ob in bpy.data.objects:
        if ob.type == 'ARMATURE' and ob.name != rig_name:
            try: ob.hide_set(True)
            except Exception: pass
    space.shading.type = 'SOLID'; space.overlay.show_bones = False; space.overlay.show_extras = False
    rv3d = space.region_3d; rv3d.view_perspective = 'PERSP'
    rv3d.view_location = (4.5, 8.0, 0.95); rv3d.view_distance = 4.6
    rv3d.view_rotation = Euler((math.radians(84), 0, math.radians(18)), 'XYZ').to_quaternion()
    bpy.context.scene.tool_settings.use_keyframe_insert_auto = True
    bpy.context.scene.frame_set(1)

def script():
    for i in range(4):
        send('MOUSEMOVE', 'NOTHING', 30 + 40 * i, 20 + 400 * (i % 2)); yield sleep(0.3)
        send('ESC', 'PRESS', 640, 30); send('ESC', 'RELEASE', 640, 30); yield sleep(0.5)
    win, area, region, space = win_area()
    import gpu
    OUT["info"]["gpu"] = gpu.platform.renderer_get(); OUT["info"]["backend"] = gpu.platform.backend_type_get(); OUT["info"]["threads_arg"] = "-t 1"
    setup_view()
    drag_op.init(MAP, TMP, preset=PRESET)
    R = CTX.R; S = R.S
    mesh = bpy.data.objects[R.map["meshes"][0]]
    OUT["info"]["mesh_modifiers"] = [(m.name, m.type, m.show_viewport) for m in mesh.modifiers]
    OUT["info"]["mesh_verts"] = len(mesh.data.vertices); OUT["info"]["gpu_subdivision_pref"] = bool(getattr(bpy.context.preferences.system, "use_gpu_subdivision", False))
    with ovr(): reg = drag_op.register(use_tool=True)
    with ovr():
        try: bpy.ops.wm.tool_set_by_id(name="puppet.tool")
        except Exception as e: reg["tool_set_error"] = repr(e)
    OUT["info"]["registration"] = reg
    def reset_state(switch_mode):
        R.rebind(); R.clear_animation(); R.reset_pose(switch_mode); CTX.mem = None; CTX.pose = None
        bpy.ops.ed.undo_push(message="puppet reset")
    reset_state("fk"); yield sleep(0.5); yield redraw_wait(); yield sleep(0.3)
    OUT["info"]["area_px"] = (area.width, area.height); OUT["info"]["window_px"] = (win.width, win.height)
    screenshot("00_before.png")

    if PART == "main":
        base = []
        for i in range(20):
            n = len(CTX.post); t0 = perf(); area.tag_redraw()
            yield until(lambda: len(CTX.post) > n, 2.0); base.append((perf() - t0) * 1e3)
        OUT["redraw_only_ms"] = dict(median=float(np.median(base)), p95=float(np.percentile(base, 95)), max=float(np.max(base)), n=len(base))
        # ---- clock runs
        runs = [("a_fk", "a", "fk", "fk", "hand_R", (80, 90)), ("a_ik", "a", "ik", "ik", "hand_R", (80, 90)), ("b_fk", "b", "fk", "fk", "hand_R", (80, 90)),
                ("a_fk_hips", "a", "fk", "fk", "hips", (0, -80)), ("a_keep_fk", "a", "keep", "fk", "hand_R", (80, 90))]
        for label, variant, mode, sw, jn, path in runs:
            reset_state(sw); CTX.variant = variant; CTX.mode = mode; yield sleep(0.3)
            yield from run(one_drag(label, jn, path, 40))
            OUT[label] = summ(CTX.result); screenshot("%s_after.png" % label)
            log(label, json.dumps({k: v for k, v in OUT[label].items() if k not in ("moves_raw",)}, default=str)[:700])
        CTX.variant = "a"
        # legacy solver for the cost of the solver itself
        reset_state("fk"); CTX.mode = "fk"; CTX.solver = R.make_solver("legacy"); yield sleep(0.3)
        yield from run(one_drag("a_fk_legacy_solver", "hand_R", (80, 90), 40)); OUT["a_fk_legacy_solver"] = summ(CTX.result); CTX.solver = R.make_solver(PRESET)
        # ---- R7: undo steps per drag, selection, with the tool keymap
        U = {}
        def undo_map(tag, n_drags=3):
            drags = [("hand_R", (80, 90)), ("hips", (0, -70)), ("hand_L", (-60, 60))][:n_drags]
            steps = [jstate()]; sels = [sel_state()]
            for jn, path in drags:
                yield from run(one_drag("U_" + jn, jn, path, 20)); steps.append(jstate()); sels.append(sel_state())
            names = ["start"] + ["after drag %d" % (i + 1) for i in range(n_drags)]; res = []
            for k in range(n_drags + 3):
                try: r, ms = do_op(lambda: bpy.ops.ed.undo())
                except Exception as e: res.append(dict(undo=k + 1, failed=str(e)[:80])); continue
                yield sleep(0.3); st = jstate(); d = [cmp(st, x)["mm"] for x in steps]
                res.append(dict(undo=k + 1, ms=ms, matches=[names[i] for i, v in enumerate(d) if v < 0.01], dist_to_states_mm=[round(v, 1) for v in d], selection=sel_state()))
            # steps that changed nothing among the undos needed to get back to the start
            first_start = next((r["undo"] for r in res if "start" in r.get("matches", [])), None)
            U[tag] = dict(n_drags=n_drags, undo_presses_to_reach_start=first_start, expected=n_drags, extra_undo_steps=None if first_start is None else first_start - n_drags,
                          selection_after_each_drag=sels, steps=res)
            log("undo", tag, json.dumps(U[tag], default=str)[:900])
        reset_state("fk"); CTX.mode = "fk"; CTX.variant = "a"; yield sleep(0.3)
        yield from undo_map("tool_keymap")
        # the same with the add-on keymap only (what v1 did): the select tool sees the press first
        with ovr():
            try: bpy.utils.unregister_tool(drag_op.PuppetTool)
            except Exception as e: U["unregister_error"] = repr(e)
        kc = bpy.context.window_manager.keyconfigs.addon; km = kc.keymaps.new(name='3D View', space_type='VIEW_3D'); kmi = km.keymap_items.new('puppet.drag', 'LEFTMOUSE', 'PRESS')
        for tool_id in ("builtin.select", "builtin.select_box"):
            with ovr():
                try: bpy.ops.wm.tool_set_by_id(name=tool_id)
                except Exception as e: U["tool_set_error_" + tool_id] = repr(e)
            reset_state("fk"); yield sleep(0.3)
            U["active_tool_" + tool_id] = None
            yield from undo_map("addon_keymap_only_with_" + tool_id)
        km.keymap_items.remove(kmi)
        with ovr():
            bpy.utils.register_tool(drag_op.PuppetTool, after={"builtin.select_box"}, separator=False, group=False); bpy.ops.wm.tool_set_by_id(name="puppet.tool")
        OUT["undo_steps"] = U
        # ---- R7: write modes and what the tool changed besides the controls
        W = {}
        for case, rig_state, mode in (("rig FK, tool keep", "fk", "keep"), ("rig IK, tool keep", "ik", "keep"), ("rig IK, tool fk", "ik", "fk"), ("rig FK, tool ik", "fk", "ik")):
            reset_state(rig_state); CTX.mode = mode; CTX.variant = "a"; yield sleep(0.3)
            yield from run(one_drag("W_" + case, "hand_R", (80, 90), 25)); r = CTX.result
            W[case] = dict(press=r.get("press"), first_move=r.get("first_move_vs_before"), after=r.get("after_vs_before"), keyed_channels=(r.get("release") or {}).get("keyed_channels"),
                           controls_written=(r.get("release") or {}).get("controls_written"), flipped_switches=(r.get("release") or {}).get("flipped_switches"),
                           changes_besides_controls=(r.get("release") or {}).get("changes_besides_controls"), selection_after=r.get("selection_after"), pins_held_mm=r.get("pins_held_mm"))
            log("write mode", case, json.dumps(W[case], default=str)[:600])
        OUT["write_modes"] = W
        # ---- remembered pose vs re-read: undo after a drag, then a drag again
        reset_state("fk"); CTX.mode = "fk"; CTX.memory = True; yield sleep(0.3)
        yield from run(one_drag("M1", "hand_R", (80, 90), 25)); m1 = CTX.result
        do_op(lambda: bpy.ops.ed.undo()); yield sleep(0.3)
        yield from run(one_drag("M2_after_undo", "hand_R", (0, 0), 2)); m2 = CTX.result
        OUT["memory_after_undo"] = dict(press=m2.get("press"), read_at_press_vs_rig_mm=m2.get("read_at_press_vs_rig_mm"), first_move=m2.get("first_move_vs_before"), after=m2.get("after_vs_before"))
        log("memory after undo", OUT["memory_after_undo"])
        reset_state("fk"); yield sleep(0.2)
        screenshot("99_end.png")

    if PART == "heavy":
        for level in (4, 5):
            reset_state("fk"); CTX.mode = "fk"; CTX.variant = "a"
            mesh = bpy.data.objects[R.map["meshes"][0]]
            new, old, removed, nv = pp.bake_dense_mesh(mesh, level); new_name = new.name; old_name = old.name
            bpy.context.view_layer.update(); R.rebind(); yield sleep(1.0); yield redraw_wait(); yield sleep(0.3)
            OUT["heavy_%d" % nv] = dict(level=level, removed_modifiers=removed, modifiers=[(m.name, m.type) for m in bpy.data.objects[R.map["meshes"][0]].modifiers])
            R.rebind(); t0 = perf(); R.update(); OUT["heavy_%d" % nv]["one_update_ms"] = (perf() - t0) * 1e3
            for variant in ("a", "b"):
                reset_state("fk"); CTX.variant = variant; CTX.mode = "fk"; yield sleep(0.5)
                yield from run(one_drag("heavy_%d_%s" % (nv, variant), "hand_R", (80, 90), 30))
                OUT["heavy_%d" % nv][variant] = summ(CTX.result)
                log("heavy", nv, variant, json.dumps({k: v for k, v in OUT["heavy_%d" % nv][variant].items() if k != "moves_raw"}, default=str)[:600])
                if variant == "a":
                    r_, ms = do_op(lambda: bpy.ops.ed.undo()); OUT["heavy_%d" % nv]["undo_ms"] = ms; yield sleep(0.3)
                    r_, ms = do_op(lambda: bpy.ops.ed.redo()); OUT["heavy_%d" % nv]["redo_ms"] = ms; yield sleep(0.3)
            screenshot("heavy_%d.png" % nv)
            R.rebind(); ob_ = bpy.data.objects[R.map["meshes"][0]]
            ob_.data = bpy.data.meshes[old_name]
            try: bpy.data.meshes.remove(bpy.data.meshes[new_name])
            except Exception as e: log("could not remove baked mesh", repr(e))
            yield sleep(0.3)
    log("script finished")

GEN = script(); ST = dict(until=None, deadline=0.0, wake=0.0, done=False)
def finish():
    try: pp.dumpj(os.path.join(RESDIR, "part2_window_%s.json" % PART), OUT)
    except Exception as e: log("dump failed", repr(e))
    bpy.ops.wm.quit_blender()

def tick():
    if ST["done"]: return None
    now = perf()
    try:
        if ST["until"] is not None:
            if ST["until"](): ST["until"] = None
            elif now > ST["deadline"]: OUT.setdefault("timeouts", 0); OUT["timeouts"] += 1; ST["until"] = None
            else: return 0.0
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
    try: pp.dumpj(os.path.join(RESDIR, "part2_window_%s.json" % PART), OUT)
    except Exception: pass
    bpy.ops.wm.quit_blender(); return None

bpy.app.timers.register(tick, first_interval=2.0, persistent=True)
bpy.app.timers.register(watchdog, first_interval=500.0, persistent=True)
