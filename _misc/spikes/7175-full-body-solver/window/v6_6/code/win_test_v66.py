"""V66 NEW FILE. Live window test (event simulation) of the v6.6 interactive parts, on the octopus scene:
  A  the mouse wheel WITHOUT a drag zooms the view and leaves Soft limits alone
  B  the mouse wheel DURING a puppet drag changes Soft limits (0.05 a step, Ctrl 0.01), shows it on the status line, does not zoom
  C  P on / off over the middle joint (real key events, Auto key on): the labelled ranges, End = free on this frame, Ctrl+Z, P again on a free frame, the contact label in the view
  D  the Dope Sheet shows the contact keys as Hold keys (screenshot of the area)
  E  playback in the real window: the held joints against their plants frame by frame, compared with scrubbing
bforartists --factory-startup --enable-event-simulate -p X Y W H <octopus copy.blend> --python win_test_v66.py -- <results dir> <screens dir> <tmp dir> <launch json>
Own BLENDER_USER_RESOURCES / TEMP (the caller sets them). The script quits Bforartists by itself (quit_blender) and has a watchdog."""
import sys, os, time, json, math, traceback
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import bpy
from bpy_extras import view3d_utils
from mathutils import Vector
import window_setup as WS

A = sys.argv[sys.argv.index("--") + 1:]
RESDIR, SCRDIR, TMP, LAUNCH_JSON = A[:4]; ONLY = A[4].split(",") if len(A) > 4 else None
LAUNCH = json.load(open(LAUNCH_JSON, encoding="utf-8"))
os.makedirs(RESDIR, exist_ok=True); os.makedirs(SCRDIR, exist_ok=True)
OUT = dict(blender=bpy.app.version_string, checks={})
perf = time.perf_counter
LOG = open(os.path.join(TMP, "win_test_v66.log"), "w", encoding="utf-8")


def log(*a):
    s = " ".join(str(x) for x in a); LOG.write("%8.2f  %s\n" % (perf() - T0, s)); LOG.flush(); print(s, flush=True)


T0 = perf()


def chk(name, cond, val=None):
    OUT["checks"][name] = bool(cond); log("CHECK", name, "PASS" if cond else "FAIL", val if val is not None else "")


def until(fn, timeout=3.0): return ("until", fn, timeout)
def sleep(s): return ("sleep", s)
def sm(t): return t * t * (3 - 2 * t)


def send(type_, value, x, y, **kw): bpy.context.window_manager.windows[0].event_simulate(type=type_, value=value, x=int(x), y=int(y), **kw)


def to_window(pos3):
    win, a, r, sp = WS.win_area(); p2 = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, Vector(pos3)); return (r.x + p2.x, r.y + p2.y)


def screenshot(name, area_type=None, area_obj=None):
    win, a, r, sp = WS.win_area()
    try:
        if area_type is None:
            with WS.override(): bpy.ops.screen.screenshot(filepath=os.path.join(SCRDIR, name))
        else:
            ar = area_obj or [x for x in bpy.context.window.screen.areas if x.type == area_type][0]; rg = [x for x in ar.regions if x.type == 'WINDOW'][0]
            with bpy.context.temp_override(window=win, area=ar, region=rg): bpy.ops.screen.screenshot_area(filepath=os.path.join(SCRDIR, name))
        log("screenshot", name)
    except Exception as e: log("screenshot failed", name, repr(e))


def jpos(jn):
    import puppet_window as PW
    C = PW.CORE; C.dirty = True; return C.joint_positions()[C.R.S.idx[jn]].copy()


def rigP():
    import puppet_window as PW
    R = PW.CORE.R; R.rebind(); P, D = R.joint_world(); return R.to_world(P)


def hover(jn):
    import puppet_window as PW
    p = to_window(jpos(jn)); send('MOUSEMOVE', 'NOTHING', p[0] + 9, p[1] + 7); yield sleep(0.15); send('MOUSEMOVE', 'NOTHING', *p); yield until(lambda: PW.CORE.hover == jn, 1.5)
    if PW.CORE.hover != jn: log("HOVER FAILED", jn, p, PW.CORE.hover)
    return p


