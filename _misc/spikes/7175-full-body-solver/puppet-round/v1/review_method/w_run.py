"""Review window run (part 2 checks). Started through code_copy/launch_window.ps1 with -Script pointing here:
bforartists --factory-startup --enable-event-simulate -p 100 100 1280 800 <rig> --python w_run.py -- <map> <results dir> <screens dir> <tmp dir>
Uses the frozen modal operator (code_copy/drag_op.py) unchanged. Adds: a better clock (draw callbacks stamped AFTER the
operator handled the move), redraw cost by wm.redraw_timer, heavy meshes (Subdivision Surface placed before the Armature
modifier, in memory), and undo / re-read checks (frame change, hand edit, unrelated undo, redo, IK rig with FK tool).
Watchdog: quits after 540 s."""
import sys, os, time, json, math, traceback
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.join(HERE, "code_copy")
for p in (HERE, CODE, os.path.join(CODE, "solver")):
    if p not in sys.path: sys.path.insert(0, p)
import bpy
from bpy_extras import view3d_utils
from mathutils import Vector, Euler
import puppet as pp
import drag_op
from drag_op import CTX
import rv as RV

A = sys.argv[sys.argv.index("--") + 1:]
MAP, RESDIR, SCRDIR, TMP = A[0], A[1], A[2], A[3]
os.makedirs(RESDIR, exist_ok=True); os.makedirs(SCRDIR, exist_ok=True)
OUT = {"info": dict(blender=bpy.app.version_string)}
perf = time.perf_counter
LOG = open(os.path.join(TMP, "w_run.log"), "w")
def log(*a):
    s = " ".join(str(x) for x in a); LOG.write(s + "\n"); LOG.flush(); print(s, flush=True)

POST = []; PRE = []
def _post(): POST.append(perf())
def _pre(): PRE.append(perf())
bpy.types.SpaceView3D.draw_handler_add(_post, (), 'WINDOW', 'POST_PIXEL')
bpy.types.SpaceView3D.draw_handler_add(_pre, (), 'WINDOW', 'PRE_VIEW')

def win_area():
    win = bpy.context.window_manager.windows[0]
    for a in win.screen.areas:
        if a.type == 'VIEW_3D':
            r = [r for r in a.regions if r.type == 'WINDOW'][0]
            return win, a, r, a.spaces.active
    raise RuntimeError("no 3D view")

def screenshot(name):
    win, a, r, sp = win_area()
    try:
        with bpy.context.temp_override(window=win, area=a, region=r):
            bpy.ops.screen.screenshot(filepath=os.path.join(SCRDIR, name))
    except Exception as e: log("screenshot failed", repr(e))

def to_window(pos3):
    win, a, r, sp = win_area()
    p2 = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, Vector(pos3))
    return (int(r.x + p2.x), int(r.y + p2.y))

def until(fn, t=3.0): return ("until", fn, t)
def sleep(s): return ("sleep", s)
def send(type_, value, x, y):
    bpy.context.window_manager.windows[0].event_simulate(type=type_, value=value, x=x, y=y)

def first_after(lst, t):
    for v in lst:
        if v > t: return v
    return None

def sm(t): return t * t * (3 - 2 * t)

def jstate():
    R = CTX.R; R.rebind(); return R.joint_world()

def cmp(a, b):
    R = CTX.R; d = np.linalg.norm(a[0] - b[0], axis=1) * 1e3
    ang = max(pp.rot_angle_deg(a[1][i], b[1][i]) for i in range(R.S.N) if not R.S.is_end[i])
    return dict(mm=float(d.max()), worst=R.S.names[int(d.argmax())], deg=float(ang))

