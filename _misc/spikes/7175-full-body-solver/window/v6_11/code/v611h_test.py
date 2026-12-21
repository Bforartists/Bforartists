"""v611h_test.py - V611 (H2): the gestures and keys of the Puppet tool on other keymaps (real window, simulated events). Run alone: H_ONLY=1 (h.sh). The keyconfig and the Preferences > Input
switches are changed in THIS window's private settings only (the launcher starts with --factory-startup and its own config folder; nothing is saved).
For each of: Bforartists (default), Blender with left-click select, Blender with right-click select, Industry Compatible, each with and without Emulate 3 Button Mouse:
  * the six gestures (move, rotate, twist, scale, bend, smooth): taken by the tool, or passed to the viewport (the view turns); compared with the HAND-WRITTEN table of each preset's navigation (v611s_util.NAV), NOT with
    what v611_gestures.lost() predicts (V611 S-H: that was circular); lost() itself is checked against the same table
  * navigation probes on empty space from the same table (Bforartists: MMB pans, Alt+MMB orbits, RMB drag orbits; Blender: MMB orbits; Industry Compatible: Alt+LMB orbit, Alt+MMB pan, Alt+RMB zoom, plain MMB nothing)
  * S1: a customised keymap (keyconfigs.user): view rotate bound to Ctrl+RMB drag, an Industry Alt+LMB orbit switched off, an Alt orbit with Ctrl = ANY; S2: a right press whose release never arrives
  * plain right click: the tool's context menu;  MMB orbit, plain wheel zoom: navigation;  P O L J U C Backspace Home Page Down and Ctrl + wheel: reach the tool
Prints `MT| H row ...` lines and a table `MT| HTABLE ...`, checks `MT| ok / FAIL H: ...`."""
import bpy, os, math, time
import numpy as np
from bpy_extras import view3d_utils
import face_grab as fg
import v611s_util as SU