def key(k, jn=None, ctrl=False, pos=None):
    p = pos or (to_window(jpos(jn)) if jn else (700, 400))
    send(k, 'PRESS', *p, ctrl=ctrl); send(k, 'RELEASE', *p, ctrl=ctrl); yield sleep(0.25)


def frame(f):
    sc = bpy.context.scene; sc.frame_set(int(f))


def labels(jn):
    import puppet_window as PW
    C = PW.CORE; C.contacts._cl_key = None
    return sorted(PW.contact_numbers(c) for c in C.contacts.read() if c["jn"] == jn and c["kind"] == "loc")


def wrap_core():
    """a log line at every operator body: the Core methods the operators call"""
    import puppet_window as PW
    C = PW.CORE
    for nm in ("toggle", "end_contact", "remove_contact", "key_contact", "begin_drag", "end_drag", "pie_do"):
        f0 = getattr(C, nm)
        def mk(f0, nm):
            def w(*a, **k):
                log("OPERATOR", nm, [x for x in a if isinstance(x, (str, int))], "frame", bpy.context.scene.frame_current, "autokey", bpy.context.scene.tool_settings.use_keyframe_insert_auto)
                r = f0(*a, **k)
                if nm in ("toggle", "end_contact", "remove_contact", "key_contact", "pie_do") and isinstance(r, str): log("   status:", r)
                return r
            return w
        setattr(C, nm, mk(f0, nm))
    sa0 = PW.soft_limit_apply
    def sa(x): r = sa0(x); log("SOFT LIMITS applied", round(float(x), 3), "solver took it:", r, "env PUPPET_SOFT_LIMITS =", os.environ.get("PUPPET_SOFT_LIMITS")); return r
    PW.soft_limit_apply = sa