def one_drag(label, joint_id, path_px, nmoves, press_prior=False):
    """generator; result in CTX.result"""
    R = CTX.R; R.rebind(); S = R.S
    pre = R.joint_world()
    res = dict(label=label, joint=joint_id, nmoves=nmoves, press_prior=press_prior)
    x0, y0 = to_window(pre[0][S.idx[joint_id]])
    send('MOUSEMOVE', 'NOTHING', x0, y0); yield sleep(0.12)
    CTX.handler_flag = False
    send('LEFTMOUSE', 'PRESS', x0, y0)
    yield until(lambda: CTX.active, 2.0)
    if not CTX.active:
        res["failed"] = "operator did not start"; CTX.result = res; yield "done"; return
    res["picked"] = S.names[CTX.R.S.idx[joint_id]] if True else None
    # what the operator read at press, against the rig as evaluated now
    d = np.linalg.norm(CTX.pose.P - pre[0], axis=1) * 1e3
    res["read_at_press_vs_rig_mm"] = float(d.max())
    if press_prior:
        CTX.solver.ref = CTX.pose.rv.copy()
    recs = []
    x = x0; y = y0
    for k in range(1, nmoves + 1):
        t = sm(k / nmoves); x = int(x0 + path_px[0] * t); y = int(y0 + path_px[1] * t)
        if nmoves <= 3: x, y = x0, y0          # zero-length moves
        CTX.handler_flag = False; n_log = len(CTX.log); CTX.t_sent = perf(); t_s = CTX.t_sent
        send('MOUSEMOVE', 'NOTHING', x, y)
        yield until(lambda: len(CTX.log) > n_log and first_after(POST, CTX.log[-1]["t_handler"] + CTX.log[-1]["handler_ms"] / 1e3) is not None, 2.0)
        L = CTX.log[-1] if len(CTX.log) > n_log else None
        rec = dict(k=k)
        if L:
            t_h0 = L["t_handler"]; t_h1 = t_h0 + L["handler_ms"] / 1e3
            tp = first_after(POST, t_h1); tpre = first_after(PRE, t_h1)
            rec.update(deliver_ms=(t_h0 - t_s) * 1e3, handler_ms=L["handler_ms"], solve_ms=L["solve_ms"], write_ms=L["write_ms"], update_ms=L["update_ms"], iters=L["iters"],
                       handler_end_to_pre_view_ms=None if tpre is None else (tpre - t_h1) * 1e3,
                       handler_end_to_post_pixel_ms=None if tp is None else (tp - t_h1) * 1e3,
                       handler_start_to_post_pixel_ms=None if tp is None else (tp - t_h0) * 1e3,
                       sent_to_post_pixel_ms=None if tp is None else (tp - t_s) * 1e3,
                       stale_draw_before_handler=bool(first_after(POST, t_s) is not None and first_after(POST, t_s) < t_h0))
        recs.append(rec)
        if k == 1:
            res["first_move_vs_before"] = cmp(jstate(), pre)
    res["moves"] = recs
    send('LEFTMOUSE', 'RELEASE', x, y)
    yield until(lambda: not CTX.active, 3.0)
    res["release"] = CTX.release
    yield sleep(0.15)
    post = jstate()
    res["after_vs_before"] = cmp(post, pre)
    dist, ang = CTX.R.shift(CTX.pose)
    res["fit_joint_max_mm"] = float(dist.max() * 1e3)
    res["_pre"] = pre; res["_post"] = post
    CTX.result = res
    yield "done"

def run(g):
    for it in g:
        if it == "done": break
        yield it

def summ(res):
    ms = res.get("moves", [])
    out = {k: v for k, v in res.items() if not k.startswith("_") and k != "moves"}
    for key in ("deliver_ms", "handler_ms", "solve_ms", "write_ms", "update_ms", "handler_end_to_pre_view_ms", "handler_end_to_post_pixel_ms", "handler_start_to_post_pixel_ms", "sent_to_post_pixel_ms", "iters"):
        a = np.array([m[key] for m in ms if m.get(key) is not None], float)
        if len(a): out[key] = dict(median=float(np.median(a)), p95=float(np.percentile(a, 95)), max=float(a.max()))
    out["stale_draws_before_handler"] = int(sum(1 for m in ms if m.get("stale_draw_before_handler")))
    out["moves_raw"] = ms
    return out

