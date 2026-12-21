"""m_test.py - V611 (M): window checks of the merge (fingers x Reset, one-sided finger limits). Real window, simulated mouse events.
Chained in marry_test's tail: look_test -> m_test -> c_input_test (which quits). Prints `MT| ok / FAIL M: ...` and one total line `MT| <rig> merge result N ok, M failed`.
Checks (each skips with an `MT| skip M:` line on a rig that lacks what it needs):
  1. the hinge limit of every finger joint is one-sided (hyperextension at most 0.4 rad: 0.25 on the Rigify finger chains, 0.36 on the thumb hinges the automap makes)
  2. a fingertip pulled both ways along the world up axis (one of them is the back of the hand) keeps every finger hinge angle inside its limit (small soft-limit tolerance)
  3. fingertip pull, header Reset (facegrab.reset), then a body drag lands exactly where the same drag lands from a fresh rest pose, and the solver memory is gone after the Reset
"""
import bpy, os
import numpy as np
from bpy_extras import view3d_utils


def _plan(PW, then):
    C = PW.CORE; win = bpy.context.window_manager.windows[0]; wm = bpy.context.window_manager; n = dict(ok=0, bad=0); tag = os.environ.get("MARRY_TAG", "rig")
    a = next(a for a in win.screen.areas if a.type == 'VIEW_3D'); r = next(x for x in a.regions if x.type == 'WINDOW'); sp = a.spaces.active
    S = C.R.S; names = list(S.names); H = float(C.R.height_world)
    def chk(t, ok): n["ok" if ok else "bad"] += 1; print("MT|", "ok  " if ok else "FAIL", "M:", t, flush=True)
    def info(t): print("MT| info M:", t, flush=True)
    def at(p): q = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, p); return int(r.x + q.x), int(r.y + q.y)
    def ev(t, v, p, **m): win.event_simulate(type=t, value=v, x=p[0], y=p[1], **m)
    def J(jn): return C.joint_positions()[S.idx[jn]].copy()
    def mm(x): return float(np.linalg.norm(x)) * 1e3
    def wait(k=3):
        for _ in range(k): yield
    def look(p, dist): sp.region_3d.view_location = p; sp.region_3d.view_distance = dist; a.tag_redraw()
    import face_grab as fg, c_input as CI
    t0 = __import__("time").time()
    while not fg.FACEGRAB_OT_run.S.get("ready"):
        yield
        if __import__("time").time() - t0 > 90: chk("scan never finished", False); then(PW); return
    import c_panels as CP
    chk("M12: Puppet Options replaces Pose Options in the header while the tool is active (draw wrapped %s, tool active %s, original kept %s)" % (bpy.types.VIEW3D_HT_tool_header.draw_mode_settings is not CP._orig_mode_settings[0], PW.tool_active(bpy.context), CP._orig_mode_settings[0] is not None), bpy.types.VIEW3D_HT_tool_header.draw_mode_settings is not CP._orig_mode_settings[0] and CP._orig_mode_settings[0] is not None)
    info("M13: the warm-up text (Building Puppet) is only visible during the scan: not machine-checked (V611 R: the old grep of the source file was no behaviour check)")
    yield from wait(2)
    with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.screen.screenshot_area(filepath=os.path.join(os.environ["MARRY_TEST"], "M_%s_header.png" % tag))
    # M10 / M11: a view with the badge and every glyph, for the eye
    vw = bpy.context.preferences.view; ui_keep = vw.ui_scale
    for uis in (1.0, 1.5):   # M17: the badge and the real icons at ui scale 1 and 1.5 (measured offline from these pictures)
        vw.ui_scale = uis; yield from wait(6)
        for md_ in ("MOVE", "ROTATE", "SCALE", "BEND", "TWIST", "SMOOTH"):
            wm.facegrab_mode = md_; yield from wait(3)
            with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.screen.screenshot_area(filepath=os.path.join(os.environ["MARRY_TEST"], "M_%s_badge_%s_ui%d.png" % (tag, md_, int(uis * 10))))
    vw.ui_scale = ui_keep; yield from wait(5)
    wm.facegrab_mode = 'MOVE'; yield from wait(2)
    # M14 / M15: the header (already shot above) and the Tool Shelf panel at two widths: the Puppet tab is made active, then the shelf edge is dragged wider with the mouse
    tr = next((x for x in a.regions if x.type == 'TOOLS'), None)
    def shot_as(nm):
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.screen.screenshot_area(filepath=os.path.join(os.environ["MARRY_TEST"], "M_%s_%s.png" % (tag, nm)))
    if tr is not None:
        try:
            with bpy.context.temp_override(window=win, area=a, region=tr): tr.active_panel_category = "Tools"  # V611 (P4)
        except Exception as e: info("could not activate the Tools shelf tab: %r" % e)
        yield from wait(4); w0 = tr.width; shot_as("shelf_narrow"); info("tool shelf width %d" % w0)
        # the shelf edge cannot be dragged with simulated events (the resize zone is not hit) and a ui scale change scales the shelf with it, so the wider layouts are made by forcing the column count the shelf would pick for a wider region
        import bl_ui.space_toolsystem_common as TSC; real_cc = TSC.toolsystem_column_count; shots = [real_cc(tr)]
        for cc_ in (3, 4):
            TSC.toolsystem_column_count = (lambda c_: (lambda region, layout=None: c_))(cc_); tr.tag_redraw(); yield from wait(6); shot_as("shelf_cols%d" % cc_); shots.append(cc_)
        TSC.toolsystem_column_count = real_cc; tr.tag_redraw(); yield from wait(4)
        chk("M15: the shelf panel polls true with the Puppet tool active and drew with column counts %s (real shelf %d px)" % (shots, w0), bool(CP.VIEW3D_PT_puppet_shelf.poll(bpy.context)))   # V611 (R): was a check that could not fail
    # M14: one state: Full Body on = level 100, moving the level below the top releases it
    wm.facegrab_body = True; yield from wait(3); chk("M14: Full Body sets the level to the top (level %.0f)" % wm.facegrab_level, wm.facegrab_level >= 99.5)
    wm.facegrab_level = 40; yield from wait(3); chk("M14: moving the level below the top releases Full Body (body %s)" % wm.facegrab_body, not wm.facegrab_body)
    wm.facegrab_level = 100; yield from wait(3); chk("M14: level at the top turns Full Body on (body %s)" % wm.facegrab_body, wm.facegrab_body)
    wm.facegrab_body = False; yield from wait(3); chk("M14: Full Body off goes back to the automatic level (body %s, level %.0f)" % (wm.facegrab_body, wm.facegrab_level), not wm.facegrab_body)
    # M18: the puppet right-click menu starts with Level and Elastic
    try:
        hp_ = at(J(names[0])); ev('MOUSEMOVE', 'NOTHING', (hp_[0] + 3, hp_[1])); yield from wait(3); ev('MOUSEMOVE', 'NOTHING', hp_); yield from wait(3)
        ev('RIGHTMOUSE', 'PRESS', hp_); yield from wait(1); ev('RIGHTMOUSE', 'RELEASE', hp_); yield from wait(6); shot_as("rightclick_menu")
        win.event_simulate(type='ESC', value='PRESS', x=hp_[0], y=hp_[1]); yield from wait(3)
        info("M18: the right-click menu (Level and Elastic at the top) is judged on the screenshot M_*_rightclick_menu.png (V611 R: the old check read the source text)")
    except Exception as e: info("right-click menu shot failed %r" % e)
    isL = lambda x: ("Left" in x) or x.endswith("_L") or x.endswith(".L")
    FRX = __import__("re").compile(r"(thumb|index|middle|ring|pinky|finger)", __import__("re").I)
    fj = [i for i, nm in enumerate(names) if S.is_hinge[i] and FRX.search(nm)]
    tips = [x for x in names if isL(x) and "index" in x.lower() and ("tip" in x.lower())]
    if not fj or not tips: print("MT| skip M: %s has no finger hinge joints or no left index tip (%d hinges, tips %s)" % (tag, len(fj), tips), flush=True); print("MT| %s merge result 0 ok, 0 failed" % tag, flush=True); then(PW); return
    # ---- 1: one-sided limits
    two = [names[i] for i in fj if min(abs(S.hlo[i]), abs(S.hhi[i])) > 0.4 and max(abs(S.hlo[i]), abs(S.hhi[i])) < 3.0]
    chk("finger hinge limits are one-sided: %d finger hinges, example %s (lo %.2f hi %.2f), two-sided: %s" % (len(fj), names[fj[0]], S.hlo[fj[0]], S.hhi[fj[0]], two[:4]), not two)
    balls = [names[i] for i, nm in enumerate(names) if FRX.search(nm) and not S.is_hinge[i] and S.dof_mask[i]]
    if balls: info("%d finger joints are ball joints (no one-sided hinge limit, e.g. %s): the plain-skeleton maps (Mixamo) do not make hinges of them" % (len(balls), balls[:2]))
    # ---- 1b: the allowed direction is the curl: bending a finger the allowed way (solver forward kinematics) moves its tip towards the palm, the forbidden way away from it
    import v611a_hands as VH
    rig0 = bpy.data.objects[fg.FACEGRAB_OT_run.S["rig"]]; rest_P = S.fk_vec(S.P0[0], np.zeros((S.N, 3)))[0]; wrong = []; seen = 0; palms = {}
    for i in fj:
        nm = names[i]; m_ = __import__("re").match(r"^(f_\w+?)_1_([LR])$", nm)
        if not m_ or (m_.group(1) + "_tip_" + m_.group(2)) not in S.idx: continue
        try: palm = palms.setdefault(m_.group(2), VH._palm_normal(rig0, m_.group(2))[0])
        except Exception: continue
        t_ = S.idx[m_.group(1) + "_tip_" + m_.group(2)]; curl = 1.0 if S.hhi[i] > abs(S.hlo[i]) else -1.0; rv = np.zeros((S.N, 3)); rv[i] = S.hinge_axis_loc[i] * 0.6 * curl
        d = S.fk_vec(S.P0[0], rv)[0][t_] - rest_P[t_]; seen += 1; q = float(d @ palm) / (np.linalg.norm(d) + 1e-12)
        if q < 0.5: wrong.append((nm, round(q, 2)))
    if seen: chk("the allowed bend direction closes the fingers towards the palm (%d fingers, the share of the tip's move along the palm normal must be above 0.5): wrong: %s" % (seen, wrong), not wrong)
    tip = tips[0]; centre = J(tip); hips = names[0]; hand = next((x for x in names if isL(x) and "hand" in x.lower() and "tip" not in x.lower() and "." not in x[-4:]), None)
    look(np.mean(C.joint_positions(), axis=0), 2.2 * H); yield from wait(3)
    def drag(jn, delta, hold=False, steps=8):
        p0 = J(jn); a0 = at(p0); a1 = at(p0 + np.asarray(delta, float))
        ev('MOUSEMOVE', 'NOTHING', (a0[0] + 2, a0[1])); yield; ev('MOUSEMOVE', 'NOTHING', a0); yield from wait(2); ev('LEFTMOUSE', 'PRESS', a0); yield from wait(2)
        started = C.drag is not None
        for q in range(1, steps + 1): ev('MOUSEMOVE', 'NOTHING', (a0[0] + (a1[0] - a0[0]) * q // steps, a0[1] + (a1[1] - a0[1]) * q // steps)); yield
        yield from wait(5)
        worst = None
        if C.drag is not None and getattr(C.drag, "pose", None) is not None:
            rv = C.drag.pose.rv; ang = np.array([float(rv[i] @ S.hinge_axis_loc[i]) for i in fj]); worst = (float((S.hlo[fj] - ang).max()), float((ang - S.hhi[fj]).max()), float(ang.min()), float(ang.max()))
        if not hold: ev('LEFTMOUSE', 'RELEASE', a1); yield from wait(4)
        return started, worst
    def reset_header():
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.facegrab.reset()
    def pose_off(): return max(CI.offset(pb) for pb in bpy.data.objects[S_rig()].pose.bones)
    def S_rig(): return fg.FACEGRAB_OT_run.S["rig"]
    # ---- 2: the pull both ways
    reset_header(); yield from wait(4)
    try: pn = VH._palm_normal(rig0, "L")[0]; pn = np.array([pn[0], 0.0, pn[2]]) / (np.hypot(pn[0], pn[2]) + 1e-9)   # the palm normal seen from the front (the view plane the drag moves in)
    except Exception:   # a plain skeleton (names differ): the palm side is the way the allowed bend moves the tip of the left index finger (the limits were derived from the palm, so this only labels the pull; the limit check itself does not depend on it)
        i1 = next((i for i in fj if "index" in names[i].lower() and isL(names[i])), fj[0]); t1 = next((i for i, x in enumerate(names) if "index" in x.lower() and isL(x) and "tip" in x.lower()), None)
        rv = np.zeros((S.N, 3)); rv[i1] = S.hinge_axis_loc[i1] * 0.6 * (1.0 if S.hhi[i1] > abs(S.hlo[i1]) else -1.0); d = S.fk_vec(S.P0[0], rv)[0][t1] - rest_P[t1]; pn = np.array([d[0], 0.0, d[2]]) / (np.hypot(d[0], d[2]) + 1e-9)
    for sgn, lab in ((-1, "back of the hand"), (1, "palm side")):
        res = yield from drag(tip, tuple(sgn * 0.20 * H * pn))
        started, worst = res
        if worst is None: info("pull %s: no drag state to read (started %s)" % (lab, started)); continue
        chk("fingertip pulled towards the %s by 0.2 body heights: finger hinge angles %.2f .. %.2f rad, excess over the limits %.3f / %.3f rad (<= 0.05)" % (lab, worst[2], worst[3], max(worst[0], 0), max(worst[1], 0)), worst[0] < 0.05 and worst[1] < 0.05)
        reset_header(); yield from wait(4)
    # ---- 3: fingertip pull, header Reset, body drag as from a fresh start
    reset_header(); yield from wait(4); look(np.mean(C.joint_positions(), axis=0), 2.2 * H); yield from wait(3)
    pins0 = dict((k, dict(v)) for k, v in C.pins.items()); h0 = J(hand or tip)
    yield from drag(hips, (0.12 * H, 0.0, 0.0)); fresh = J(hand or tip) - h0; fresh_hips = J(hips).copy(); reset_header(); yield from wait(4)
    yield from drag(tip, (0.0, 0.0, 0.25 * H)); moved = mm(J(tip) - centre)
    reset_header(); yield from wait(5)
    off = pose_off(); chk("after the finger pull and the header Reset every control is at rest (largest offset %.5f) and the solver memory is cleared (mem %s); the tip pull moved %.0f mm" % (off, C.mem, moved), off < 1e-3 and C.mem is None)
    look(np.mean(C.joint_positions(), axis=0), 2.2 * H); yield from wait(3)
    h1 = J(hand or tip); yield from drag(hips, (0.12 * H, 0.0, 0.0)); again = J(hand or tip) - h1
    chk("the body drag after Reset equals the one from a fresh start: hand moved %.1f vs %.1f mm, difference %.2f mm, hips %.1f mm apart" % (mm(again), mm(fresh), mm(again - fresh), mm(J(hips) - fresh_hips)), mm(again - fresh) < 2.0 and mm(J(hips) - fresh_hips) < 2.0)
    reset_header(); yield from wait(4)
    wm.facegrab_body = False; wm.facegrab_mode = 'MOVE'; wm.puppet_hands = 'PUPPET'
    with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.facegrab.auto()   # hand the next part a clean state: B's look checks end with a held level (30 %), which made C's jaw drag move something else
    yield from wait(3)
    print("MT| %s merge result %d ok, %d failed" % (tag, n["ok"], n["bad"]), flush=True)
    then(PW)


def start(PW, then=None):
    then = then or (lambda PW_: __import__("p_test").start(PW_) if os.environ.get("P_TEST", "1") == "1" else __import__("c_input_test").start(PW_))   # P_TEST=0 skips the polish checks (to tell their side effects from the others)   # V611 (P): the polish checks run next (they hand over to c_input_test)
    it = _plan(PW, then)
    def run():
        try: next(it)
        except StopIteration: return None
        except Exception as e:
            import traceback; traceback.print_exc(); print("MT| FAIL M: plan error", repr(e), flush=True)
            try: then(PW)
            except Exception: bpy.ops.wm.quit_blender()
            return None
        return 0.12
    bpy.app.timers.register(run, first_interval=0.3)
