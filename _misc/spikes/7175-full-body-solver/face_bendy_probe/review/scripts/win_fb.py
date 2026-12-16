"""REVIEW (own code, after v6_6_window/review/scripts/win_test_rv66.py): ONE self-quitting window with event simulation for a launch file of face_bendy_probe.
Loads the rig the way the launcher does (window_setup.prepare 'custom'), dismisses the 'automatic execution disabled' popup, takes screenshots, hovers joints, pins with P / O,
drags with real mouse events, measures the rig after the release. Watchdog 240 s.
bforartists --factory-startup --enable-event-simulate -p X Y W H <copy.blend> --python win_fb.py -- <results dir> <screens dir> <tmp dir> <launch.json> <case: tail|face_hand|face_fixed>"""
import sys, os, time, json, math, traceback
A = sys.argv[sys.argv.index("--") + 1:]; RESDIR, SCRDIR, TMP, LJ, CASE = A[:5]
CODE = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_6/code")
sys.path.insert(0, CODE)
import numpy as np, bpy
from bpy_extras import view3d_utils
from mathutils import Vector
import window_setup as WS
os.makedirs(RESDIR, exist_ok=True); os.makedirs(SCRDIR, exist_ok=True)
L = json.load(open(LJ, encoding="utf-8"))
OUT = dict(case=CASE, launch=L, env={k: v for k, v in os.environ.items() if k.startswith("PUPPET_")}, steps={})
perf = time.perf_counter; T0 = perf(); LOG = open(os.path.join(TMP, "win_fb_%s.log" % CASE), "w", encoding="utf-8")
def log(*a): s = " ".join(str(x) for x in a); LOG.write("%8.2f  %s\n" % (perf() - T0, s)); LOG.flush(); print(s, flush=True)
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
def C_():
    import puppet_window as PW
    return PW.CORE
def jpos(jn):
    C = C_(); C.dirty = True; return C.joint_positions()[C.R.S.idx[jn]].copy()
def rigP():
    R = C_().R; R.rebind(); R.vl.update(); return R.to_world(R.joint_world()[0]).copy()
def hover(jn):
    C = C_(); p = to_window(jpos(jn)); send('MOUSEMOVE', 'NOTHING', p[0] + 9, p[1] + 7); yield sleep(0.15); send('MOUSEMOVE', 'NOTHING', *p); yield until(lambda: C.hover == jn, 1.5)
    log("hover", jn, "->", C.hover)
    return C.hover == jn
def key(k, jn):
    ok = yield from hover(jn); p = to_window(jpos(jn)); send(k, 'PRESS', *p); send(k, 'RELEASE', *p); yield sleep(0.5); log("key", k, jn, "msg:", getattr(C_(), "msg", None)); return ok
def view_on(center, d, dist):
    win, a, r, sp = WS.win_area(); rv = sp.region_3d; rv.view_location = Vector(center); rv.view_rotation = Vector(d).to_track_quat('Z', 'Y'); rv.view_distance = dist; rv.view_perspective = 'PERSP'