def redraw_cost(tag):
    win, a, r, sp = win_area(); out = {}
    for typ, n in (("DRAW", 20), ("DRAW_WIN_SWAP", 20)):
        with bpy.context.temp_override(window=win, area=a, region=r):
            t0 = perf(); bpy.ops.wm.redraw_timer(type=typ, iterations=n); t1 = perf()
        out[typ] = (t1 - t0) * 1e3 / n
    log("redraw cost", tag, out); return out

def keys_at(frame):
    R = CTX.R; R.rebind(); ad = R.ob.animation_data; vals = {}
    if not ad or not ad.action: return vals
    for layer in ad.action.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                for fc in cb.fcurves:
                    for kp in fc.keyframe_points:
                        if abs(kp.co.x - frame) < 1e-6: vals[(fc.data_path, fc.array_index)] = kp.co.y
    return vals

def key_diff(a, b):
    ks = set(a) | set(b)
    miss = sum(1 for k in ks if (k in a) != (k in b))
    dv = max([abs(a[k] - b[k]) for k in ks if k in a and k in b] or [0.0])
    return dict(n_a=len(a), n_b=len(b), missing=miss, max_value_diff=float(dv))

def do_op(op):
    win, a, r, sp = win_area()
    with bpy.context.temp_override(window=win, area=a, region=r):
        t0 = perf(); res = op(); t1 = perf()
    return str(res), (t1 - t0) * 1e3