def script():
    import puppet_window as PW
    # ---- the window, as launch_user.py makes it ready
    info = WS.prepare("custom", TMP, mode="keep", map_path=LAUNCH.get("map"), armature=LAUNCH.get("armature") or None, label=LAUNCH.get("label", ""), notes=LAUNCH.get("notes", ""))
    log("prepared", info.get("armature"), "joints", info.get("joints")); yield sleep(1.0); WS.select_category(); yield sleep(1.5)
    C = PW.CORE; R = C.R; E = C.contacts; P = bpy.context.window_manager.puppet_w5; sc = bpy.context.scene; win, area, region, space = WS.win_area(); rv3d = space.region_3d
    wrap_core(); sc.tool_settings.use_keyframe_insert_auto = True; frame(20); yield sleep(0.8)
    log("start: contacts", [(c["jn"], c["a"], c["e"]) for c in E.read() if c["kind"] == "loc"], "title", PW.TITLE)
    OUT["contacts_at_start"] = [(c["jn"], c["a"], c["e"]) for c in E.read() if c["kind"] == "loc"]
    OUT["soft_function_present"] = PW.soft_limit_function() is not None
    screenshot("v66_01_start.png"); yield sleep(0.3)
    # ---- A: wheel without a drag
    d0 = rv3d.view_distance; s0 = P.soft_limits; empty = (region.x + int(0.5 * region.width), region.y + int(0.88 * region.height))   # an empty spot of the view (no tool shelf, no sidebar, no gizmo)
    send('MOUSEMOVE', 'NOTHING', *empty); yield sleep(0.2)
    for _ in range(3): send('WHEELUPMOUSE', 'PRESS', *empty); yield sleep(0.15)
    yield sleep(0.5); d1 = rv3d.view_distance
    chk("A wheel without a drag zooms the view (view distance changed)", abs(d1 - d0) > 1e-4 * max(d0, 1), (round(d0, 4), round(d1, 4)))
    chk("A wheel without a drag leaves Soft limits alone", abs(P.soft_limits - s0) < 1e-9, P.soft_limits)
    rv3d.view_distance = d0; yield sleep(0.3)
    # ---- B: wheel during a drag (solver without a setter first: the slider is greyed, the wheel still owns the drag)
    for case in ("real_setter",):   # RV66 (finding F1): the merged kit has the solver's own setter; the v6.6 stand-in (a lambda put over solve_priority.set_soft_limit_strength) would hide it, so it is gone
        if case == "real_setter":   # RV66 (finding F1): count the calls of the REAL setter in the module the solver uses, and keep it working
            import solve_priority as SPm
            chk("B2 the slider's setter is the module the solver uses (sys.modules['solve_priority'])", PW.soft_limit_function() is not None and PW.soft_limit_function().__globals__ is sys.modules["solve_priority"].__dict__)   # RV66 (finding A1): checked before the counting wrapper below replaces the function
            calls = []; real_ = SPm.set_soft_limit_strength
            def counted_(x, real_=real_): calls.append(round(float(x), 3)); return real_(x)
            SPm.set_soft_limit_strength = counted_; OUT["shim_calls"] = calls
            P.soft_limits = 0.5; yield sleep(0.2); chk("B2 the slider is live with the merged solver (function found)", PW.soft_limit_function() is not None)
        ui = [r for r in area.regions if r.type == 'UI'][0]; up_ = (ui.x + 60, ui.y + 200)   # scroll the sidebar down to the Solver section and look at the slider
        send('MOUSEMOVE', 'NOTHING', *up_); yield sleep(0.2)
        for _ in range(25): send('WHEELDOWNMOUSE', 'PRESS', *up_); yield sleep(0.05)
        yield sleep(0.5); screenshot("v66_03_sidebar_slider_%s.png" % case)
        for _ in range(40): send('WHEELUPMOUSE', 'PRESS', *up_); yield sleep(0.03)
        yield sleep(0.3)
        frame(20); yield sleep(0.5)
        tip = "t12.tip"; p0 = to_window(jpos(tip)); s_before = P.soft_limits; dist_before = rv3d.view_distance
        send('MOUSEMOVE', 'NOTHING', *p0); yield sleep(0.15); send('LEFTMOUSE', 'PRESS', *p0); yield until(lambda: C.drag is not None, 2.0)
        chk("B %s: a drag is running" % case, C.drag is not None)
        px = p0
        for k in range(1, 9):
            px = (p0[0] + 4 * k, p0[1] + 3 * k); s_ = C.solved; send('MOUSEMOVE', 'NOTHING', *px); yield until(lambda: C.solved > s_, 1.5)
        for _ in range(3): send('WHEELUPMOUSE', 'PRESS', *px); yield sleep(0.12)
        yield sleep(0.3); v_up = P.soft_limits; screenshot("v66_02_drag_wheel_%s.png" % case)
        for _ in range(2): send('WHEELDOWNMOUSE', 'PRESS', *px, ctrl=True); yield sleep(0.12)
        yield sleep(0.3); v_ctrl = P.soft_limits
        chk("B %s: three wheel steps up change Soft limits by 0.15 (%.2f -> %.2f)" % (case, s_before, v_up), abs(v_up - min(1.0, s_before + 0.15)) < 1e-6, v_up)
        chk("B %s: the solver module holds the wheel's value (after the Ctrl steps)" % case, abs(sys.modules["solve_priority"].soft_limit_strength - v_ctrl) < 1e-6, sys.modules["solve_priority"].soft_limit_strength)   # RV66 (finding F1): the value reached the module that solves
        chk("B %s: two Ctrl+wheel steps down change it by 0.02 (-> %.2f)" % (case, v_ctrl), abs(v_ctrl - (v_up - 0.02)) < 1e-6, v_ctrl)
        chk("B %s: the view did NOT zoom during the drag" % case, abs(rv3d.view_distance - dist_before) < 1e-9, (dist_before, rv3d.view_distance))
        chk("B %s: the drag is still running after the wheel" % case, C.drag is not None)
        send('LEFTMOUSE', 'RELEASE', *px); yield until(lambda: C.drag is None, 3.0); yield sleep(0.4)
        OUT["soft_after_%s" % case] = P.soft_limits
        # after the drag the wheel zooms again and leaves the value alone
        sl = P.soft_limits; dz0 = rv3d.view_distance; send('MOUSEMOVE', 'NOTHING', *empty); yield sleep(0.15)
        for _ in range(2): send('WHEELUPMOUSE', 'PRESS', *empty); yield sleep(0.15)
        yield sleep(0.4); chk("B %s: after the release the wheel zooms again" % case, abs(rv3d.view_distance - dz0) > 1e-4 * max(dz0, 1), (dz0, rv3d.view_distance)); chk("B %s: after the release the wheel leaves Soft limits alone" % case, abs(P.soft_limits - sl) < 1e-9)
        rv3d.view_distance = dist_before; yield sleep(0.3)
        frame(1); yield sleep(0.3); frame(20)
        # undo what the drag keyed (the test must leave the scene as it found it): the drag was one undo step
        send('Z', 'PRESS', 700, 400, ctrl=True); send('Z', 'RELEASE', 700, 400, ctrl=True); yield sleep(0.8)
    OUT["shim_calls_total"] = len(OUT.get("shim_calls", []))
    chk("B2 every wheel step reached the solver setter at once (setter calls >= 5)", len(OUT.get("shim_calls", [])) >= 5, OUT.get("shim_calls"))
    P.soft_limits = 0.5; yield sleep(0.2); screenshot("v66_03_sidebar_slider.png")
    # ---- C: P on / off on the octopus scene
    jn = "t07"; frame(20); yield sleep(0.8); OUT["labels_before"] = labels(jn); log("labels before", OUT["labels_before"])
    yield from hover(jn); screenshot("v66_04_hover_inside_contact.png")
    yield from key('P', jn); yield sleep(0.5)
    OUT["labels_after_end_at_20"] = labels(jn); OUT["msg_after_end"] = C.msg; log("after P at 20:", OUT["labels_after_end_at_20"], C.msg)
    chk("C P inside the contact on frame 20 ends it: label 12-19, frame 20 free", OUT["labels_after_end_at_20"] == ["12-19"], OUT["labels_after_end_at_20"])
    chk("C the status line says the range and the free frame", "12-19" in C.msg and "frame 20 is free" in C.msg, C.msg)
    # the joint is free on 20: drag it a little, nothing fights
    j_before = jpos(jn); p_ = to_window(j_before); send('MOUSEMOVE', 'NOTHING', *p_); yield sleep(0.15); send('LEFTMOUSE', 'PRESS', *p_); yield until(lambda: C.drag is not None, 2.0)
    for k in range(1, 9): s_ = C.solved; px = (p_[0] + 5 * k, p_[1] - 2 * k); send('MOUSEMOVE', 'NOTHING', *px); yield until(lambda: C.solved > s_, 1.5)
    yield sleep(0.4); send('LEFTMOUSE', 'RELEASE', *px); yield until(lambda: C.drag is None, 3.0); yield sleep(0.8)
    j_after = jpos(jn); moved20 = float(np.linalg.norm(j_after - j_before) * 1e3); frame(19); yield sleep(0.5); P19 = rigP()[R.S.idx[jn]].copy()
    pl = E.plants.get(next(c for c in E.read() if c["jn"] == jn and c["kind"] == "loc").key()); OUT["frame19_distance_to_plant_mm"] = float(np.linalg.norm(P19 - R.to_world(pl["loc"])) * 1e3)
    chk("C reposing on the free frame 20 moves the joint (%.0f mm) and frame 19 stays on the plant (< 1 mm)" % moved20, moved20 > 20 and OUT["frame19_distance_to_plant_mm"] < 1.0, (moved20, OUT["frame19_distance_to_plant_mm"]))
    frame(20); yield sleep(0.5); screenshot("v66_05_after_end_and_repose.png")
    # Ctrl+Z (twice: the drag, then the End) brings the contact back
    for _ in range(2):
        send('Z', 'PRESS', 700, 400, ctrl=True); send('Z', 'RELEASE', 700, 400, ctrl=True); yield sleep(0.9)
    OUT["labels_after_undo"] = labels(jn); chk("C Ctrl+Z (twice) brings 12-35 back", OUT["labels_after_undo"] == ["12-35"], OUT["labels_after_undo"])
    # on a free frame (40): P again = a new contact; later P on 46 ends it: 40-45
    frame(40); yield sleep(0.8); yield from hover(jn); yield from key('P', jn); yield sleep(0.5); a_ = labels(jn); log("after P at 40:", a_, C.msg)
    chk("C P on the free frame 40 keys a contact on: 12-35 and 40-", a_ == ["12-35", "40-"], a_)
    frame(46); yield sleep(0.8); yield from hover(jn); yield from key('P', jn); yield sleep(0.5); b_ = labels(jn); log("after P at 46:", b_, C.msg)
    chk("C P on frame 46 ends it: 12-35 and 40-45, frame 46 is free", b_ == ["12-35", "40-45"], b_)
    frame(42); yield sleep(0.8); screenshot("v66_06_two_contacts_labels.png")
    # P on the very frame where a contact starts removes it; P on its off frame again is a new contact
    frame(40); yield sleep(0.6); yield from hover(jn); yield from key('P', jn); yield sleep(0.5); c_ = labels(jn); chk("C P on the first frame (40) removes that contact (it started here)", c_ == ["12-35"], c_)
    # ---- D: the Dope Sheet (the Animation workspace has one)
    ws_main = bpy.context.window.workspace; ws_anim = bpy.data.workspaces.get('Animation')
    if ws_anim is not None: bpy.context.window.workspace = ws_anim; yield sleep(1.2)
    log("areas in this workspace:", [(a.type, a.ui_type, a.width, a.height) for a in bpy.context.window.screen.areas])
    ds = [a for a in bpy.context.window.screen.areas if a.type == 'DOPESHEET_EDITOR' and a.ui_type == 'DOPESHEET_EDITOR' and a.height > 150]
    if not ds:   # no real Dope Sheet in this layout: the biggest area that is not the 3D view becomes one for the test (put back afterwards)
        cand = sorted([a for a in bpy.context.window.screen.areas if a.type not in ('VIEW_3D',)], key=lambda a: -a.width * a.height)
        if cand: OUT["ds_area_old_type"] = (cand[0].ui_type); cand[0].ui_type = 'DOPESHEET_EDITOR'; ds = [cand[0]]; yield sleep(0.8)
    if ds:
        sp = ds[0].spaces.active; sp.dopesheet.show_only_selected = False; sp.dopesheet.show_hidden = True; ds[0].tag_redraw(); frame(20); yield sleep(1.0)
        for k in sp.dopesheet.bl_rna.properties.keys(): pass
        ob = R.ob; types = {}
        for fc in ob.animation_data.action.layers[0].strips[0].channelbags[0].fcurves if ob.animation_data.action.layers else ob.animation_data.action.fcurves:
            if '["contact' in fc.data_path:
                for kp in fc.keyframe_points: types[kp.type] = types.get(kp.type, 0) + 1
        OUT["contact_key_types"] = types; chk("D the contact keys in the action are Hold keys", set(types) == {"MOVING_HOLD"}, types)
        # make the contact channels easy to see: filter by name "contact"
        sp.dopesheet.filter_text = "contact"; ds[0].tag_redraw(); yield sleep(0.8)
        rgn = [x for x in ds[0].regions if x.type == 'WINDOW'][0]; chn = [x for x in ds[0].regions if x.type == 'CHANNELS']
        with bpy.context.temp_override(window=bpy.context.window, area=ds[0], region=chn[0] if chn else rgn):
            try: bpy.ops.anim.channels_expand(all=True); bpy.ops.anim.channels_expand(all=True)
            except Exception as e: log("expand failed", repr(e))
        with bpy.context.temp_override(window=bpy.context.window, area=ds[0], region=rgn):
            try: bpy.ops.action.view_all()
            except Exception as e: log("view_all failed", repr(e))
        ds[0].tag_redraw(); yield sleep(0.8); screenshot("v66_07_dopesheet_contact_keys.png", area_obj=ds[0]); screenshot("v66_07b_window_dopesheet.png")
        sp.dopesheet.filter_text = ""; ds[0].tag_redraw(); yield sleep(0.5); screenshot("v66_08_dopesheet_all.png", area_obj=ds[0])
    else: log("no Dope Sheet area in this window"); OUT["no_dopesheet"] = True
    bpy.context.window.workspace = ws_main; yield sleep(1.0); win, area, region, space = WS.win_area(); rv3d = space.region_3d
    # ---- E: playback in the real window: held joints vs plants, frame by frame, compared with scrubbing
    E.read(); cons = [c for c in E.read() if c["kind"] == "loc"]; plants = {c.key(): R.to_world(E.plants[c.key()]["loc"]).copy() for c in cons if c.key() in E.plants}
    def slip_now(f):
        R.rebind(); R.vl.update(); P_ = R.to_world(R.joint_world()[0]); out = {}
        for c in cons:
            if c["a"] <= f <= c["e"] and c.key() in plants: out[(c["jn"], c["a"])] = float(np.linalg.norm(P_[R.S.idx[c["jn"]]] - plants[c.key()]) * 1e3)
        return out, P_.copy()
    sc = bpy.context.scene; scrub = {}; sc.frame_set(1); yield sleep(0.3)
    for f in range(1, 71): sc.frame_set(f); scrub[f] = slip_now(f)
    OUT["scrub_slip_max_mm"] = max([v for f in scrub for v in scrub[f][0].values()] or [0.0]); log("scrub slip max", OUT["scrub_slip_max_mm"])
    played = {}
    def on_frame(scene, depsgraph=None):
        try: played[scene.frame_current] = slip_now(scene.frame_current)
        except Exception as e: log("playback sample failed", repr(e))
    bpy.app.handlers.frame_change_post.append(on_frame)   # appended last: it runs after the puppet's live solve
    sc.frame_set(1); yield sleep(0.4); played.clear()
    with WS.override(): bpy.ops.screen.animation_play()
    yield until(lambda: sc.frame_current >= 68 or not any(w.screen.is_animation_playing for w in bpy.context.window_manager.windows), 20.0)
    with WS.override():
        if any(w.screen.is_animation_playing for w in bpy.context.window_manager.windows): bpy.ops.screen.animation_cancel(restore_frame=False)
    yield sleep(0.5); bpy.app.handlers.frame_change_post.remove(on_frame)
    ps = max([v for f in played for v in played[f][0].values()] or [0.0]); both = [f for f in played if f in scrub]
    diff = max([float(np.linalg.norm(played[f][1] - scrub[f][1], axis=1).max() * 1e3) for f in both] or [0.0])
    OUT["playback"] = dict(frames_visited=len(played), frames_total=70, slip_max_mm=ps, pose_diff_vs_scrub_mm=diff, held_frames_seen=sum(1 for f in played if played[f][0]))
    log("playback", OUT["playback"]); chk("E playback in the window: held joints stay within 1 mm of their plants", ps < 1.0, ps); chk("E playback poses equal the scrubbed poses of the same frames (0.0 mm)", diff < 1e-6, diff)
    frame(20); yield sleep(0.5); screenshot("v66_99_end.png"); log("script finished")


GEN = script(); ST = dict(until=None, deadline=0.0, wake=0.0, done=False)


def finish():
    try: json.dump(OUT, open(os.path.join(RESDIR, "win66.json"), "w"), indent=1, default=str)
    except Exception as e: log("dump failed", repr(e))
    log("SUMMARY", sum(OUT["checks"].values()), "of", len(OUT["checks"]), "pass", [k for k, v in OUT["checks"].items() if not v]); bpy.ops.wm.quit_blender()


def tick():
    if ST["done"]: return None
    now = perf()
    try:
        if ST["until"] is not None:
            if ST["until"](): ST["until"] = None
            elif now > ST["deadline"]: OUT.setdefault("timeouts", 0); OUT["timeouts"] += 1; ST["until"] = None; log("timeout waiting")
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
    try: json.dump(OUT, open(os.path.join(RESDIR, "win66.json"), "w"), indent=1, default=str)
    except Exception: pass
    bpy.ops.wm.quit_blender(); return None


bpy.app.timers.register(tick, first_interval=2.5, persistent=True)
bpy.app.timers.register(watchdog, first_interval=420.0, persistent=True)
