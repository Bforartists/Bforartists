"""r2_test.py - V611 (R2-S1, R2-S2, R2-S3, R2-S7) window checks: the user's rig, scene and preferences are never left changed, on any exit path.
Started alone by launch_user.py when the environment variable R2_ONLY is set (t_x.sh), once the face-grab scan is ready. One rig per window run; quits at the end.
Prints `MT| R2 ok ...` / `MT| R2 FAIL ...` lines and `MT| <tag> R2 result N ok, M failed`.

Parts (each prints what the state was right after the event BEFORE the healing handler ran, so a check that passes proves the healing and not an event that changed nothing):
  X1  the use_gpu_subdivision preference is never written by the tool
  X2  undo past the launch and redo back, WHILE the tool runs: the mute (Mixamo rigs) and Simplify of the tool are still there
  X2b a drag with the tool on, the tool ended by a tool switch, then Ctrl+Z / Ctrl+Shift+Z into the states saved while it ran: the user's rig has no mute, Simplify is the user's
  S3  an error in a draw callback: the tool finishes ONCE (counted), everything is back, and Restart mutes again
  X4  leaving Pose Mode (Object Mode) ends the tool with everything back; Pose Mode again starts it again
  X3  a save copy while the tool runs holds the USER's rig and scene (checked in a separate background Blender); a copy written WITHOUT the save handlers (what an autosave / quit.blend is) is inspected too
  X5  File > Revert while the tool runs, then File > Open of that autosave-like copy: no tool, the user's rig and scene after both, no relaunch by the watch timer"""
import bpy, os, sys, json, time, subprocess
import numpy as np
import face_grab as fg