def drag(name, jn, tot, n=24):
    """press on the joint, n mouse moves to joint + tot (world; tot should lie in the view plane), release. Rig measured after the release"""
    C = C_(); S = C.R.S; j = S.idx[jn]
    okh = yield from hover(jn)
    P0 = rigP(); j0 = jpos(jn); p0 = to_window(j0); send('MOUSEMOVE', 'NOTHING', *p0); yield sleep(0.15)
    send('LEFTMOUSE', 'PRESS', *p0); yield until(lambda: C.drag is not None, 2.0)
    started = C.drag is not None; dj = None
    try: dj = S.names[C.drag.j] if started and hasattr(C.drag, "j") else None
    except Exception: pass
    px = p0
    for k in range(1, n + 1):
        px = to_window(j0 + tot * sm(k / n)); s_ = getattr(C, "solved", 0); send('MOUSEMOVE', 'NOTHING', *px); yield until(lambda: getattr(C, "solved", 0) > s_, 2.0); yield sleep(0.02)
    yield sleep(0.3); send('LEFTMOUSE', 'RELEASE', *px); yield until(lambda: C.drag is None, 4.0); yield sleep(0.8)
    P1 = rigP(); tgt = j0 + tot
    win, a, r, sp = WS.win_area(); vz = np.array(sp.region_3d.view_rotation.to_matrix())[:, 2]   # view axis (towards the viewer)
    e = P1[j] - tgt; e_plane = e - (e @ vz) * vz
    q = to_window(P1[j])
    mv = np.linalg.norm(P1 - P0, axis=1) * 1e3
    res = dict(hover_ok=okh, drag_started=started, dragged_joint=dj, asked_mm=round(float(np.linalg.norm(tot) * 1e3), 1), joint_moved_mm=round(float(mv[j]), 2), miss_mm=round(float(np.linalg.norm(e) * 1e3), 2),
               miss_in_view_plane_mm=round(float(np.linalg.norm(e_plane) * 1e3), 2), miss_px=round(float(math.hypot(q[0] - px[0], q[1] - px[1])), 1),
               moved_gt1mm=sorted([(S.names[i], round(float(mv[i]), 1)) for i in range(S.N) if mv[i] > 1.0 and i != j], key=lambda x: -x[1])[:8], msg=getattr(C, "msg", None),
               pins={k_: dict(loc=v_["loc"] is not None, rot=v_["rot"] is not None) for k_, v_ in C.pins.items()})
    OUT["steps"][name] = res; log("DRAG", name, json.dumps(res)); screenshot("%s_%s.png" % (CASE, name))
    return res