def script():
    for i in range(4):
        send('MOUSEMOVE', 'NOTHING', 30 + 40 * i, 20 + 400 * (i % 2)); yield sleep(0.3)
        send('ESC', 'PRESS', 640, 30); send('ESC', 'RELEASE', 640, 30); yield sleep(0.4)
    win, area, region, space = win_area()
    import gpu
    OUT["info"]["gpu"] = gpu.platform.renderer_get(); OUT["info"]["backend"] = gpu.platform.backend_type_get()
    scene = bpy.context.scene
    rig_name = json.load(open(MAP))["armature"]
    for ob in bpy.data.objects:
        if ob.type == 'ARMATURE' and ob.name != rig_name:
            try: ob.hide_set(True)
            except Exception: pass
    space.shading.type = 'SOLID'; space.overlay.show_bones = False; space.overlay.show_extras = False
    rv3d = space.region_3d; rv3d.view_perspective = 'PERSP'
    rv3d.view_location = (4.5, 8.0, 0.95); rv3d.view_distance = 4.6
    rv3d.view_rotation = Euler((math.radians(84), 0, math.radians(18)), 'XYZ').to_quaternion()
    scene.tool_settings.use_keyframe_insert_auto = True
    bpy.context.scene.frame_set(1)
    drag_op.init(MAP, TMP); drag_op.register()
    R = CTX.R; S = R.S
    mesh = bpy.data.objects[R.map["meshes"][0]]
    OUT["info"]["mesh_modifiers"] = [(m.name, m.type) for m in mesh.modifiers]
    OUT["info"]["prefs_gpu_subdivision"] = bool(getattr(bpy.context.preferences.system, "use_gpu_subdivision", None))
    def reset(mode="fk"):
        R.rebind(); R.clear_animation(); R.reset_pose(mode); CTX.pose = None; CTX.mode = mode
        bpy.ops.ed.undo_push(message="review reset")
    reset("fk"); yield sleep(0.4)
    screenshot("r00_before.png")
    OUT["redraw_light"] = redraw_cost("light")
    CTX.variant = "a"; CTX.start_from = "reread"; CTX.mode = "fk"
    # ---------------- T: timing, light mesh, variant a and b
    for variant in ("a", "b"):
        reset("fk"); CTX.variant = variant; yield sleep(0.3)
        yield from run(one_drag("light_%s" % variant, "hand_R", (80, 90), 40))
        OUT["light_%s" % variant] = summ(CTX.result); log("light", variant, json.dumps({k: v for k, v in OUT["light_%s" % variant].items() if k != "moves_raw"})[:900])
    CTX.variant = "a"
    # ---------------- U: undo / re-read (light mesh, FK, auto-key on)
    U = {}
    reset("fk"); yield sleep(0.3)
    yield from run(one_drag("U1", "hand_R", (80, 90), 30)); d1 = CTX.result
    k1 = keys_at(1); n1 = R.count_keys() if True else 0
    U["U1_drag"] = dict(first_move=d1.get("first_move_vs_before"), read_at_press=d1.get("read_at_press_vs_rig_mm"), keys=n1)
    r, ms = do_op(lambda: bpy.ops.ed.undo()); yield sleep(0.2); st = jstate()
    U["U1_undo"] = dict(ms=ms, vs_pre=cmp(st, d1["_pre"]), keys=CTX.R.count_keys())
    r, ms = do_op(lambda: bpy.ops.ed.redo()); yield sleep(0.2); st = jstate()
    U["U1_redo"] = dict(ms=ms, vs_post=cmp(st, d1["_post"]), keys=CTX.R.count_keys(), keys_equal=key_diff(keys_at(1), k1))
    # U5: drag again right after redo (re-read at press)
    yield from run(one_drag("U5_after_redo_zero", "hand_R", (0, 0), 2))
    U["U5_after_redo_zero_drag"] = dict(read_at_press=CTX.result.get("read_at_press_vs_rig_mm"), first_move=CTX.result.get("first_move_vs_before"), after=CTX.result.get("after_vs_before"))
    # U2: frame change. Frame 20: drag the hips down (keys at 20). Go to frame 10 (in between) and touch the hand (zero-length)
    bpy.context.scene.frame_set(20); yield sleep(0.2)
    yield from run(one_drag("U2_hips_f20", "hips", (0, -70), 30))
    k20 = keys_at(20); post20 = CTX.result["_post"]
    bpy.context.scene.frame_set(10); yield sleep(0.2)
    for pp_ in (False, True):
        if pp_: CTX.solver = RV.make_ref_solver(CTX.R)
        else: CTX.solver = CTX.R.make_solver()
        st0 = jstate()
        yield from run(one_drag("U2_touch_f10", "hand_R", (0, 0), 2, press_prior=pp_))
        U["U2_frame10_touch_hand_" + ("press_prior" if pp_ else "rest_prior")] = dict(read_at_press=CTX.result.get("read_at_press_vs_rig_mm"), first_move=CTX.result.get("first_move_vs_before"),
                                                                                    after=CTX.result.get("after_vs_before"), fit_joint_max_mm=CTX.result.get("fit_joint_max_mm"))
        r, ms = do_op(lambda: bpy.ops.ed.undo()); yield sleep(0.2)
        U["U2_undo_touch_" + ("press_prior" if pp_ else "rest_prior")] = dict(ms=ms, vs_before_touch=cmp(jstate(), st0), keys_at_10=len(keys_at(10)))
    CTX.solver = CTX.R.make_solver()
    # U6: one undo with auto-key over existing keys: drag at frame 20 again (keys exist there), undo once -> keys and pose back together?
    bpy.context.scene.frame_set(20); yield sleep(0.2)
    st_before = jstate(); kb = keys_at(20)
    yield from run(one_drag("U6_f20_redrag", "hand_L", (-60, 60), 30))
    ka = keys_at(20)
    r, ms = do_op(lambda: bpy.ops.ed.undo()); yield sleep(0.2)
    U["U6_auto_key_existing"] = dict(keys_changed_by_drag=key_diff(ka, kb), after_one_undo_keys_vs_before=key_diff(keys_at(20), kb), after_one_undo_pose_vs_before=cmp(jstate(), st_before), frame=bpy.context.scene.frame_current)
    # a second undo: does it take back the hips drag at frame 20 (one step per drag)?
    r, ms = do_op(lambda: bpy.ops.ed.undo()); yield sleep(0.2)
    U["U6_second_undo_keys20_vs_before_hips_drag"] = dict(n_keys_at_20=len(keys_at(20)))
    # U3: the user moves a control by hand between drags (a control the map does not write: Rigify 'chest'; and one it writes: forearm FK)
    reset("fk"); yield sleep(0.2)
    yield from run(one_drag("U3_base", "hand_R", (80, 90), 30))
    for ctrl, rot in (("chest", (0.35, 0.0, 0.2)), ("forearm_fk.R", (0.6, 0.0, 0.0))):
        R.rebind()
        if ctrl not in R.ob.pose.bones: continue
        R.rebind(); pbn = R.ob.pose.bones[ctrl]
        if pbn.rotation_mode == 'QUATERNION': pbn.rotation_quaternion = Euler(rot).to_quaternion()
        else: pbn.rotation_euler = rot
        bpy.ops.ed.undo_push(message="hand edit"); R.update(); yield sleep(0.2)
        for pp_ in (False, True):
            CTX.solver = RV.make_ref_solver(CTX.R) if pp_ else CTX.R.make_solver()
            st0 = jstate()
            yield from run(one_drag("U3_touch_after_" + ctrl, "hips", (0, 0), 2, press_prior=pp_))
            U["U3_hand_edit_%s_%s" % (ctrl, "press_prior" if pp_ else "rest_prior")] = dict(read_at_press=CTX.result.get("read_at_press_vs_rig_mm"), first_move=CTX.result.get("first_move_vs_before"),
                                                                                         after=CTX.result.get("after_vs_before"), fit_joint_max_mm=CTX.result.get("fit_joint_max_mm"),
                                                                                         ctrl_rotation_after=tuple(round(v, 4) for v in (R.ob.pose.bones[ctrl].rotation_quaternion if R.ob.pose.bones[ctrl].rotation_mode == 'QUATERNION' else R.ob.pose.bones[ctrl].rotation_euler)))
            r, ms = do_op(lambda: bpy.ops.ed.undo()); yield sleep(0.2)
    CTX.solver = CTX.R.make_solver()
    # U4: an unrelated edit and its undo between drags (move the mesh's parent-less light/camera or change frame_end)
    reset("fk"); yield sleep(0.2)
    yield from run(one_drag("U4_base", "hand_R", (80, 90), 30)); pU4 = CTX.result["_post"]
    other = [o for o in bpy.data.objects if o.type in ('LIGHT', 'CAMERA', 'EMPTY')] or [o for o in bpy.data.objects if o.type == 'MESH' and o.name != mesh.name]
    other_name = other[0].name if other else None
    if other:
        other[0].location.x += 0.5; bpy.ops.ed.undo_push(message="unrelated")
    bpy.context.scene.frame_end += 7; bpy.ops.ed.undo_push(message="unrelated 2")
    do_op(lambda: bpy.ops.ed.undo()); yield sleep(0.2)
    st_u = jstate()
    yield from run(one_drag("U4_touch", "hand_R", (0, 0), 2))
    U["U4_unrelated_undo"] = dict(unrelated_object=other_name, rig_after_unrelated_undo_vs_drag=cmp(st_u, pU4), read_at_press=CTX.result.get("read_at_press_vs_rig_mm"), first_move=CTX.result.get("first_move_vs_before"))
    # U7: the rig is in IK (switch keyed by the last drag), the tool is set to FK: press and touch
    reset("ik"); CTX.mode = "ik"; yield sleep(0.2)
    yield from run(one_drag("U7_ik_drag", "hand_R", (80, 90), 30))
    CTX.mode = "fk"
    yield from run(one_drag("U7_fk_tool_on_ik_rig", "hand_R", (0, 0), 2))
    U["U7_fk_tool_on_ik_rig"] = dict(read_at_press=CTX.result.get("read_at_press_vs_rig_mm"), first_move=CTX.result.get("first_move_vs_before"), after=CTX.result.get("after_vs_before"))
    CTX.mode = "fk"
    OUT["undo"] = U; log("undo", json.dumps(U, default=str)[:3000])
    # ---------------- H: heavy meshes (Subdivision Surface before the Armature modifier: the armature deforms the dense mesh on the CPU)
    reset("fk"); yield sleep(0.2)
    mesh = bpy.data.objects[CTX.R.map["meshes"][0]]
    m = mesh.modifiers.new("REVIEW_subsurf", 'SUBSURF'); m.subdivision_type = 'CATMULL_CLARK'
    try:
        mesh.modifiers.move(len(mesh.modifiers) - 1, 0)
    except Exception:
        with bpy.context.temp_override(object=mesh, active_object=mesh):
            bpy.ops.object.modifier_move_to_index(modifier=m.name, index=0)
    OUT["info"]["heavy_modifier_order"] = [(x.name, x.type) for x in mesh.modifiers]
    bpy.ops.ed.undo_push(message="review subsurf")
    for level in (3, 4, 5):
        m.levels = level; m.render_levels = level
        dg = bpy.context.evaluated_depsgraph_get(); dg.update()
        nv = len(mesh.evaluated_get(dg).data.vertices)
        OUT.setdefault("heavy_levels", {})[level] = nv; log("subsurf level", level, "verts", nv)
    targets = sorted(OUT["heavy_levels"].items(), key=lambda kv: kv[1])
    chosen = []
    for want in (100000, 500000):
        lv = min(OUT["heavy_levels"], key=lambda L: abs(math.log(OUT["heavy_levels"][L] / want)))
        if lv not in chosen: chosen.append(lv)
    for lv in chosen:
        mesh = bpy.data.objects[CTX.R.map["meshes"][0]]; m = mesh.modifiers["REVIEW_subsurf"]
        m.levels = lv; m.render_levels = lv
        reset("fk"); yield sleep(0.5)
        nv = OUT["heavy_levels"][lv]
        CTX.R.rebind(); t0 = perf(); CTX.R.update(); OUT["heavy_%d_one_update_ms" % nv] = (perf() - t0) * 1e3
        OUT["heavy_%d_redraw" % nv] = redraw_cost("heavy %d" % nv)
        for variant in ("a", "b"):
            reset("fk"); CTX.variant = variant; yield sleep(0.4)
            yield from run(one_drag("heavy_%d_%s" % (nv, variant), "hand_R", (80, 90), 30))
            OUT["heavy_%d_%s" % (nv, variant)] = summ(CTX.result)
            log("heavy", nv, variant, json.dumps({k: v for k, v in OUT["heavy_%d_%s" % (nv, variant)].items() if k != "moves_raw"})[:900])
            if variant == "a":
                r_, ms = do_op(lambda: bpy.ops.ed.undo()); OUT["heavy_%d_undo_ms" % nv] = ms
        screenshot("r_heavy_%d.png" % nv)
        CTX.variant = "a"
    log("script finished")

GEN = script(); ST = dict(until=None, deadline=0.0, wake=0.0, done=False)
def finish():
    try: pp.dumpj(os.path.join(RESDIR, "w_window.json"), OUT)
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
    try: pp.dumpj(os.path.join(RESDIR, "w_window.json"), OUT)
    except Exception: pass
    bpy.ops.wm.quit_blender(); return None

bpy.app.timers.register(tick, first_interval=2.0, persistent=True)
bpy.app.timers.register(watchdog, first_interval=540.0, persistent=True)