def _plan(PW, then):
    S = fg.FACEGRAB_OT_run.S; C = PW.CORE; wm = bpy.context.window_manager; win = wm.windows[0]; tag = os.environ.get("MARRY_TAG", "rig"); n = dict(ok=0, bad=0)
    a = next(x for x in win.screen.areas if x.type == 'VIEW_3D'); r = next(x for x in a.regions if x.type == 'WINDOW')
    here = os.path.dirname(os.path.abspath(__file__)); work = os.path.join(os.path.dirname(here), "tmp", "r2_" + tag); os.makedirs(work, exist_ok=True)
    def chk(t, ok): n["ok" if ok else "bad"] += 1; print("MT| R2", "ok  " if ok else "FAIL", t, flush=True)
    def info(t): print("MT| R2 info", t, flush=True)
    def ev(t, v, p, **m): win.event_simulate(type=t, value=v, x=p[0], y=p[1], **m)
    def w(k=2):
        for _ in range(k): yield
    def until(f, limit=200):
        k = 0
        while not f() and k < limit: yield; k += 1
        return k
    import v611a_plain as VP, safe_exit as SE
    k_ = 0
    while not S.get("ready") and k_ < 1500: yield; k_ += 1
    print("MT| R2 slice start %s (scan ready after %d ticks)" % (tag, k_), flush=True); yield from w(3)
    if bpy.data.texts:   # the rig file's script asks "Continue Safely" first, as the other window checks answer it
        ev("MOUSEMOVE", "NOTHING", (1129, 409)); yield from w(2); ev("LEFTMOUSE", "PRESS", (1129, 409)); ev("LEFTMOUSE", "RELEASE", (1129, 409)); yield from w(4)
    K = fg.BRIDGE["keep"]; rigname = C.R.map["armature"]; arm = lambda: bpy.data.objects[rigname]; sc = lambda: bpy.data.scenes[K["scene"]]
    st = lambda: (bool(sc().render.use_simplify), int(sc().render.simplify_subdivision)); orig = (bool(K["simplify"]), int(K["sub"])); prefs = bpy.context.preferences.system
    nmut = lambda: sum(1 for pb in arm().pose.bones for c in pb.constraints if c.mute)
    has_prop = lambda: VP.PROP in arm(); has_rec = lambda: SE.PROP_S in sc()
    nrec = lambda: len(json.loads(arm()[VP.PROP])) if VP.PROP in arm() else 0
    # mbase: constraints muted by the USER's own file (not by the tool): they must stay as they are
    m_on = nmut(); mbase = m_on - nrec(); had_mute = has_prop(); mid = (r.x + r.width // 2, r.y + r.height // 2)
    info("%s start state: tool Simplify/subdivision %s (the user had %s), %d constraints muted (record %s), scene record %s, GPU subdivision preference %s (the tool saw %s)" % (tag, st(), orig, m_on, had_mute, has_rec(), prefs.use_gpu_subdivision, K["gpu_sub"]))
    chk("%s the tool is running with its settings (Simplify/subdivision %s) and the user's values are recorded on the scene (%s)" % (tag, st(), has_rec()), st() == (True, 0) and has_rec())
    fin_count = [0]; ofin = fg.BRIDGE["on_finish"]
    def counted(): fin_count[0] += 1; return ofin()
    fg.BRIDGE["on_finish"] = counted   # how often the tool's clean-up really runs (S3: once per end)
    seen = []
    @bpy.app.handlers.persistent
    def spy(*a_):   # runs BEFORE the healing handler (inserted first): what the undo / redo itself left
        try: seen.append((len(seen), has_prop(), nmut(), st(), has_rec()))
        except Exception as e_: seen.append(repr(e_))
    for l_ in (bpy.app.handlers.undo_post, bpy.app.handlers.redo_post): l_.insert(0, spy)
    # ------------------------------------------------------------ X1
    chk("%s X1 the tool never wrote the use_gpu_subdivision preference: now %s, at tool start %s (Blender default True)" % (tag, prefs.use_gpu_subdivision, K["gpu_sub"]), prefs.use_gpu_subdivision == K["gpu_sub"])
    # ------------------------------------------------------------ X2 undo past the launch and redo back, tool running
    ev("MOUSEMOVE", "NOTHING", mid); yield from w(3)
    for i in range(14): ev('Z', 'PRESS', mid, ctrl=True); yield from w(3)
    yield from w(6); s0 = len(seen)
    info("%s X2 after 14 x Ctrl+Z (state BEFORE the healing, per undo step, last 4): %s" % (tag, seen[-4:]))
    chk("%s X2 undo 14 steps (past the launch, the file as loaded was in Object Mode: the watch ends the tool, as the review expected): a CONSISTENT state: either running with Simplify/subdivision %s and %d muted (%d) or ended with the user's %s and none muted. Now: running %s, Simplify/subdivision %s, muted %d, record %s" % (tag, (True, 0), m_on, m_on, orig, S.get("running"), st(), nmut(), has_prop()), (bool(S.get("running")) and st() == (True, 0) and nmut() == m_on and has_prop() == had_mute) or (not S.get("running") and st() == orig and nmut() == mbase and not has_prop() and not has_rec()))
    for i in range(14): ev('Z', 'PRESS', mid, ctrl=True, shift=True); yield from w(3)
    yield from w(6)
    chk("%s X2 redo back while the tool runs: running %s, Simplify/subdivision %s, %d constraints muted (%d), record %s" % (tag, S.get("running"), st(), nmut(), m_on, has_prop()), bool(S.get("running")) and st() == (True, 0) and nmut() == m_on and has_prop() == had_mute)
    # ------------------------------------------------------------ X2b a stroke with the tool on, tool ended, then undo / redo into states saved while it ran
    ops = S["ops"]
    from bpy_extras import view3d_utils
    sp = a.spaces.active; jn = C.R.S.names[0]
    def at(p): q = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, p); return int(r.x + q.x), int(r.y + q.y)
    H = float(np.ptp(ops.P[:, 2])); sp.region_3d.view_location = ops.P.mean(axis=0); sp.region_3d.view_distance = 2.2 * H; a.tag_redraw(); yield from w(4)
    h0 = at(C.joint_positions()[C.R.S.idx[jn]]); ev('MOUSEMOVE', 'NOTHING', (h0[0] + 2, h0[1])); yield from w(2); ev('MOUSEMOVE', 'NOTHING', h0); yield from w(3); ev('LEFTMOUSE', 'PRESS', h0); yield from w(2)
    for q in range(1, 7): ev('MOUSEMOVE', 'NOTHING', (h0[0] + 8 * q, h0[1])); yield from w(1)
    ev('LEFTMOUSE', 'RELEASE', (h0[0] + 48, h0[1])); yield from w(4)
    with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.wm.tool_set_by_id(name="builtin.select_box")
    yield from until(lambda: not S.get("running")); yield from w(3)
    fc0 = fin_count[0]
    chk("%s X2b tool switch ended the tool: running %s, Simplify/subdivision %s (user %s), muted %d, record %s, scene record %s" % (tag, S.get("running"), st(), orig, nmut(), has_prop(), has_rec()), not S.get("running") and st() == orig and nmut() == mbase and not has_prop() and not has_rec())
    ev("MOUSEMOVE", "NOTHING", mid); yield from w(2); ev('Z', 'PRESS', mid, ctrl=True); yield from w(10)
    info("%s X2b right after Ctrl+Z, BEFORE the healing (mute record, muted, Simplify/subdivision, scene record): %s" % (tag, seen[-1:]))
    chk("%s X2b Ctrl+Z into the state saved while the tool ran, tool NOT running: no mute (%d muted, record %s), Simplify/subdivision %s = the user's %s, scene record %s, no tool running %s" % (tag, nmut(), has_prop(), st(), orig, has_rec(), not S.get("running")), nmut() == mbase and not has_prop() and st() == orig and not has_rec() and not S.get("running"))
    ev('Z', 'PRESS', mid, ctrl=True, shift=True); yield from w(10)
    chk("%s X2b Ctrl+Shift+Z (redo) the same: %d muted, record %s, Simplify/subdivision %s, scene record %s" % (tag, nmut(), has_prop(), st(), has_rec()), nmut() == mbase and not has_prop() and st() == orig and not has_rec())
    with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.wm.tool_set_by_id(name="puppet.tool")
    yield from until(lambda: S.get("running") and S.get("ready"), 1500); yield from w(4)
    chk("%s X2b the Puppet tool again: running %s, Simplify/subdivision %s, muted %d (%d), record %s" % (tag, S.get("running"), st(), nmut(), m_on, has_prop()), bool(S.get("running") and S.get("ready")) and st() == (True, 0) and nmut() == m_on and has_prop() == had_mute)
    # ------------------------------------------------------------ S3 an error in a draw callback
    fin_count[0] = 0; S["ov"].progress = "boom"; a.tag_redraw()   # draw2d multiplies by progress: a string raises in the draw callback
    yield from until(lambda: not S.get("running"), 120); yield from w(8)
    chk("%s S3 draw error: tool stopped (running %s, error set %s), the clean-up ran ONCE (%d), Simplify/subdivision %s, muted %d, record %s" % (tag, S.get("running"), bool(S.get("error")), fin_count[0], st(), nmut(), has_prop()), not S.get("running") and bool(S.get("error")) and fin_count[0] == 1 and st() == orig and nmut() == mbase and not has_prop())
    with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.facegrab.restart()
    yield from until(lambda: S.get("running") and S.get("ready"), 1500); yield from w(4)
    chk("%s S3 Restart after the draw error: running %s, Simplify/subdivision %s, muted %d (%d with the tool on first), record %s: the body follows again" % (tag, S.get("running"), st(), nmut(), m_on, has_prop()), bool(S.get("running") and S.get("ready")) and st() == (True, 0) and nmut() == m_on and has_prop() == had_mute)
    # ------------------------------------------------------------ X4 leaving Pose Mode
    fin_count[0] = 0
    with bpy.context.temp_override(window=win, area=a, region=r, active_object=arm(), object=arm()): bpy.ops.object.mode_set(mode='OBJECT')
    k = yield from until(lambda: not S.get("running"), 150); yield from w(4)
    chk("%s X4 leaving Pose Mode ended the tool after %d ticks: running %s, Simplify/subdivision %s (user %s), muted %d, record %s, scene record %s, clean-up count %d" % (tag, k, S.get("running"), st(), orig, nmut(), has_prop(), has_rec(), fin_count[0]), not S.get("running") and st() == orig and nmut() == mbase and not has_prop() and not has_rec() and fin_count[0] == 1)
    chk("%s X4 the preference is still untouched after leaving Pose Mode: %s" % (tag, prefs.use_gpu_subdivision), prefs.use_gpu_subdivision == K["gpu_sub"])
    old_id = id(S.get("ops")); trace = []
    with bpy.context.temp_override(window=win, area=a, region=r, active_object=arm(), object=arm()): bpy.ops.object.mode_set(mode='POSE')
    k = 0
    while not (id(S.get("ops")) != old_id and S.get("running") and S.get("ready")) and k < 400:
        if k % 25 == 0: trace.append((k, id(S.get("ops")) != old_id, S.get("running"), S.get("ready"), S.get("dead"), PW.puppet_tool_now()))
        yield; k += 1
    yield from w(4)
    info("%s X4 trace (tick, new op, running, ready, dead, puppet tool now): %s" % (tag, trace))
    chk("%s X4 Pose Mode again started the tool again (after %d ticks): running %s, Simplify/subdivision %s, muted %d (%d), record %s" % (tag, k, S.get("running"), st(), nmut(), m_on, has_prop()), bool(S.get("running") and S.get("ready")) and id(S.get("ops")) != old_id and st() == (True, 0) and nmut() == m_on and has_prop() == had_mute)
    # ------------------------------------------------------------ X3 save copies, inspected in a separate background Blender
    script = os.path.join(work, "inspect.py")
    open(script, "w").write("import bpy, json, sys\nrig = sys.argv[sys.argv.index('--') + 1]; sc = bpy.data.scenes[0]; ob = bpy.data.objects[rig]\nprint('R2INSPECT', json.dumps(dict(simplify=bool(sc.render.use_simplify), sub=int(sc.render.simplify_subdivision), record='bfa_puppet_render' in sc, prop='bfa_puppet_muted' in ob, muted=sum(1 for pb in ob.pose.bones for c in pb.constraints if c.mute))))\n")
    def inspect(path):
        p = subprocess.run([bpy.app.binary_path, "-b", "--factory-startup", path, "--python", script, "--", rigname], capture_output=True, text=True, timeout=240)
        line = next((l for l in p.stdout.splitlines() if l.startswith("R2INSPECT")), None); return json.loads(line.split(" ", 1)[1]) if line else dict(error=(p.stderr or p.stdout)[-300:])
    p1 = os.path.join(work, "saved_while_running.blend"); p2 = os.path.join(work, "autosave_like.blend")
    with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.wm.save_as_mainfile(filepath=p1, copy=True)
    yield from w(4); i1 = inspect(p1); yield from w(2)
    chk("%s X3 a normal save while the tool runs holds the user's file: %s (user: Simplify/subdivision %s, nothing muted, no record); the live session still has the tool's settings %s, muted %d, record %s" % (tag, i1, orig, st(), nmut(), has_prop()), i1.get("simplify") == orig[0] and i1.get("sub") == orig[1] and not i1.get("prop") and i1.get("muted") == mbase and not i1.get("record") and st() == (True, 0) and nmut() == m_on and has_prop() == had_mute and has_rec())
    hs = [(l_, h_) for l_ in (bpy.app.handlers.save_pre, bpy.app.handlers.save_post) for h_ in list(l_) if getattr(h_, "__module__", "") in ("safe_exit", "v611a_plain")]
    for l_, h_ in hs: l_.remove(h_)   # an autosave / quit.blend is written from the undo memfile with no save handlers: the same
    try:
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.wm.save_as_mainfile(filepath=p2, copy=True)
    finally:
        for l_, h_ in hs: l_.append(h_)
    yield from w(4); i2 = inspect(p2)
    info("%s X3 what an autosave / quit.blend (no save handlers) holds: %s" % (tag, i2))
    chk("%s X3 the live session is unchanged by the two saves: Simplify/subdivision %s, muted %d, record %s" % (tag, st(), nmut(), has_prop()), st() == (True, 0) and nmut() == m_on and has_prop() == had_mute)
    # ------------------------------------------------------------ X5 File > Revert with the tool running, then File > Open of the autosave-like copy
    fin_count[0] = 0
    with bpy.context.temp_override(window=win, area=a, region=r): res = bpy.ops.wm.revert_mainfile()
    yield from w(10); yield from until(lambda: not S.get("running"), 60); yield from w(30)   # the watch timer (every 0.3 s) must not relaunch the tool on the reverted file
    rg = bpy.data.objects.get(rigname); sc2 = bpy.data.scenes[0]
    ok_ = rg is not None and not S.get("running") and (sc2.render.use_simplify, sc2.render.simplify_subdivision) == orig and sum(1 for pb in rg.pose.bones for c in pb.constraints if c.mute) == mbase and VP.PROP not in rg and SE.PROP_S not in sc2
    chk("%s X5 File > Revert with the tool running (%s): no tool (running %s) and not relaunched, Simplify/subdivision %s (user %s), nothing muted, no records" % (tag, res, S.get("running"), (sc2.render.use_simplify, sc2.render.simplify_subdivision), orig), ok_)
    bpy.ops.wm.open_mainfile(filepath=p2); yield from w(10); yield from w(30)
    rg = bpy.data.objects.get(rigname); sc2 = bpy.data.scenes[0]
    ok_ = rg is not None and not S.get("running") and (sc2.render.use_simplify, sc2.render.simplify_subdivision) == orig and sum(1 for pb in rg.pose.bones for c in pb.constraints if c.mute) == mbase and VP.PROP not in rg and SE.PROP_S not in sc2
    chk("%s X5 File > Open of the autosave-like copy (it held %s): healed on load: Simplify/subdivision %s (user %s), muted %d, no records, no tool running %s" % (tag, i2, (sc2.render.use_simplify, sc2.render.simplify_subdivision), orig, sum(1 for pb in rg.pose.bones for c in pb.constraints if c.mute) if rg else -1, not S.get("running")), ok_)
    print("MT| %s R2 result %d ok, %d failed" % (tag, n["ok"], n["bad"]), flush=True)
    then(PW)


def start(PW, then):
    it = _plan(PW, then)
    def run():
        try: next(it)
        except StopIteration: return None
        except Exception as e:
            import traceback; traceback.print_exc(); print("MT| FAIL R2: plan error", repr(e), flush=True)
            try: then(PW)
            except Exception: bpy.ops.wm.quit_blender()
            return None
        return 0.12
    bpy.app.timers.register(run, first_interval=0.5, persistent=True)