def script():
    import puppet_window as PW, puppet as pp
    if CASE == "face_fixed":   # the review prototype: per joint location write (same in-memory patch as r_face.py locpatch=1)
        _plan = pp.Rig.plan
        def plan(self, mode):
            items = _plan(self, mode); xl = self.map.get("x_loc", {})
            items = [it for it in items if not (it[1] == "rot" and it[2] in xl)] + [(c, "translate", j, 1.0) for j, c in xl.items()]
            items.sort(key=lambda it: self.depth[it[0]]); return items
        pp.Rig.plan = plan; OUT["locpatch"] = True
    info = WS.prepare("custom", TMP, mode="keep", map_path=L.get("map"), armature=L.get("armature") or None, label=L.get("label", ""), notes=L.get("notes", ""),
                      first_fk="fk" if L.get("fk_start") else False, default_pins=bool(L.get("default_pins")))
    log("prepared", info); OUT["prepared"] = info; yield sleep(1.0); WS.select_category(); yield sleep(1.2)
    C = PW.CORE; R = C.R; win, area, region, space = WS.win_area()
    screenshot("%s_00_start.png" % CASE)
    for _ in range(2): send('ESC', 'PRESS', 700, 420); send('ESC', 'RELEASE', 700, 420); yield sleep(0.3)   # the 'automatic execution disabled' popup of the Rigify file eats the first events
    send('MOUSEMOVE', 'NOTHING', 300, 700); yield sleep(0.3); send('MOUSEMOVE', 'NOTHING', 100, 100); yield sleep(0.6)
    OUT["state"] = dict(ready=bool(C.ready), joints=int(R.S.N), overlay_error=getattr(C, "_draw_err", None), sec_err=getattr(C, "sec_err", None), tool=bpy.context.workspace.tools.from_space_view3d_mode('POSE', create=False).idname,
                        mode=bpy.context.object.mode if bpy.context.object else None, label=C.label, notes_len=len(C.notes or ""))
    log("state", OUT["state"]); screenshot("%s_01_after_popup.png" % CASE)
    up = np.asarray(R.up, float); lat = np.asarray(R.lat, float); fwd = np.asarray(R.fwd, float)
    if CASE == "look":   # only the launcher's own start (state + screenshots)
        OUT["start_view"] = dict(view_distance=float(space.region_3d.view_distance), view_location=list(space.region_3d.view_location)); return
    if CASE in ("auto_arm", "auto_face"):   # does the window say anything when the automatic map writes constraint-owned bones?
        S = R.S; OUT["auto_map_guesses"] = [g for g in (json.load(open(info["map"])).get("_guesses") or []) if g.get("item") == "root"]
        OUT["n_roots"] = int(sum(1 for p_ in S.parent if p_ < 0))
        if CASE == "auto_arm":
            view_on((0.3, 0.0, 1.0), -fwd if (np.asarray(R.fwd) @ np.array([0, -1.0, 0])) < 0 else fwd, 1.6); yield sleep(0.8)
            yield from drag("wrist_up", "fore.tip", np.array([-0.1, 0, 0.2]))
        else:
            jn = "DEF-hand.L.tip" if "DEF-hand.L.tip" in S.idx else "DEF-hand.L"
            yield from drag("hand_up", jn, up * 0.15, n=8)
        lr = getattr(C, "last_result", None) or {}
        OUT["last_result"] = {k: lr.get(k) for k in ("unfollowed", "overridden", "controls_written", "keyed_channels", "n_moves")}
        OUT["msg"] = getattr(C, "msg", None); log("last_result", json.dumps(OUT["last_result"], default=str)[:600]); return
    if CASE == "tail":
        OUT["start_view"] = dict(view_distance=float(space.region_3d.view_distance), view_location=list(space.region_3d.view_location))   # what the launcher's framing gave
        view_on((1.0, 0.0, 1.0), -fwd if (np.asarray(R.fwd) @ np.array([0, -1.0, 0])) < 0 else fwd, 3.2); yield sleep(0.8); screenshot("%s_02_framed_by_test.png" % CASE)   # the launcher's framing looks into the tube (a lying chain has no height): framed here by hand
        yield from key('P', "tail.01")
        r = yield from drag("tip_up_rootpin", "tail.05.tip", np.array([-0.3, 0, 0.5]))   # the builder's headless case tip_up_500_rootpin (5.32 mm there)
        r = yield from drag("mid_t03_up_rootpin", "tail.03", np.array([-0.25, 0, 0.55]))   # the builder's mid_t03_up_rootpin (3.84 mm there; the tip drag before it is not undone here)
    else:
        head = rigP()[R.S.idx["head"]]
        r = yield from key('P', "foot_L"); r = yield from key('P', "foot_R")
        yield from drag("hand_L_up", "hand_L", up * 0.15)
        view_on(head + up * 0.08 + fwd * 0.05, lat, 0.75); yield sleep(0.8); screenshot("%s_02_side_view_head.png" % CASE)   # side view of the head (from the character's left)
        jt = "jaw_tip"; P_ = rigP(); S = R.S
        if CASE == "face_hand":
            yield from drag("jaw_down_free", jt, -up * 0.03)
            yield from key('P', "head"); yield from key('O', "head")
            yield from drag("jaw_down_headpinned", jt, -up * 0.03)
        else:
            yield from key('P', "head"); yield from key('O', "head")
            piv = P_[S.idx["jaw"]]; tip = P_[S.idx[jt]]; rad = (tip - piv) / np.linalg.norm(tip - piv); tang = np.cross(lat, rad); tang = tang if tang @ up < 0 else -tang   # opening: chin down
            yield from drag("jaw_open_headpinned", jt, tang * 0.03)
            view_on(head + up * 0.08 + fwd * 0.05, fwd, 0.75); yield sleep(0.8); screenshot("%s_03_front_view_head.png" % CASE)   # front view
            yield from drag("lip_corner_up_headpinned", "lip_L_tip", up * 0.01, n=16)
            yield from drag("brow_inner_up_headpinned", "brow_L_tip", up * 0.012, n=16)
    yield sleep(0.5); log("script finished")


GEN = script(); ST = dict(until=None, deadline=0.0, wake=0.0, done=False)
def finish():
    try: json.dump(OUT, open(os.path.join(RESDIR, "win_fb_%s.json" % CASE), "w"), indent=1, default=str)
    except Exception as e: log("dump failed", repr(e))
    log("DONE"); bpy.ops.wm.quit_blender()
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
    try: json.dump(OUT, open(os.path.join(RESDIR, "win_fb_%s.json" % CASE), "w"), indent=1, default=str)
    except Exception: pass
    bpy.ops.wm.quit_blender(); return None
bpy.app.timers.register(tick, first_interval=2.5, persistent=True)
bpy.app.timers.register(watchdog, first_interval=240.0, persistent=True)