def _gen(PW, then):
    S = fg.FACEGRAB_OT_run.S; C = PW.CORE; win = bpy.context.window_manager.windows[0]; wm = bpy.context.window_manager; rname = bpy.context.object.name; tag = os.environ.get("MARRY_TAG", "rig"); n = dict(ok=0, bad=0)
    a = next(a for a in win.screen.areas if a.type == 'VIEW_3D'); r = next(x for x in a.regions if x.type == 'WINDOW'); sp = a.spaces.active
    rig = lambda: bpy.data.objects[rname]; SS = C.R.S; names = list(SS.names); H = float(C.R.height_world)
    import v611_gestures as G
    def chk(t, ok): n["ok" if ok else "bad"] += 1; print("MT|", "ok  " if ok else "FAIL", "H:", t, flush=True)
    def info(t): print("MT| info H:", t, flush=True)
    def at(p): q = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, p); return int(r.x + q.x), int(r.y + q.y)
    def ev(t, v, p, **m): win.event_simulate(type=t, value=v, x=int(p[0]), y=int(p[1]), **m)
    def J(jn): C.dirty = True; return C.joint_positions()[SS.idx[jn]].copy()
    def wait(k=3):
        for _ in range(k): yield
    def look(p, dist):
        sp.region_3d.view_location = p; sp.region_3d.view_distance = dist; a.tag_redraw()
        try:
            with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.wm.redraw_timer(type='DRAW_WIN', iterations=1)
        except Exception: pass
    def skin_here(p):
        P = S["ops"].world.read(); d = np.linalg.norm(P - p, axis=1); c = np.argsort(d)[:60]; eye = np.array(sp.region_3d.view_matrix.inverted().translation); return at(P[c[np.argmin(np.linalg.norm(P[c] - eye, axis=1))]])
    def settle(q, k=8):
        ev('MOUSEMOVE', 'NOTHING', (q[0] + 3, q[1] + 1)); yield from wait(2); ev('MOUSEMOVE', 'NOTHING', q); yield from wait(k)
    def reset():
        C.reset_pose(); C.pins.clear(); C.save_pins(); C.mem = None; C.dirty = True; bpy.context.view_layer.update(); C.skin.invalidate(); S["stale"] = True
    isR = lambda x: ("Right" in x) or x.endswith("_R") or x.endswith(".R")
    handR = next((x for x in names if isR(x) and (x.endswith("RightHand") or x == "hand_R")), None); farmR = next((x for x in names if isR(x) and (x.endswith("RightForeArm") or x == "farm_R")), None)
    while not S.get("ready"): yield
    yield from wait(3)
    prefs = bpy.context.preferences; inp = prefs.inputs; wmk = wm.keyconfigs
    base_view = (sp.region_3d.view_location.copy(), sp.region_3d.view_rotation.copy(), sp.region_3d.view_distance)
    def rot_diff(q0): return math.degrees(sp.region_3d.view_rotation.rotation_difference(q0).angle)
    def warm():
        w_ = (r.x + 60, r.y + r.height // 2); ev('MOUSEMOVE', 'NOTHING', w_); yield from wait(2); ev('LEFTMOUSE', 'PRESS', w_); yield from wait(2); ev('LEFTMOUSE', 'RELEASE', w_); yield from wait(4)
    def taken():   # did the tool start a drag / stroke
        return C.drag is not None or S.get("drag") is not None or S.get("smooth") is not None
    def drag_probe(btn, mods, p0, dpx=(40, -30)):
        """press at p0 with the modifiers, move, report (tool took it, view rotation change in degrees)"""
        q0 = sp.region_3d.view_rotation.copy(); d0 = sp.region_3d.view_distance; look_ok = True
        yield from settle(p0, 8)
        ev(btn, 'PRESS', p0, **mods); yield from wait(3)
        for k in range(1, 7): ev('MOUSEMOVE', 'NOTHING', (p0[0] + dpx[0] * k // 6, p0[1] + dpx[1] * k // 6), **mods); yield from wait(2)
        t = taken(); mode = wm.facegrab_mode
        ev(btn, 'RELEASE', (p0[0] + dpx[0], p0[1] + dpx[1]), **mods); yield from wait(5)
        rot = rot_diff(q0); dist = abs(sp.region_3d.view_distance - d0)
        return t, rot, dist, mode
    def restore_view():
        sp.region_3d.view_rotation = base_view[1]; look(base_view[0], base_view[2]); yield from wait(3)
    def cancel_all():
        for _ in range(2):
            ev('ESC', 'PRESS', (r.x + 100, r.y + 100)); yield from wait(2)
        reset(); yield from wait(3)

    configs = []
    for kcname, sel in (("Bforartists", None), ("Blender", "LEFT"), ("Blender", "RIGHT"), ("Industry_Compatible", None)):
        for emu in (False, True): configs.append((kcname, sel, emu))
    only = os.environ.get("H_CONFIGS")
    if only: configs = [c for i, c in enumerate(configs) if str(i) in only.split(",")]
    TABLE = []
    for kcname, sel, emu in configs:
        label = "%s%s%s" % (kcname, "/" + sel.lower() + "-click select" if sel else "", " + Emulate3Btn" if emu else "")
        try:
            path = bpy.utils.preset_find(kcname, "keyconfig")
            if path is None: info("%s: preset not found" % label); continue
            bpy.ops.preferences.keyconfig_activate(filepath=path); yield from wait(6)
            kc = wmk.active
            if sel:
                try: kc.preferences.select_mouse = sel
                except Exception as e: info("select_mouse not set: %r" % (e,))
            inp.use_mouse_emulate_3_button = emu; yield from wait(6)
            with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.wm.tool_set_by_id(name='puppet.tool')   # the tool's keymap is built again on the new keyconfig
            yield from wait(8); G.lost(refresh=True)
        except Exception as e:
            import traceback; info("%s: switch failed %r %s" % (label, e, traceback.format_exc()[-300:])); continue
        pred = dict(G.lost()); preset = kcname; exp = SU.expected_lost(preset, emu); info("=== %s (active keyconfig %r): detector says lost %s, hand-written table says %s" % (label, wmk.active.name, sorted(pred), sorted(exp)))
        chk("%s: the detector's lost gestures %s equal the hand-written table %s" % (label, sorted(pred), sorted(exp)), set(pred) == exp)   # V611 (S-H): the table is written from the keymap data files, the detector from the live keymap
        yield from restore_view(); wm.facegrab_mode = 'MOVE'; wm.facegrab_body = False; look(np.mean(C.joint_positions(), axis=0), 1.8 * H); yield from wait(4)
        yield from warm(); reset(); yield from wait(3)
        row = dict(label=label, lost=sorted(pred))
        res = {}
        hp = at(J(handR)); look(np.mean(C.joint_positions(), axis=0), 1.8 * H); yield from wait(3)
        # ---- the six gestures
        def mid_arm(): return skin_here((J(farmR) + J(handR)) / 2)
        tests = (("move", 'LEFTMOUSE', {}, lambda: at(J(handR))), ("rotate", 'LEFTMOUSE', dict(ctrl=True), mid_arm), ("twist", 'LEFTMOUSE', dict(alt=True), mid_arm),
                 ("scale", 'RIGHTMOUSE', dict(ctrl=True), mid_arm), ("bend", 'RIGHTMOUSE', dict(alt=True), mid_arm), ("smooth", 'LEFTMOUSE', dict(shift=True), mid_arm))
        for gid, btn, mods, where in tests:
            yield from restore_view(); look(np.mean(C.joint_positions(), axis=0), 1.8 * H); yield from wait(3)
            if gid in ("rotate", "twist", "scale", "bend", "smooth"): look(J(farmR), 0.9 * H); yield from wait(3)
            wm.facegrab_mode = 'MOVE'; yield from wait(2)
            t, rot, dist, mode = yield from drag_probe(btn, mods, where())
            yield from cancel_all()
            want = gid not in exp   # V611 (S-H): expected from the hand-written table, not from G.lost() (the check passed whenever the detector missed a navigation binding)
            res[gid] = ("tool" if t else ("view" if rot > 1.0 or dist > 1e-4 else "nothing"))
            emu_only = emu and gid == "twist" and "twist" not in SU.expected_lost(preset, False)   # Emulate 3 Button Mouse acts in the window system's own event path, which simulated events bypass: the orbit cannot be seen, only that the tool left the press alone
            info("%s: %s -> %s (tool took it %s, expected %s, view turned %.1f deg, mode seen %s)" % (label, gid, res[gid], t, want, rot, mode))
            if emu_only:
                res[gid] = "SKIP"; print("MT| SKIP H: %s: %s: Emulate 3 Button Mouse is not visible to simulated events, so the orbit cannot be shown (the tool left the press alone: %s)" % (label, gid, not t), flush=True)
            else:
                ok = (t == want) and (want or gid in ("scale", "bend", "smooth") or rot > 1.0 or dist > 1e-4)   # a lost left-button gesture must orbit / zoom the view; a lost right-button gesture only has to be left alone (its navigation is probed below)
                chk("%s: %s %s" % (label, gid, "is taken by the tool" if want else "is left to navigation (%s)" % (pred.get(gid) or "hand-written table")), ok)
            yield from wait(2)
        # ---- plain right click: the tool's menu
        yield from restore_view(); look(np.mean(C.joint_positions(), axis=0), 1.8 * H); yield from wait(3)
        C.pie_joint = "none"; p = at(J(handR)); yield from settle(p, 8); ev('RIGHTMOUSE', 'PRESS', p); yield from wait(1); ev('RIGHTMOUSE', 'RELEASE', p); yield from wait(6)
        with bpy.context.temp_override(window=win, area=a, region=r): info("RMB diag: clash %s press poll %s open poll %s rmb_mode %s" % (G.rmb_press_clash(), bpy.ops.puppet.context_press.poll(), bpy.ops.puppet.context_open.poll(), PW.rmb_mode(bpy.context)))
        menu_ok = C.pie_joint == handR; ev('ESC', 'PRESS', p); yield from wait(4); res["rmb menu"] = "tool" if menu_ok else "NO"
        chk("%s: plain right click over a joint opens the tool's menu" % label, menu_ok)
        # ---- navigation on empty space, from the hand-written table of the preset (V611 S-H: Industry Compatible has no plain MMB orbit: its probes are Alt+LMB / Alt+MMB / Alt+RMB and plain MMB = nothing)
        yield from restore_view(); far = None
        for fx in (0.08, 0.92, 0.5):
            for fy in (0.12, 0.88, 0.5):
                p_ = (r.x + int(r.width * fx), r.y + int(r.height * fy))
                try: hit = C.skin_hit(r, sp.region_3d, p_[0] - r.x, p_[1] - r.y); j_ = C.pick(r, sp.region_3d, p_[0] - r.x, p_[1] - r.y, 30.0)
                except Exception: hit = 1; j_ = 1
                if hit is None and j_ is None and far is None: far = p_
        far = far or (r.x + 300, r.y + r.height // 2); nav_bad = []; nav_seen = {}
        for (btn, mods_), effect in SU.NAV.get(preset, {}).items():
            if btn == "RIGHTMOUSE" and mods_ == () and preset != "Bforartists": continue
            yield from restore_view(); q0 = sp.region_3d.view_rotation.copy(); l0 = sp.region_3d.view_location.copy(); d0 = sp.region_3d.view_distance; mk = {m_: True for m_ in mods_}
            ev('MOUSEMOVE', 'NOTHING', far, **mk); yield from wait(2); ev(btn, 'PRESS', far, **mk); yield from wait(2)
            for k in range(1, 7): ev('MOUSEMOVE', 'NOTHING', (far[0] + 12 * k, far[1] + 6 * k), **mk); yield from wait(1)
            ev(btn, 'RELEASE', (far[0] + 72, far[1] + 36), **mk); yield from wait(4)
            rot_ = rot_diff(q0); mv_ = (sp.region_3d.view_location - l0).length; zm_ = abs(sp.region_3d.view_distance - d0)
            seen = "rotate" if rot_ > 1.0 else "move" if mv_ > 1e-4 else "zoom" if zm_ > 1e-4 else "nothing"; nav_seen["%s%s" % ("+".join(m_.title() for m_ in mods_) + "+" if mods_ else "", btn[:3])] = seen
            if seen != effect: nav_bad.append((btn, mods_, effect, seen))
        res["nav"] = "view" if not nav_bad else "NO"
        chk("%s: navigation on empty space matches the hand-written table %s%s" % (label, nav_seen, "" if not nav_bad else " MISMATCH %s" % nav_bad), not nav_bad)
        yield from restore_view(); d0 = sp.region_3d.view_distance; ev('WHEELUPMOUSE', 'PRESS', far); yield from wait(4); wz = sp.region_3d.view_distance != d0; res["wheel zoom"] = "view" if wz else "NO"
        chk("%s: the plain wheel zooms (%s)" % (label, wz), wz)
        # ---- keys over a joint
        yield from restore_view(); look(np.mean(C.joint_positions(), axis=0), 1.8 * H); yield from wait(3); reset(); wm.facegrab_mode = 'MOVE'; wm.facegrab_body = False
        sc_ = bpy.context.scene; sc_.tool_settings.use_keyframe_insert_auto = False
        p = at(J(handR)); keys = {}
        def key(k, **m):
            ev(k, 'PRESS', p, **m); yield; ev(k, 'RELEASE', p, **m); yield from wait(4)
        yield from settle(p, 10)
        for k, f in (("P", lambda: C.pins.get(handR, {}).get("loc") is not None), ("O", lambda: C.pins.get(handR, {}).get("rot") is not None), ("L", lambda: bool(C.pins.get(handR, {}).get("stop"))),
                     ("J", lambda: bool(C.pins.get(handR, {}).get("lrot"))), ("U", lambda: bool(C.pins.get(handR, {}).get("stop")) and bool(C.pins.get(handR, {}).get("lrot")))):
            C.pins.clear(); yield from key(k); keys[k] = bool(f()); C.pins.clear()
        C.toggle(handR, "PIN_LOC"); yield from wait(2); had = bool(C.pins); yield from key("C"); keys["C"] = had and not C.pins
        bj = next((j_ for j_ in names if j_ in C.R.map["fk"] and "spine" in j_.lower()), names[0]); ctl = C.R.map["fk"].get(bj, {}).get("control"); p_hand = p; p = at(J(bj))   # Backspace is probed on a spine joint: over a forearm the "straighten the bend" rule may take it first
        if ctl:
            pb = rig().pose.bones[ctl]
            if pb.rotation_mode == 'QUATERNION': pb.rotation_quaternion = (0.9, 0.2, 0.1, 0.0); pb.rotation_quaternion.normalize()
            else: pb.rotation_euler = (0.3, 0.2, 0.1)
            bpy.context.view_layer.update(); C.dirty = True; yield from settle(p, 8); yield from key('BACK_SPACE')
            info("Backspace probe: control %s mode %s lock %s rot now %s hover %s" % (ctl, pb.rotation_mode, tuple(pb.lock_rotation), tuple(pb.rotation_quaternion) if pb.rotation_mode == 'QUATERNION' else tuple(pb.rotation_euler), C.hover))
            keys["Backspace"] = (abs(pb.rotation_quaternion[0] - 1) < 1e-4) if pb.rotation_mode == 'QUATERNION' else max(abs(x) for x in pb.rotation_euler) < 1e-4
        p = p_hand; yield from settle(p, 6)
        wm.facegrab_level = 30; yield from wait(3); lv0 = S.get("level"); yield from key('HOME'); keys["Home"] = S.get("level") is None and lv0 is not None
        wm.facegrab_body = True; yield from wait(3); yield from key('PAGE_DOWN'); keys["Page Down"] = not wm.facegrab_body
        wm.facegrab_body = False; wm.facegrab_level = 50; yield from wait(3); l0 = wm.facegrab_level; ev('WHEELUPMOUSE', 'PRESS', p, ctrl=True); yield from wait(4); keys["Ctrl+wheel"] = wm.facegrab_level != l0
        info("mode after the keys: %s" % wm.facegrab_mode)
        for k, v in keys.items(): res[k] = "tool" if v else "NO"
        chk("%s: keys reach the tool: %s" % (label, {k: v for k, v in keys.items()}), all(keys.values()))
        # ---- G2: the plain wheel and Ctrl + wheel in a body drag (V611 S-H: the view must really change / not change)
        yield from restore_view(); look(np.mean(C.joint_positions(), axis=0), 1.8 * H); yield from wait(3); reset(); wm.facegrab_mode = 'MOVE'; wm.facegrab_body = False; yield from wait(3)
        p0 = at(J(handR)); yield from settle(p0, 8); ev('LEFTMOUSE', 'PRESS', p0); yield from wait(3); started = C.drag is not None
        for k in range(1, 4): ev('MOUSEMOVE', 'NOTHING', (p0[0], p0[1] - 8 * k)); yield from wait(2)
        d0 = sp.region_3d.view_distance; ev('WHEELUPMOUSE', 'PRESS', (p0[0], p0[1] - 24)); yield from wait(5); d1 = sp.region_3d.view_distance
        v0_ = (sp.region_3d.view_location.copy(), sp.region_3d.view_distance); ev('WHEELDOWNMOUSE', 'PRESS', (p0[0], p0[1] - 24), ctrl=True); yield from wait(4)
        same_ = (sp.region_3d.view_location - v0_[0]).length < 1e-6 and abs(sp.region_3d.view_distance - v0_[1]) < 1e-6; alive_ = C.drag is not None
        ev('LEFTMOUSE', 'RELEASE', (p0[0], p0[1] - 24)); yield from wait(5)
        if wz: chk("%s: G2 body drag: the plain wheel navigates (view distance %.3f -> %.3f)" % (label, d0, d1), started and d1 != d0); res["G2"] = "view" if d1 != d0 else "NO"
        else: print("MT| SKIP H: %s: G2 plain wheel in a drag: a simulated wheel does not zoom at idle here" % label, flush=True); res["G2"] = "SKIP"
        chk("%s: G2 body drag: Ctrl + wheel does nothing: the view is unchanged (%s) and the drag is alive (%s)" % (label, same_, alive_), started and same_ and alive_)
        # ---- G3: right click over empty space opens the tool's popup (and not Blender's own context menu too)
        yield from restore_view(); look(np.mean(C.joint_positions(), axis=0), 1.8 * H); yield from wait(3); reset(); spy = SU.MenuSpy(PW).start()
        ev('MOUSEMOVE', 'NOTHING', far); yield from wait(3); ev('RIGHTMOUSE', 'PRESS', far); yield from wait(1); ev('RIGHTMOUSE', 'RELEASE', far); yield from wait(8); spy.stop()
        g3_ok = spy.tool == [None] and not spy.other; res["G3"] = "tool" if g3_ok else "NO"
        chk("%s: G3 right click over empty space opens the tool's popup once (popups %s) and not Blender's context menu (%s)" % (label, spy.tool, spy.other), g3_ok)
        ev('ESC', 'PRESS', far); yield from wait(4)
        # ---- S2: a right press whose release never arrives (only where the keymap has its own plain right press, so the tool's press modal runs)
        if G.rmb_press_clash():
            def lost_release(tagx):
                yield from restore_view(); d0 = sp.region_3d.view_distance; spy_ = SU.MenuSpy(PW).start()
                ev('MOUSEMOVE', 'NOTHING', far); yield from wait(3); ev('RIGHTMOUSE', 'PRESS', far); yield from wait(3)
                mods0 = SU.running_modals(win); running0 = any("context_press" in m_.lower() for m_ in mods0); info('%s: S2 modal operators right after the press: %s' % (label, mods0)); ev('WHEELUPMOUSE', 'PRESS', far); yield from wait(4); wheel_mid = sp.region_3d.view_distance != d0
                for _ in range(30): yield   # about 3.6 s without a release
                running1 = any("context_press" in m_.lower() for m_ in SU.running_modals(win)); d1_ = sp.region_3d.view_distance; ev('WHEELUPMOUSE', 'PRESS', far); yield from wait(4); wheel_after = sp.region_3d.view_distance != d1_
                ev('RIGHTMOUSE', 'RELEASE', far); yield from wait(5); late_menu = len(spy_.tool); spy_.stop()
                ev('ESC', 'PRESS', far); yield from wait(3)   # closes a popup the (old) late release may have opened and ends a modal that is still running
                return running0, wheel_mid, running1, wheel_after, late_menu
            r_ = yield from lost_release("new")
            info("%s: S2 lost release: modal started %s, wheel passes through while it runs %s, modal still running after 3.6 s %s, wheel works afterwards %s, popups from the late release %d" % ((label,) + r_))
            if not r_[0]: print("MT| SKIP H: %s: S2 the press modal did not start on this keymap (rmb_press_clash %s)" % (label, G.rmb_press_clash()), flush=True)
            else: chk("%s: S2 a right press with a lost release: the wheel passes through (%s), the modal ends by itself (running after 3.6 s: %s), the viewport still answers (%s) and the late release opens no menu (%d)" % (label, r_[1], r_[2], r_[3], r_[4]), r_[1] and not r_[2] and r_[3] and r_[4] == 0)
            if r_[0] and wz:   # control: the OLD modal must show the defects, so the check above can fail
                saved = SU.old_press_modal_install(PW)
                try: o_ = yield from lost_release("old")
                finally: SU.old_press_modal_restore(PW, saved)
                chk("%s: S2 control: the old modal swallowed the wheel (%s) and was still running after 3.6 s (%s): the check above can fail" % (label, not o_[1], o_[2]), o_[0] and (not o_[1]) and o_[2])
        else: print("MT| SKIP H: %s: S2 no plain right press item on this keymap: the press modal is not used" % label, flush=True)
        TABLE.append((label, res, sorted(pred))); yield from cancel_all(); wm.facegrab_body = False; wm.facegrab_level = 50
    # ================================================================== S1: the keymap the user really has (keyconfigs.user: Preferences edits), read while the tool runs
    def wait_for(cond, secs=5.0):
        t0 = time.monotonic()
        while time.monotonic() - t0 < secs:
            if cond(): return True
            yield
        return bool(cond())
    def activate(kcname):
        path = bpy.utils.preset_find(kcname, "keyconfig"); bpy.ops.preferences.keyconfig_activate(filepath=path); yield from wait(6); inp.use_mouse_emulate_3_button = False; yield from wait(4)
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.wm.tool_set_by_id(name='puppet.tool')
        yield from wait(8); G.lost(refresh=True); yield from restore_view(); wm.facegrab_mode = 'MOVE'; wm.facegrab_body = False; look(np.mean(C.joint_positions(), axis=0), 1.8 * H); yield from wait(4); yield from warm(); reset(); yield from wait(3)
    def header_scale_present():
        import face_bridge as FB
        rec = SU.HeaderRec()
        class _F: layout = rec
        with bpy.context.temp_override(window=win, area=a, region=r): FB.draw_header(_F, bpy.context)
        return ('facegrab_mode', 'SCALE') in rec.enums
    def find_item(km, idname, typ, **want):
        """the keymap item again by what it does (a stored reference is stale after the keymap was rebuilt)"""
        for it in km.keymap_items:
            if it.idname == idname and it.type == typ and all(getattr(it, k_) == v_ for k_, v_ in want.items()): return it
        return None
    def arm_probe(btn, mods):
        yield from restore_view(); look(J(farmR), 0.9 * H); yield from wait(3)
        mp = skin_here((J(farmR) + J(handR)) / 2); t, rot, dist, mode = yield from drag_probe(btn, mods, mp); yield from cancel_all(); return t, rot, dist
    if os.environ.get("H_S1", "1") == "1" and farmR:
        yield from activate("Bforartists")
        km3 = wmk.user.keymaps.get("3D View"); info("S1: user keyconfig %r, 3D View has %d items; active keyconfig %r" % (wmk.user.name, len(km3.keymap_items) if km3 else -1, wmk.active.name))
        # --- A: view rotate bound to Ctrl + right drag on the Bforartists preset
        before = sorted(G.lost()); kmi = km3.keymap_items.new("view3d.rotate", 'RIGHTMOUSE', 'CLICK_DRAG', ctrl=True)
        seen = yield from wait_for(lambda: "scale" in G.lost())   # NOT refreshed here: the tool's own watch has to notice (poll)
        chk("S1 Ctrl + right drag bound to view rotate in keyconfigs.user: the running tool sees it without a restart (lost before %s, now %s)" % (before, sorted(G.lost())), seen and "scale" not in before and set(G.lost()) == {"scale"})
        chk("S1 the hint line no longer promises Ctrl + right drag: scale (%r)" % G.hint_text(), "scale" not in G.hint_text().lower())
        chk("S1 Scale stays on the header (the button still draws): %s" % header_scale_present(), header_scale_present())
        t, rot, dist = yield from arm_probe('RIGHTMOUSE', dict(ctrl=True))
        chk("S1 Ctrl + right drag over the character goes to navigation: the tool did not take it (%s) and the view turned %.1f deg" % (t, rot), (not t) and rot > 1.0)
        orig_k = G._keymaps; G._keymaps = lambda names: [(n_, wmk.active.keymaps.get(n_)) for n_ in names if wmk.active.keymaps.get(n_) is not None]   # the OLD reader: the preset only
        try: old_scan = G.scan()
        finally: G._keymaps = orig_k
        chk("S1 control: the old reader (preset keyconfig only) would not see the binding (%s): the checks above can fail" % sorted(old_scan), "scale" not in old_scan)
        km3 = wmk.user.keymaps.get('3D View'); it_ = find_item(km3, 'view3d.rotate', 'RIGHTMOUSE', ctrl=1, value='CLICK_DRAG'); km3.keymap_items.remove(it_) if it_ else info('S1: the added item was not found again')
        gone = yield from wait_for(lambda: "scale" not in G.lost())
        chk("S1 removing the binding gives Ctrl + right drag back to the tool (lost now %s)" % sorted(G.lost()), gone)
        # --- C: an Alt orbit that ignores Ctrl (modifier value ANY = -1)
        kmi = km3.keymap_items.new("view3d.rotate", 'LEFTMOUSE', 'PRESS', alt=True); kmi.ctrl = -1
        seen = yield from wait_for(lambda: "twist" in G.lost())
        chk("S1 an Alt + left orbit with Ctrl = ANY (-1) takes Alt + left drag from the tool: lost %s (ctrl value %r)" % (sorted(G.lost()), kmi.ctrl), seen and "rotate" not in G.lost())
        t, rot, dist = yield from arm_probe('LEFTMOUSE', dict(alt=True))
        chk("S1 Alt + left drag over the character orbits (tool took it %s, view turned %.1f deg)" % (t, rot), (not t) and rot > 1.0)
        orig_m = G._mod_ok; G._mod_ok = lambda val, want: bool(val) == want   # the OLD reading of a modifier: bool(-1) is True
        try: old_scan = G.scan()
        finally: G._mod_ok = orig_m
        chk("S1 control: reading ANY as 'held' (the old way) misses it (%s)" % sorted(old_scan), "twist" not in old_scan)
        km3 = wmk.user.keymaps.get('3D View'); it_ = find_item(km3, 'view3d.rotate', 'LEFTMOUSE', alt=1, ctrl=-1); km3.keymap_items.remove(it_) if it_ else info('S1: the ANY item was not found again'); yield from wait_for(lambda: "twist" not in G.lost())
        # --- B: Industry Compatible, the user switched off its Alt + left orbit
        yield from activate("Industry_Compatible"); item = None
        for kn in ("3D View", "3D View Generic", "Window", "Screen"):
            km_ = wmk.user.keymaps.get(kn)
            for it in (km_.keymap_items if km_ else ()):
                if it.idname == "view3d.rotate" and it.type == 'LEFTMOUSE' and it.alt == 1 and item is None: item = it
        if item is None: print("MT| SKIP H: S1 Industry Compatible: its Alt + left orbit item was not found in keyconfigs.user", flush=True)
        else:
            had = "twist" in G.lost(); item.active = False
            off = yield from wait_for(lambda: "twist" not in G.lost())
            chk("S1 Industry Compatible with its Alt + left orbit switched off in Preferences: Alt + left drag is the tool's again (lost before %s)" % had, had and off)
            t, rot, dist = yield from arm_probe('LEFTMOUSE', dict(alt=True))
            chk("S1 and the tool really takes Alt + left drag then (took it %s)" % t, t)
            item.active = True; yield from wait_for(lambda: "twist" in G.lost())
    inp.use_mouse_emulate_3_button = False
    cols = ["move", "rotate", "twist", "scale", "bend", "smooth", "rmb menu", "nav", "wheel zoom", "G2", "G3", "P", "O", "L", "J", "U", "C", "Backspace", "Home", "Page Down", "Ctrl+wheel"]
    print("MT| HTABLE columns: " + " | ".join(cols), flush=True)
    for label, res, pred in TABLE: print("MT| HTABLE %-44s %s   (lost: %s)" % (label, " | ".join(res.get(c, "-") for c in cols), pred), flush=True)
    print("MT| %s H result %d ok, %d failed" % (tag, n["ok"], n["bad"]), flush=True)
    then(PW)


def start(PW, then=None):
    then = then or (lambda PW_: bpy.ops.wm.quit_blender())
    w = dict(n=0)
    def wait():
        w["n"] += 1
        if fg.FACEGRAB_OT_run.S.get("ready"):
            g = _gen(PW, then)
            def run():
                try: next(g)
                except StopIteration: return None
                except Exception as e:
                    import traceback; print("MT| FAIL H step error", repr(e), traceback.format_exc(), flush=True)
                    try: then(PW)
                    except Exception: bpy.ops.wm.quit_blender()
                    return None
                return 0.12
            bpy.app.timers.register(run, first_interval=0.3); return None
        if w["n"] > 600: print("MT| FAIL scan never finished", flush=True); bpy.ops.wm.quit_blender(); return None
        return 0.2
    bpy.app.timers.register(wait, first_interval=0.3)
