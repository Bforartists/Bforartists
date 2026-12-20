"""v611u_test.py - V611 (U / G / K): window checks of the polish pass (real window, simulated mouse and keys, Auto key on where keys are written).
Started from c_input_test (after f_test, before the error / restart checks) or alone with U_ONLY=1 (launch_user.py; quits at the end). Every check prints `MT| ok  U: ...` or `MT| FAIL U: ...`,
`MT| info U: ...` lines carry the numbers, and `MT| <rig> U result N ok, M failed` closes it. Screenshots: screens/U_<rig>_*.png.
  U1  what every UI surface draws (header, Puppet Options, sidebar panel, Tool Shelf panel, context menu): none of the removed options, no repeats between the sidebar and Puppet Options
  U2  no text label at the pointer while hovering a face / finger control (the text calls of the overlay are recorded)
  G1  Shift = Fine on body drags (move, Ctrl rotate, Alt twist), factor and no jump when pressed or released mid-drag
  G2  plain wheel during a body drag and a face drag: navigation (the view zooms), Soft limits untouched; Ctrl + wheel mid-drag does nothing
  G3  right click over empty space opens the tool's menu;  G4 Esc at idle leaves the tool running, Esc in a drag cancels it;  G5 leaving Full Body writes the level once
  K1  the first key ever on a face control (or bend property) also holds the pre-drag value from the first frame (value at frame 1 and the frame before)
  K2  channels keyed per P: whole pose (old switch) against the chain the hold needs
  K3  release blend: largest per-frame jump of the foot at the release with Release Blend 0 and 3
  K4  the contact range label is drawn only inside the range or while hovered"""
import bpy, os, re, time, math
import numpy as np
from bpy_extras import view3d_utils
import face_grab as fg


class _Rec:
    """records what a panel / menu draw puts into its layout (props, labels, operators, popovers); every sub-layout is the same recorder"""
    def __init__(self): self.items = []
    def __getattr__(self, k):
        if k.startswith("__"): raise AttributeError(k)
        def f(*a, **kw):
            if k == "prop": self.items.append(("prop", a[1] if len(a) > 1 else kw.get("property")))
            elif k in ("prop_enum", "prop_menu_enum", "props_enum", "prop_with_popover", "prop_search", "prop_tabs_enum", "prop_decorator"): self.items.append(("prop", a[1] if len(a) > 1 else kw.get("property")))   # V611 (S-U1): the recorder dropped these: a removed option drawn by one of them would not have been seen
            elif k.startswith("template_"): self.items.append(("prop", a[1] if len(a) > 1 and isinstance(a[1], str) else ("template:" + k)))   # V611 (S-U1): template_* calls are recorded too (their property name where there is one)
            elif k == "label": self.items.append(("label", kw.get("text", a[0] if a else "")))
            elif k == "operator": self.items.append(("op", kw.get("text", a[1] if len(a) > 1 else a[0] if a else "")))
            elif k == "popover": self.items.append(("popover", kw.get("panel", a[0] if a else "")))
            elif k == "menu": self.items.append(("menu", a[0] if a else ""))
            elif k == "progress": self.items.append(("label", "progress " + str(kw.get("text", ""))))
            return self
        return f
    def __setattr__(self, k, v):
        if k == "items": object.__setattr__(self, k, v)
    def props(self): return [x[1] for x in self.items if x[0] == "prop"]
    def labels(self): return [x[1] for x in self.items if x[0] in ("label", "op")]


def _gen(PW, then):
    S = fg.FACEGRAB_OT_run.S; C = PW.CORE; win = bpy.context.window_manager.windows[0]; wm = bpy.context.window_manager; rname = bpy.context.object.name; tag = os.environ.get("MARRY_TAG", "rig"); n = dict(ok=0, bad=0)
    a = next(a for a in win.screen.areas if a.type == 'VIEW_3D'); r = next(x for x in a.regions if x.type == 'WINDOW'); sp = a.spaces.active
    class _Scene:
        def __getattr__(self, k): return getattr(bpy.context.scene, k)
        def __setattr__(self, k, v): setattr(bpy.context.scene, k, v)
    sc = _Scene(); rig = lambda: bpy.data.objects[rname]; SS = C.R.S; names = list(SS.names); H = float(C.R.height_world)
    up = np.array(C.R.up, float); fwd = np.array(C.R.fwd, float); lat = np.cross(up, fwd); lat /= np.linalg.norm(lat)
    def chk(t, ok): n["ok" if ok else "bad"] += 1; print("MT|", "ok  " if ok else "FAIL", "U:", t, flush=True)
    def info(t): print("MT| info U:", t, flush=True)
    def at(p): q = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, p); return int(r.x + q.x), int(r.y + q.y)
    def ev(t, v, p, **m): win.event_simulate(type=t, value=v, x=int(p[0]), y=int(p[1]), **m)
    def J(jn): C.dirty = True; return C.joint_positions()[SS.idx[jn]].copy()
    def mm(x): return float(np.linalg.norm(x)) * 1e3
    def wait(k=3):
        for _ in range(k): yield
    def look(p, dist):
        sp.region_3d.view_location = p; sp.region_3d.view_distance = dist; a.tag_redraw()
        try:
            with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.wm.redraw_timer(type='DRAW_WIN', iterations=1)   # the projection used by at() is refreshed by a draw: force one (other windows on the same screen spot can keep this window from drawing)
        except Exception as e: pass
    def shot(nm):
        try:
            with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.screen.screenshot(filepath=os.path.join(os.environ["MARRY_TEST"], "U_%s_%s.png" % (tag, nm)))
        except Exception as e: info("screenshot %s failed %r" % (nm, e))
    def skin_here(p):
        P = S["ops"].world.read(); d = np.linalg.norm(P - p, axis=1); c = np.argsort(d)[:60]; eye = np.array(sp.region_3d.view_matrix.inverted().translation); return at(P[c[np.argmin(np.linalg.norm(P[c] - eye, axis=1))]])
    def settle_on(q, k=6):
        ev('MOUSEMOVE', 'NOTHING', (q[0] + 3, q[1] + 1)); yield from wait(2); ev('MOUSEMOVE', 'NOTHING', q); yield from wait(k)
    def reset():
        C.reset_pose(); C.pins.clear(); C.save_pins(); C.mem = None; C.dirty = True; bpy.context.view_layer.update(); C.skin.invalidate(); S["stale"] = True
    isL = lambda x: ("Left" in x) or x.endswith("_L") or x.endswith(".L"); isR = lambda x: ("Right" in x) or x.endswith("_R") or x.endswith(".R")
    handR = next((x for x in names if isR(x) and (x.endswith("RightHand") or x == "hand_R")), None); footL = next((x for x in names if x.endswith("LeftFoot") or x == "foot_L"), None)
    footR = next((x for x in names if x.endswith("RightFoot") or x == "foot_R"), None); farmR = next((x for x in names if isR(x) and (x.endswith("RightForeArm") or x == "farm_R")), None)
    while not S.get("ready"): yield
    yield from wait(3)
    if bpy.data.texts:   # a text editor from the file would take clicks (as in anim_test)
        pass
    wk_ = (r.x + 60, r.y + r.height // 2); ev('MOUSEMOVE', 'NOTHING', wk_); yield from wait(2); ev('LEFTMOUSE', 'PRESS', wk_); yield from wait(2); ev('LEFTMOUSE', 'RELEASE', wk_); yield from wait(4)   # a fresh window answers the tool keymap (hover, press) only after its first click: one click on empty space wakes it (found by the DIAG part: hover.invoke was never called before it)
    info("%s: joints %d, hand %s, forearm %s, feet %s %s, frame range %d-%d" % (tag, len(names), handR, farmR, footL, footR, sc.frame_start, sc.frame_end))
    ENV = os.environ.get("U_PARTS", "UI,G,K")
    keep_ = dict(ui=sp.show_region_ui, loc=sp.region_3d.view_location.copy(), dist=sp.region_3d.view_distance, rot=sp.region_3d.view_rotation.copy(), fr=sc.frame_current, f0=sc.frame_start, f1=sc.frame_end, auto=sc.tool_settings.use_keyframe_insert_auto)   # what the checks that run after this one expect to find again (the error / restart checks aim with the projection of this view)
    if "DIAG" in ENV:   # why does the body hover not answer (diagnosis, U_PARTS=DIAG)
        look(np.mean(C.joint_positions(), axis=0), 1.8 * H); yield from wait(4)
        calls_ = []; oi_ = PW.PUPPET_OT_hover.invoke
        def inv_(self, context, event): calls_.append((event.type, event.value, event.mouse_region_x, event.mouse_region_y)); return oi_(self, context, event)
        PW.PUPPET_OT_hover.invoke = inv_
        for rep in range(4):
            p0 = at(J(handR)); ev('MOUSEMOVE', 'NOTHING', (p0[0] + 4, p0[1])); yield from wait(3); ev('MOUSEMOVE', 'NOTHING', p0); yield from wait(6)
            with bpy.context.temp_override(window=win, area=a, region=r):
                ctx = bpy.context
                info("DIAG rep %d: p0 %s hover %s sec %s drag %s ready %s usable %s mode %s obj %s tool_active %s keymap_tool %s" % (rep, p0, C.hover, C.hover_sec, C.drag, C.ready, PW.usable(ctx), rig().mode, ctx.object.name if ctx.object else None, PW.tool_active(ctx), PW.puppet_tool_now()))
                info("DIAG face layer: cands %s ci_pos %s choice %s level %s prefer_body %s hands %s body %s fl %.0f stale %s hover_xy %s mouse_in %s names %s" % (S.get("cands"), S.get("ci_pos"), S.get("choice"), S.get("level"), S.get("prefer_body"), getattr(wm, "puppet_hands", None), wm.facegrab_body, wm.facegrab_level, S.get("stale"), getattr(S["ops"].ov, "mouse_xy", None), getattr(S["ops"].ov, "mouse_in", None), [S["scan"].names[c] if c != fg.BODY else "BODY" for c in (S.get("cands") or [])]))
                try: j = C.pick(r, sp.region_3d, p0[0] - r.x, p0[1] - r.y, 30.0); info("DIAG pick at the dot: %s ; skin_hit %s" % (j, C.skin_hit(r, sp.region_3d, p0[0] - r.x, p0[1] - r.y)))
                except Exception as e: info("DIAG pick error %r" % (e,))
            if rep == 0:
                far_ = (r.x + 60, r.y + r.height // 2); ev('MOUSEMOVE', 'NOTHING', far_); yield from wait(3); ev('MOUSEMOVE', 'NOTHING', (far_[0] + 9, far_[1])); yield from wait(5)
                with bpy.context.temp_override(window=win, area=a, region=r): info("DIAG far point %s: status_set %s hover %s; puppet.hover poll %s; km items %s" % (far_, C.status_set, C.hover, bpy.ops.puppet.hover.poll(), [(k.idname, k.type, k.value) for km in bpy.context.window_manager.keyconfigs.active.keymaps if "uppet" in km.name for k in km.keymap_items][:5]))
            if rep == 1:
                C.pie_joint = None; ev('RIGHTMOUSE', 'PRESS', p0); yield from wait(1); ev('RIGHTMOUSE', 'RELEASE', p0); yield from wait(6); info("DIAG right click on the dot: pie_joint %s (the keymap item context_open ran: %s)" % (C.pie_joint, C.pie_joint is not None)); ev('ESC', 'PRESS', p0); yield from wait(4)
                ev('LEFTMOUSE', 'PRESS', p0); yield from wait(3); info("DIAG left press on the dot: drag %s" % (C.drag,)); ev('LEFTMOUSE', 'RELEASE', p0); yield from wait(4)
            info("DIAG hover.invoke calls so far: %d %s" % (len(calls_), calls_[-3:]))
            info("DIAG status_set %s events %s workspace tool %s" % (C.status_set, C.events, [t.idname for t in [bpy.context.workspace.tools.from_space_view3d_mode('POSE', create=False)] if t]))
            if rep == 1:
                with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.wm.tool_set_by_id(name='puppet.tool')
                yield from wait(6); info("DIAG tool set again")
            look(np.mean(C.joint_positions(), axis=0), (1.8 + 0.1 * rep) * H); yield from wait(4)
        print("MT| %s U result %d ok, %d failed" % (tag, n["ok"], n["bad"]), flush=True); then(PW); return

    # ================================================================== U1, U2: what the surfaces draw
    if "UI" in ENV:
        wm.puppet_w5.show_overlay = True
        REMOVED_PROPS = {"soft_limits", "solver", "carry_mode", "budget_ms", "release_cap_ms", "vertex_budget", "right_click"}
        REMOVED_TEXT = ("Soft limits", "Solver", "Free arm", "Step budget", "Release cap", "Vertex budget", "Right-click", "Display settings", "Pie")
        class _Fake:
            def __init__(self, lay): self.layout = lay
        surf = {}
        import face_bridge as FB, c_panels as CP
        with bpy.context.temp_override(window=win, area=a, region=r):
            ctx = bpy.context
            rec = _Rec(); S["area"] = a
            try: FB.draw_header(_Fake(rec), ctx)
            except Exception as e: info("header draw raised %r" % (e,))
            surf["header"] = rec
            rec = _Rec(); wm.puppet_w5; CP.VIEW3D_PT_puppet_options.draw(_Fake(rec), ctx); surf["Puppet Options"] = rec
            rec = _Rec(); fk = _Fake(rec); fk._contacts_box = lambda *aa: PW.VIEW3D_PT_puppet_w5._contacts_box(fk, *aa); PW.VIEW3D_PT_puppet_w5.draw(fk, ctx); surf["sidebar panel"] = rec
            rec = _Rec(); PW.draw_context_menu(rec, C, footL or names[0]); surf["context menu (joint)"] = rec
            rec = _Rec(); PW.draw_context_menu(rec, C, None); surf["context menu (empty space)"] = rec
            rec = _Rec(); FB.draw_overlay(_Fake(rec), ctx); surf["Overlays > Puppet"] = rec   # V611 (S-U1): the Overlays popover entries
            pj_ = C.pie_joint; C.pie_joint = handR or footL or names[0]; rec = _Rec(); fkp = _Fake(rec)
            try: PW.PUPPET_MT_pie.draw(fkp, ctx); surf["pie menu"] = rec   # V611 (S-U1): the pie menu (right click with the Pie Menu setting)
            except Exception as e: info("pie draw by recorder raised %r" % (e,))
            C.pie_joint = pj_
            rec = _Rec(); fk2 = _Fake(rec)
            try:
                CP.VIEW3D_PT_puppet_shelf.draw(fk2, ctx); surf["Tool Shelf panel"] = rec
            except Exception as e: info("shelf draw by recorder raised %r (the screenshot shows it)" % (e,))
        ctl_ = _Rec(); ctl_.prop_menu_enum(wm.puppet_w5, "soft_limits"); ctl_.props_enum(wm.puppet_w5, "solver"); ctl_.template_ID(wm.puppet_w5, "right_click")
        chk("U1 control: the recorder catches a removed option drawn by prop_menu_enum / props_enum / template_ID (%s)" % sorted(REMOVED_PROPS & set(p for p in ctl_.props() if p)), len(REMOVED_PROPS & set(p for p in ctl_.props() if p)) == 3)   # V611 (S-U1): proves the check can fail for those calls
        chk("U1 the recorder saw every surface incl. Overlays > Puppet and the pie menu (%s)" % sorted(surf), {"Overlays > Puppet", "pie menu", "header", "sidebar panel", "Puppet Options"} <= set(surf) and len(surf["Overlays > Puppet"].props()) >= 4 and len(surf["pie menu"].labels()) >= 4)   # V611 (S-U1): a surface that silently drew nothing (a draw error) would pass the "no removed option" checks; this fails then
        for nm, rc in surf.items(): info("SURFACE %-26s props %s | texts %s" % (nm, sorted(set(p for p in rc.props() if p)), [t for t in rc.labels() if t]))
        for nm, rc in surf.items():
            bad = sorted(REMOVED_PROPS & set(p for p in rc.props() if p)); badt = [t for t in rc.labels() if isinstance(t, str) and any(w in t for w in REMOVED_TEXT)]
            chk("U1 %s draws none of the removed options (props %s, texts %s)" % (nm, bad, badt), not bad and not badt)
        sidep = set(p for p in surf["sidebar panel"].props() if p); optp = set(p for p in surf["Puppet Options"].props() if p)
        chk("U1 the sidebar panel repeats nothing Puppet Options shows (common props: %s)" % sorted(sidep & optp), not (sidep & optp))
        chk("U1 the sidebar contacts box has Release Blend, Puppet Options has hold tolerance and blend (bake section)", "release_blend" in sidep and {"hold_tol_mm", "hold_blend", "bake_on_leave"} <= optp)
        P = wm.puppet_w5
        info("U1 internal defaults kept: soft_limits %.2f solver %s carry %s budget %.0f ms cap %.0f ms vertex_budget %d right_click %s" % (P.soft_limits, P.solver, P.carry_mode, P.budget_ms, P.release_cap_ms, P.vertex_budget, P.right_click))
        # the real surfaces: header, shelf, sidebar and the popover, looked at in the screenshots
        look(np.mean(C.joint_positions(), axis=0), 2.2 * H); yield from wait(4)
        sp.show_region_ui = True; yield from wait(4)
        try:
            ru = next(x for x in a.regions if x.type == 'UI'); ru.active_panel_category = "Tool"
        except Exception as e: info("sidebar category not set: %r" % (e,))
        yield from wait(6); shot("surfaces_idle")
        bp = (1190, win.height - 94); ev('MOUSEMOVE', 'NOTHING', bp); yield from wait(2); ev('LEFTMOUSE', 'PRESS', bp); yield from wait(1); ev('LEFTMOUSE', 'RELEASE', bp); yield from wait(6); shot("options_popover")
        win.event_simulate(type='ESC', value='PRESS', x=bp[0], y=bp[1]); yield from wait(3)
        # U2: hover a face / finger control and watch the overlay's text calls
        rec_txt = []
        ov = S["ops"].ov; orig_text = ov.text
        def spy(s, x, y, size, c, centre=False): rec_txt.append(s); return orig_text(s, x, y, size, c, centre)
        ov.text = spy
        names_fg = list(S["scan"].names); jaw = next((x for x in names_fg if "jaw" in x.lower()), None)
        hover_pt = None
        if jaw:
            look(J("head") if "head" in SS.idx else np.mean(C.joint_positions(), axis=0), 0.5 * H); yield from wait(5)
            Pm = S["ops"].world.read(); hover_pt = skin_here(Pm[int(np.argmax(S["scan"].W[names_fg.index(jaw)]))])
        if hover_pt:
            wm.facegrab_body = False; yield from settle_on(hover_pt, 10); a.tag_redraw(); yield from wait(4)
            lab = S["ops"].ov.label; shot("hover_face")
            info("U2 hover on %s: ov.label is %r, text calls recorded during redraws: %s" % (jaw, lab, rec_txt[-6:]))
            chk("U2 the face hover has a label in the data (%r) but no text is drawn at the pointer (%d text calls, none with a percentage)" % (lab, len(rec_txt)), bool(lab) and not any(re.search(r"\d+\s*%", t_) or (jaw and jaw in t_) for t_ in rec_txt))
        else: info("U2 skipped on this rig: no face control to hover")
        ov.text = orig_text
        sp.show_region_ui = keep_["ui"]; yield from wait(3)

    # ================================================================== G: gaps
    def body_drag(jn, dpx, steps, shift_from=None, shift_to=None, ctrl=False, alt=False, via_skin=None, record=None):
        """press on the dot of jn (or on the skin point via_skin), move by dpx in `steps` moves; Shift is pressed before move number shift_from and released before move number shift_to (the press is never with Shift: that would be Smooth).
        Returns (started, list of the joint's positions after every move)."""
        p0 = via_skin or at(J(jn)); mods = dict(ctrl=ctrl, alt=alt); started = False; out = []; shift = False
        for _try in range(2):   # the first press after a reset can come before the hover has found the dot: once more
            yield from settle_on(p0, 10 if _try == 0 else 16)
            for _h in range(30):   # wait for the hover to find a joint or a section
                if C.hover is not None or C.hover_sec is not None: break
                ev('MOUSEMOVE', 'NOTHING', (p0[0] + (_h % 2), p0[1])); yield from wait(2)
            ev('LEFTMOUSE', 'PRESS', p0, **mods); yield from wait(2)
            for _w in range(30):
                if C.drag is not None: break
                yield
            started = C.drag is not None
            if started: break
            info("body_drag: no drag started at %s (hover %s / %s, tool active %s, face running %s)" % (p0, C.hover, C.hover_sec, PW.tool_active(bpy.context), S.get("running")))
            ev('LEFTMOUSE', 'RELEASE', p0, **mods); yield from wait(4)
        for k in range(1, steps + 1):
            if shift_from is not None and k == shift_from and not shift: ev('LEFT_SHIFT', 'PRESS', p0, shift=True, **mods); shift = True; yield
            if shift_to is not None and k == shift_to and shift: ev('LEFT_SHIFT', 'RELEASE', p0, **mods); shift = False; yield
            q = (p0[0] + dpx[0] * k // steps, p0[1] + dpx[1] * k // steps); ev('MOUSEMOVE', 'NOTHING', q, shift=shift, **mods); yield from wait(2)
            out.append(J(jn) if not record else record())
        yield from wait(4)
        if shift: ev('LEFT_SHIFT', 'RELEASE', q, **mods); yield
        ev('LEFTMOUSE', 'RELEASE', q, **mods); yield from wait(6)
        return started, out

    if "G" in ENV and handR:
        look(np.mean(C.joint_positions(), axis=0), 1.8 * H); yield from wait(4); wm.facegrab_mode = 'MOVE'; wm.facegrab_body = False
        # ---- G1: Fine on a body move drag
        reset(); yield from wait(3); h0 = J(handR)
        st, pl = yield from body_drag(handR, (0, -60), 6); d_plain = mm(J(handR) - h0); info("G1 plain move drag: started %s, hand moved %.1f mm" % (st, d_plain))
        reset(); yield from wait(3); h0 = J(handR)
        st2, fn = yield from body_drag(handR, (0, -60), 6, shift_from=1); d_fine = mm(J(handR) - h0); info("G1 Shift pressed after the press: started %s, hand moved %.1f mm" % (st2, d_fine))
        ratio = d_fine / max(d_plain, 1e-6); chk("G1 Shift = Fine on a body move drag: the hand moves %.2f of the plain drag (face drags use 0.25)" % ratio, st and st2 and 0.15 <= ratio <= 0.40)
        reset(); yield from wait(3); h0 = J(handR)
        st3, mid = yield from body_drag(handR, (0, -120), 12, shift_from=5, shift_to=9)
        steps = [mm(mid[0] - h0)] + [mm(mid[i] - mid[i - 1]) for i in range(1, len(mid))]
        s_plain = np.mean([steps[0], steps[1], steps[2]]); s_fine = np.mean(steps[5:8]); s_after = np.mean(steps[9:12]); jump_at = max(steps[4], steps[8])
        info("G1 mid-drag toggle: per-move hand steps mm %s" % [round(x, 1) for x in steps])
        chk("G1 Shift pressed and released mid-drag: no jump (step at the toggles %.1f mm, plain steps %.1f, fine steps %.1f, after %.1f)" % (jump_at, s_plain, s_fine, s_after), st3 and s_fine < 0.45 * s_plain and jump_at < 1.6 * s_plain and s_after > 0.6 * s_plain)
        # rotate (Ctrl) and twist (Alt) on the forearm skin
        # V611 (S6, S7): the old drag (60 x 40 px from the 'nearest to the eye' skin point) pressed the UPPER ARM next to the elbow on biped_light / biped_heavy / mixamo_light (5 px from the pivot, inside the dead zone) and crossed the pivot: the angle was geometry, not Fine.
        # Now: the press point is a skin point whose hit IS the forearm section, the drag runs ACROSS the line pivot -> press (a quarter of its length: the angle stays linear), the size is calibrated to 6..20 deg of plain response (small: the solver's response stays linear there), and the angle is the largest turn of any control (the chain that really turns).
        if farmR:
            ctl = C.R.map["fk"].get(farmR, {}).get("control") if hasattr(C.R, "map") else None
            allrot = lambda: {pb.name: (pb.rotation_quaternion.copy() if pb.rotation_mode == 'QUATERNION' else pb.rotation_euler.to_quaternion()) for pb in rig().pose.bones}
            def turned(q0_, q1_): return {k_: math.degrees(q1_[k_].rotation_difference(q0_[k_]).angle) for k_ in q1_}
            def forearm_point(piv, hand):
                for f_ in (0.5, 0.4, 0.6, 0.3, 0.7):
                    for off in (0, 6, -6, 12, -12):
                        v_ = np.array([hand[0] - piv[0], hand[1] - piv[1]], float); n_ = np.array([-v_[1], v_[0]]) / max(float(np.linalg.norm(v_)), 1e-6)
                        p_ = (int(piv[0] + v_[0] * f_ + n_[0] * off), int(piv[1] + v_[1] * f_ + n_[1] * off))
                        try: h_ = C.skin_hit(r, sp.region_3d, p_[0] - r.x, p_[1] - r.y)
                        except Exception: h_ = None
                        if h_ is not None and h_.get("joint") == SS.idx[farmR]: return p_
                return None
            for lab, mods in (("Ctrl rotate", dict(ctrl=True)), ("Alt twist", dict(alt=True))):
                if not ctl: break
                frac = 0.12; got = None
                for _cal in range(3):
                    res = []
                    for sh in (None, 1):
                        reset(); yield from wait(3); look(J(farmR), 1.0 * H); yield from wait(3); piv = at(J(farmR)); hand = at(J(handR)); fp = forearm_point(piv, hand)
                        if fp is None: break
                        v_ = np.array([fp[0] - piv[0], fp[1] - piv[1]], float); r0 = float(np.linalg.norm(v_)); t_ = np.array([-v_[1], v_[0]]) / max(r0, 1e-6); dpx = tuple(int(round(x_)) for x_ in t_ * frac * r0)
                        q0 = allrot(); st_, _o = yield from body_drag(farmR, dpx, 6, shift_from=sh, via_skin=fp, record=lambda: 0, **mods); tr = turned(q0, allrot())
                        res.append((st_, max(tr.values()), tr.get(ctl, 0.0), max(tr, key=tr.get), r0, dpx))
                    if len(res) < 2: break
                    got = res
                    if 6.0 <= res[0][1] <= 20.0: break
                    frac = float(np.clip(frac * 12.0 / max(res[0][1], 0.5), 0.02, 0.8))   # too little / too much plain response: scale the drag and measure again
                if got is None: info("G1 %s: no forearm skin point found in the view" % lab); chk("G1 %s: a forearm skin point exists to drag" % lab, False); continue
                (s0, a0, f0, who0, r0_, d0_), (s1, a1, f1, who1, _r, _d) = got
                info("G1 %s: press %.0f px from the pivot, drag %s px; plain: largest turn %.1f deg (%s), forearm control %.1f deg; Fine: %.1f deg (%s), forearm %.1f deg" % (lab, r0_, d0_, a0, who0, f0, a1, who1, f1))
                chk("G1 %s turns something (plain %.1f deg, control %s): fails when the drag does nothing" % (lab, a0, who0), s0 and a0 >= 5.0)   # V611 (S7): was plain > 0.15 deg, i.e. noise level
                ratio = a1 / max(a0, 1e-6); chk("G1 Shift = Fine on %s: %.2f of the plain response (0.25 +- 0.08; plain %.1f deg, fine %.1f deg)" % (lab, ratio, a0, a1), s0 and s1 and a0 >= 5.0 and 0.17 <= ratio <= 0.33)   # V611 (S6): was fine < 0.7 * plain
                if f0 >= 5.0: chk("G1 %s on the forearm control itself: Fine %.2f of plain" % (lab, f1 / max(f0, 1e-6)), 0.17 <= f1 / max(f0, 1e-6) <= 0.33)
                else: info("G1 %s: the forearm control turned only %.1f deg here: the solver gives the turn to (%s): the elbow is a hinge (map kind 'hinge') whose axis is not the view axis here, so the arm chain absorbs it; the same drag gives the same numbers on v6_11_merged_base (not a regression)" % (lab, f0, who0))
            # V611 (S6): the dead zone itself. Press on the skin right next to a pivot (inside the 17 px dead zone), move in raw 2 px steps and count the raw px until the sweep starts (rs["last"] is set outside the dead zone): Fine must leave it after about the same raw travel as plain
            def exit_px(sh):
                reset(); yield from wait(3); look(J(farmR), 1.4 * H); yield from wait(3); piv = at(J(farmR)); best = None; bd = 1e9
                for dx in range(-40, 41, 2):   # a skin point of ANY section that lies close to its own pivot on the screen (inside the 17 px dead zone: that is where the effect shows)
                    for dy in range(-40, 41, 2):
                        p_ = (piv[0] + dx, piv[1] + dy)
                        try: h_ = C.skin_hit(r, sp.region_3d, p_[0] - r.x, p_[1] - r.y)
                        except Exception: h_ = None
                        if h_ is None or h_.get("joint") is None: continue
                        pv_ = at(J(SS.names[h_["joint"]])); dd = math.hypot(p_[0] - pv_[0], p_[1] - pv_[1])
                        if dd < bd and dd <= 13: best = p_; bd = dd
                if best is None: info("G1 dead zone: no skin point within 13 px of its own pivot around the elbow"); return None
                yield from settle_on(best, 10)
                ev('LEFTMOUSE', 'PRESS', best, ctrl=True); yield from wait(3)   # Shift is pressed AFTER the press (before it, it would be Smooth)
                if C.drag is None or getattr(C.drag, "surf", None) is None: info("G1 dead zone: the press at %s started no surface drag (drag %s)" % (best, C.drag is not None)); ev('LEFTMOUSE', 'RELEASE', best, ctrl=True); yield from wait(3); return None
                if sh: ev('LEFT_SHIFT', 'PRESS', best, shift=True, ctrl=True); yield from wait(1)
                out = None; dead_seen = None
                for k in range(1, 40):
                    ev('MOUSEMOVE', 'NOTHING', (best[0] + 2 * k, best[1]), ctrl=True, shift=bool(sh)); yield from wait(2)
                    g_ = getattr(C.drag, "surf", None) if C.drag is not None else None; rs = getattr(g_, "rs", None)
                    if g_ is not None and dead_seen is None: dead_seen = g_.dead
                    if rs is not None and rs.get("last") is not None: out = 2 * k; break
                ev('LEFTMOUSE', 'RELEASE', (best[0] + 80, best[1]), ctrl=True); yield from wait(3)
                if sh: ev('LEFT_SHIFT', 'RELEASE', best); yield from wait(2)
                return (out, dead_seen, bd)
            pl_ = yield from exit_px(False); fn_ = yield from exit_px(True)
            if pl_ is None or fn_ is None: info("G1 dead zone: no skin point next to the elbow pivot (plain %s, fine %s): not measured" % (pl_, fn_))
            else:
                info("G1 dead zone: leaves it after %s raw px plain, %s raw px with Shift (press %.0f / %.0f px from the pivot; dead radius on the plane %s / %s)" % (pl_[0], fn_[0], pl_[2], fn_[2], pl_[1], fn_[1]))
                chk("G1 the Ctrl / Alt dead zone does not grow with Fine: the sweep starts after %s raw px with Shift against %s plain (needs <= 1.6 x; it was 4 x)" % (fn_[0], pl_[0]), pl_[0] is not None and fn_[0] is not None and fn_[0] <= max(1.6 * pl_[0], pl_[0] + 4))
            look(np.mean(C.joint_positions(), axis=0), 1.8 * H); yield from wait(3)
        # ---- G2: the plain wheel during a body drag
        reset(); yield from wait(3); look(np.mean(C.joint_positions(), axis=0), 1.8 * H); yield from wait(3)
        p0 = at(J(handR)); idle_d0 = sp.region_3d.view_distance; ev('WHEELUPMOUSE', 'PRESS', (r.x + r.width // 2, r.y + r.height // 2)); yield from wait(4); idle_zoom = sp.region_3d.view_distance != idle_d0
        info("G2 at idle the simulated plain wheel changes the view distance %.3f -> %.3f (navigation reachable by a simulated wheel: %s)" % (idle_d0, sp.region_3d.view_distance, idle_zoom))
        look(np.mean(C.joint_positions(), axis=0), 1.8 * H); yield from wait(3); P = wm.puppet_w5; sl0 = P.soft_limits; lv0 = wm.facegrab_level
        p0 = at(J(handR)); yield from settle_on(p0, 6); ev('LEFTMOUSE', 'PRESS', p0); yield from wait(3)
        started = C.drag is not None
        for k in range(1, 4): ev('MOUSEMOVE', 'NOTHING', (p0[0], p0[1] - 8 * k)); yield from wait(2)
        d0 = sp.region_3d.view_distance; ev('WHEELUPMOUSE', 'PRESS', (p0[0], p0[1] - 24)); yield from wait(5); d1 = sp.region_3d.view_distance
        vs0_ = (sp.region_3d.view_location.copy(), sp.region_3d.view_distance, sp.region_3d.view_rotation.copy())   # V611 (S-G2): the view before Ctrl + wheel: passing it on to navigation (Ctrl + wheel = horizontal pan) must show as a changed view
        ev('WHEELDOWNMOUSE', 'PRESS', (p0[0], p0[1] - 24), ctrl=True); yield from wait(4)
        vs1_ = (sp.region_3d.view_location.copy(), sp.region_3d.view_distance, sp.region_3d.view_rotation.copy()); view_same = (vs1_[0] - vs0_[0]).length < 1e-6 and abs(vs1_[1] - vs0_[1]) < 1e-6 and vs1_[2].rotation_difference(vs0_[2]).angle < 1e-6
        still = C.drag is not None; ev('MOUSEMOVE', 'NOTHING', (p0[0], p0[1] - 40)); yield from wait(3); still2 = C.drag is not None
        ev('LEFTMOUSE', 'RELEASE', (p0[0], p0[1] - 40)); yield from wait(6)
        info("G2 body drag: started %s; view distance %.3f -> %.3f after a plain wheel; soft_limits %.2f -> %.2f; level %.0f -> %.0f; drag alive after wheel %s / %s" % (started, d0, d1, sl0, P.soft_limits, lv0, wm.facegrab_level, still, still2))
        info("G2 Soft limits %.2f -> %.2f (the wheel code that set it is gone, so this is information, not a check)" % (sl0, P.soft_limits))
        if idle_zoom: chk("G2 body drag: the plain wheel is navigation, not swallowed: the view distance changed %.3f -> %.3f" % (d0, d1), started and d1 != d0)   # V611 (S-G2): was `or not idle_zoom` (an environment problem counted as a pass)
        else: print("MT| SKIP U: G2 body drag plain wheel: a simulated wheel does not zoom even at idle in this window, the pass-through cannot be seen", flush=True)
        chk("G2 body drag: Ctrl + wheel mid-drag does nothing (level %.0f -> %.0f), the VIEW did not change (%s) and the drag goes on" % (lv0, wm.facegrab_level, "same" if view_same else "CHANGED"), wm.facegrab_level == lv0 and still and still2 and view_same)   # V611 (S-G2): the view must be unchanged too: passing the event on to pan would have passed before
        # face drag
        names_fg = list(S["scan"].names); jaw = next((x for x in names_fg if "jaw" in x.lower()), None)
        if jaw:
            reset(); wm.facegrab_body = False; look(J("head"), 0.5 * H); yield from wait(5); q = skin_here(S["ops"].world.read()[int(np.argmax(S["scan"].W[names_fg.index(jaw)]))]); yield from settle_on(q, 10)
            ev('LEFTMOUSE', 'PRESS', q); yield from wait(3); fstart = S.get("drag") is not None
            for k in range(1, 4): ev('MOUSEMOVE', 'NOTHING', (q[0], q[1] + 8 * k)); yield from wait(2)
            d0 = sp.region_3d.view_distance; ev('WHEELUPMOUSE', 'PRESS', (q[0], q[1] + 24)); yield from wait(5); d1 = sp.region_3d.view_distance
            vsf0_ = (sp.region_3d.view_location.copy(), sp.region_3d.view_distance); ev('WHEELDOWNMOUSE', 'PRESS', (q[0], q[1] + 24), ctrl=True); yield from wait(4); alive = S.get("drag") is not None
            fview_same = (sp.region_3d.view_location - vsf0_[0]).length < 1e-6 and abs(sp.region_3d.view_distance - vsf0_[1]) < 1e-6   # V611 (S-G2)
            # G4 during a drag: Esc cancels
            pb = rig().pose.bones[S["last"]] if S.get("last") else None; moved = (np.abs(np.array(pb.location)).max() + np.abs(np.array(pb.rotation_quaternion) - [1, 0, 0, 0]).max()) if pb is not None else 0.0
            ev('ESC', 'PRESS', (q[0], q[1] + 24)); yield from wait(5); cancelled = S.get("drag") is None
            after = (np.abs(np.array(pb.location)).max() + np.abs(np.array(pb.rotation_quaternion) - [1, 0, 0, 0]).max()) if pb is not None else 0.0
            ev('LEFTMOUSE', 'RELEASE', (q[0], q[1] + 24)); yield from wait(4)
            info("G2/G4 face drag on %s: started %s, view distance %.3f -> %.3f (plain wheel), alive after Ctrl+wheel %s, Esc cancelled %s, channel offset before Esc %.4f after %.4f" % (S.get("last"), fstart, d0, d1, alive, cancelled, moved, after))
            if idle_zoom: chk("G2 face drag: the plain wheel is navigation, not swallowed (view distance %.3f -> %.3f)" % (d0, d1), fstart and d1 != d0)
            else: print("MT| SKIP U: G2 face drag plain wheel: a simulated wheel does not zoom even at idle in this window", flush=True)
            chk("G2 face drag: Ctrl + wheel does nothing: the view did not change (%s) and the drag is alive (%s)" % ("same" if fview_same else "CHANGED", alive), fstart and alive and fview_same)
            chk("G4 Esc during a face drag cancels it and restores the control (offset %.4f -> %.4f, tool running %s)" % (moved, after, S.get("running")), cancelled and after < 1e-6 and S.get("running"))
        reset(); yield from wait(3); look(np.mean(C.joint_positions(), axis=0), 1.8 * H); yield from wait(3)
        # body drag, Esc
        h0 = J(handR); p0 = at(h0); yield from settle_on(p0, 6); ev('LEFTMOUSE', 'PRESS', p0); yield from wait(3)
        for k in range(1, 5): ev('MOUSEMOVE', 'NOTHING', (p0[0], p0[1] - 10 * k)); yield from wait(2)
        mv_ = mm(J(handR) - h0); ev('ESC', 'PRESS', (p0[0], p0[1] - 40)); yield from wait(6); back = mm(J(handR) - h0)
        ev('LEFTMOUSE', 'RELEASE', (p0[0], p0[1] - 40)); yield from wait(4)
        chk("G4 Esc during a body drag cancels it (hand %.0f mm off during the drag, %.2f mm after Esc; drag running %s; tool running %s)" % (mv_, back, C.drag is not None, S.get("running")), C.drag is None and back < 1.0 and mv_ > 5 and S.get("running"))
        # ---- G4 at idle
        ov0 = len(S["ops"].ov.layers) if hasattr(S["ops"].ov, "layers") else 0; q = (r.x + r.width // 2, r.y + r.height // 2)
        ev('MOUSEMOVE', 'NOTHING', q); yield from wait(3); ev('ESC', 'PRESS', q); yield from wait(2); ev('ESC', 'RELEASE', q); yield from wait(6)
        run1 = S.get("running"); hdr = []
        with bpy.context.temp_override(window=win, area=a, region=r):
            import face_bridge as FB
            class _F:
                layout = _Rec()
            try: FB.draw_header(_F, bpy.context); hdr = _F.layout.props()
            except Exception as e: info("header draw %r" % (e,))
        # the layer must still answer: a mode change and a hover work after Esc
        hp = skin_here((J(handR) + J(farmR)) / 2) if farmR else q; ev('MOUSEMOVE', 'NOTHING', (hp[0] + 3, hp[1])); yield from wait(2); ev('MOUSEMOVE', 'NOTHING', hp); yield from wait(4)
        hov_ok = (C.hover is not None or C.hover_sec is not None or bool(S.get("cands")))
        chk("G4 Esc at idle: the tool keeps running (running %s, header still draws %d props, hover still answers %s, tool active %s)" % (run1, len(hdr), hov_ok, PW.tool_active(bpy.context)), bool(run1) and len(hdr) > 3 and hov_ok)
        # ---- G5: leaving Full Body writes the level once
        wm.facegrab_body = True; yield from wait(4); ops = S["ops"]; calls = []; orig = ops.set_level
        def counting(context, level): calls.append(level); return orig(context, level)
        ops.set_level = counting
        ev('WHEELDOWNMOUSE', 'PRESS', q, ctrl=True); yield from wait(5); ops.set_level = orig
        info("G5 Ctrl + wheel down from Full Body: set_level calls %s, level now %.0f, Full Body %s" % (calls, wm.facegrab_level, wm.facegrab_body))
        chk("G5 leaving Full Body by the wheel writes the level once (%d call%s)" % (len(calls), "" if len(calls) == 1 else "s"), len(calls) == 1 and not wm.facegrab_body)
        wm.facegrab_level = 50; yield from wait(3)
        # ---- G3: right click over empty space
        far = None
        for fx in (0.08, 0.92, 0.5):
            for fy in (0.12, 0.88, 0.5):
                p_ = (r.x + int(r.width * fx), r.y + int(r.height * fy))
                try:
                    hit = C.skin_hit(r, sp.region_3d, p_[0] - r.x, p_[1] - r.y); j_ = C.pick(r, sp.region_3d, p_[0] - r.x, p_[1] - r.y, 30.0)
                except Exception: hit = 1; j_ = 1
                if hit is None and j_ is None and far is None: far = p_
        if far:
            import v611s_util as SU; spy = SU.MenuSpy(PW).start()   # V611 (S-G3): what really opens, not what the status line says ("Menu" also matched the joint menu)
            C.msg = ""; ev('MOUSEMOVE', 'NOTHING', far); yield from wait(3); ev('RIGHTMOUSE', 'PRESS', far); yield from wait(1); ev('RIGHTMOUSE', 'RELEASE', far); yield from wait(8); shot("empty_space_menu")
            say = getattr(C, "msg", ""); spy.stop()
            chk("G3 right click over empty space opens the tool's popup menu without a joint (popups drawn for no joint: %d of %d, Blender's own context menus drawn: %s; status %r)" % (sum(1 for j_ in spy.tool if j_ is None), len(spy.tool), spy.other, say), sum(1 for j_ in spy.tool if j_ is None) == 1 and len(spy.tool) == 1 and not spy.other)
            ev('ESC', 'PRESS', far); yield from wait(4); ev('MOUSEMOVE', 'NOTHING', (far[0] + 5, far[1])); yield from wait(3)
            # V611 (S-G3): the control that shows the check can fail: the tool's menu operator switched off, the same click must draw no tool popup
            oi_ = PW.PUPPET_OT_context_open.invoke
            try:
                PW.PUPPET_OT_context_open.invoke = lambda self_, context_, event_: {'FINISHED'}; spy = SU.MenuSpy(PW).start()
                ev('MOUSEMOVE', 'NOTHING', far); yield from wait(3); ev('RIGHTMOUSE', 'PRESS', far); yield from wait(1); ev('RIGHTMOUSE', 'RELEASE', far); yield from wait(6); spy.stop()
                chk("G3 control: with the tool's menu operator switched off the same click draws no tool popup (%d drawn): the check above can fail" % len(spy.tool), len(spy.tool) == 0)
            finally: PW.PUPPET_OT_context_open.invoke = oi_; spy.stop()
            ev('ESC', 'PRESS', far); yield from wait(4)
        else: info("G3 skipped: no empty point found in the view")
        # the context menu over a joint, for the picture
        if handR:
            hp = at(J(handR)); yield from settle_on(hp, 6); ev('RIGHTMOUSE', 'PRESS', hp); yield from wait(1); ev('RIGHTMOUSE', 'RELEASE', hp); yield from wait(8); shot("context_menu_joint"); ev('ESC', 'PRESS', hp); yield from wait(4)

    # ================================================================== K
    def digest():
        import puppet_v57 as V57
        return {(fc.data_path, fc.array_index, round(k.co.x, 3)): round(k.co.y, 5) for fc, _ in V57.all_fcurves(rig()) for k in fc.keyframe_points}
    def hasanim(dp_prefix):
        import puppet_v57 as V57
        return any(fc.data_path.startswith(dp_prefix) and len(fc.keyframe_points) for fc, _ in V57.all_fcurves(rig()))
    def setframe(f): sc.frame_set(int(f)); C.dirty = True
    if "K" in ENV:
        sc.frame_start = 1; sc.frame_end = 48; sc.tool_settings.use_keyframe_insert_auto = True; reset(); yield from wait(3); setframe(1); yield from wait(3)
        # ---- K1
        names_fg = list(S["scan"].names); jaw = next((x for x in names_fg if "jaw" in x.lower()), None) or next((x for x in names_fg if "brow" in x.lower()), None)
        k1_done = False
        if jaw:
            pbn = jaw; pre = hasanim('pose.bones["%s"]' % pbn)
            setframe(20); yield from wait(4); wm.facegrab_body = False; look(J("head") if "head" in SS.idx else np.mean(C.joint_positions(), axis=0), 0.5 * H); yield from wait(6)
            before = {k: tuple(getattr(rig().pose.bones[pbn], k)) for k in ("location", "rotation_quaternion", "rotation_euler", "scale")}
            q = skin_here(S["ops"].world.read()[int(np.argmax(S["scan"].W[names_fg.index(pbn)]))]); yield from settle_on(q, 10)
            ev('LEFTMOUSE', 'PRESS', q); yield from wait(3)
            for k in range(1, 9): ev('MOUSEMOVE', 'NOTHING', (q[0], q[1] + 6 * k)); yield from wait(2)
            ev('LEFTMOUSE', 'RELEASE', (q[0], q[1] + 48)); yield from wait(8)
            keyed = list(S.get("keyed") or []); ctl = S.get("last") or pbn
            info("K1 face drag on %s at frame 20: keyed channels %s; the control had keys before: %s" % (ctl, keyed, pre))
            if keyed and not pre:
                k1_done = True; bad = []
                import puppet_v57 as V57
                fcs = {(fc.data_path, fc.array_index): fc for fc, _ in V57.all_fcurves(rig())}
                for dp, i in keyed:
                    fc = fcs.get((rig().pose.bones[ctl].path_from_id(dp), i)); ks = sorted((round(k.co.x), round(k.co.y, 6), k.interpolation, k.type) for k in fc.keyframe_points) if fc else []
                    info("K1 channel %s[%d]: keys %s" % (dp, i, ks))
                    first_ok = fc is not None and len(ks) == 2 and ks[0][0] == 1 and ks[1][0] == 20 and ks[0][2] == 'CONSTANT' and ks[0][3] == 'GENERATED'
                    setframe(1); bpy.context.view_layer.update(); v1 = getattr(rig().pose.bones[ctl], dp)[i]; setframe(19); bpy.context.view_layer.update(); v19 = getattr(rig().pose.bones[ctl], dp)[i]
                    setframe(20); bpy.context.view_layer.update(); v20 = getattr(rig().pose.bones[ctl], dp)[i]
                    neutral = ks[0][1] if ks else 0.0
                    if not (first_ok and abs(v1 - neutral) < 1e-6 and abs(v19 - neutral) < 1e-6 and abs(v20 - ks[1][1]) < 1e-6 and abs(v20 - neutral) > 1e-6): bad.append((dp, i, v1, v19, v20, ks))
                chk("K1 a face control keyed for the first time at frame 20 is at its pre-drag value on frames 1 and 19 and changes only at 20 (first key frame 1, CONSTANT, GENERATED); bad: %s" % bad[:2], not bad)
                setframe(20); yield from wait(2)
                # a second drag at frame 30 on the same control: no new hold key (it already has keys)
                n0 = {k_: v_ for k_, v_ in digest().items() if k_[2] == 1.0 and any(k_[0] == rig().pose.bones[ctl].path_from_id(dp_) and k_[1] == i_ for dp_, i_ in keyed)}
                setframe(30); yield from wait(3); q = skin_here(S["ops"].world.read()[int(np.argmax(S["scan"].W[names_fg.index(pbn)]))]); yield from settle_on(q, 8)
                ev('LEFTMOUSE', 'PRESS', q); yield from wait(3)
                for k in range(1, 5): ev('MOUSEMOVE', 'NOTHING', (q[0], q[1] + 5 * k)); yield from wait(2)
                ev('LEFTMOUSE', 'RELEASE', (q[0], q[1] + 20)); yield from wait(8)
                n1 = {k_: v_ for k_, v_ in digest().items() if k_[2] == 1.0 and any(k_[0] == rig().pose.bones[ctl].path_from_id(dp_) and k_[1] == i_ for dp_, i_ in keyed)}; chk("K1 a channel that already has keys gets no extra hold key and its frame 1 key is untouched (%d keys on frame 1 on those channels, before %d)" % (len(n1), len(n0)), n1 == n0)   # a channel the second drag moves for the first time may get its own hold key: only the channels of the first drag are compared
        else: info("K1 face part skipped: this rig has no face control")
        # bend property (rigs with a bendy bone and no face): Ctrl + right drag in the middle
        if not k1_done:
            try:
                import f_test as FT
                vg = {g.name for o in bpy.data.objects if o.type == 'MESH' for g in o.vertex_groups}
                bendy = sorted((b for b in rig().pose.bones if b.bone.bbone_segments > 1 and b.name in vg and "f_" not in b.name and "thumb" not in b.name), key=lambda b: -b.bone.length)
                bn = bendy[0].name if bendy else None
                if bn and not hasanim('pose.bones["%s"]' % bn):
                    chb = FT.chain_of_bone(rig(), bn); ray_, aim_ = FT.make_aim(S, win, a, r, sp, rig); setframe(20); yield from wait(3); look(FT.chain_at(rig(), chb, .5), 0.9 * H); yield from wait(6)
                    pt, part, _n = aim_(chb, 0.5, "middle"); yield from settle_on(pt, 6)
                    ev('RIGHTMOUSE', 'PRESS', pt, alt=True); yield from wait(3)
                    for k in range(1, 9): ev('MOUSEMOVE', 'NOTHING', (pt[0] + 30 * k // 8, pt[1] + 40 * k // 8), alt=True); yield
                    yield from wait(4); ev('RIGHTMOUSE', 'RELEASE', (pt[0] + 30, pt[1] + 40), alt=True); yield from wait(8)
                    import puppet_v57 as V57
                    ch = [(fc.data_path, fc.array_index, sorted((round(k.co.x), round(k.co.y, 5), k.interpolation) for k in fc.keyframe_points)) for fc, _ in V57.all_fcurves(rig()) if "bbone" in fc.data_path or "location" in fc.data_path]
                    holds = [x for x in ch if any(k[0] == 1 and k[2] == 'CONSTANT' for k in x[2]) and any(k[0] == 20 for k in x[2])]
                    info("K1 bend drag on chain of %s at frame 20: curves with keys %d, with a hold key on frame 1 %d: %s" % (bn, len(ch), len(holds), holds[:2]))
                    chk("K1 the first key of a bendy property / tweak control at frame 20 also holds its pre-drag value on frame 1 (%d channels)" % len(holds), len(holds) > 0 and len(holds) == len(ch))
                else: info("K1 bend part skipped (no bendy bone or it already has keys)")
            except Exception as e:
                import traceback; info("K1 bend part error %r %s" % (e, traceback.format_exc()[-300:])); chk("K1 bend part ran without an error", False)
        reset(); yield from wait(3)
    # ---- K3 / K4 / K2 need a foot (or the hand)
    pinj = footL or handR
    if "K" in ENV and pinj:
        sc.frame_start = 1; sc.frame_end = 48; sc.tool_settings.use_keyframe_insert_auto = True; reset(); yield from wait(3); look(np.mean(C.joint_positions(), axis=0), 1.8 * H); yield from wait(4)
        P = wm.puppet_w5
        def press_key(k, jn):
            p = at(J(jn)); yield from settle_on(p, 8); ev(k, 'PRESS', p); yield; ev(k, 'RELEASE', p); yield from wait(6)
        setframe(1); yield from wait(3)
        yield from press_key('P', pinj); setframe(9); yield from wait(3)
        yield from press_key('P', pinj)   # P inside a contact after its first frame = End contact here (the contact holds 1-8)
        st_, _ = yield from body_drag(pinj, (40, 70), 8)   # the free joint is lifted on frame 9, as in shot A
        info("K3 contact on %s: %s; lift drag started %s" % (pinj, [(c["jn"], c["a"], c["b"], c["e"]) for c in C.contacts.read()], st_))
        def sample(frames):
            out = {}
            for f in frames:
                sc.frame_set(int(f)); yield; yield; bpy.context.view_layer.update(); C.R.rebind(); out[f] = C.R.to_world(C.R.joint_world()[0])[SS.idx[pinj]].copy()
            return out
        res = {}
        for N in (0, 3):
            P.release_blend = N; C.contacts._cl_key = None; C.dirty = True; import puppet_v61_live as LIVE; LIVE.mark_dirty(); yield from wait(3)
            sm = yield from sample(range(1, 16)); st = {f: mm(sm[f] - sm[f - 1]) for f in range(2, 16)}; res[N] = st
            info("K3 Release Blend %d: per-frame travel of %s mm: %s" % (N, pinj, {f: round(v, 1) for f, v in st.items()}))
        j0 = max(res[0][f] for f in (9, 10, 11, 12)); j3 = max(res[3][f] for f in (9, 10, 11, 12)); hold3 = max(mm(sm[f] - sm[1]) for f in range(1, 9))
        chk("K3 the foot lifted by the animator on the off frame (their own key) keeps that key with Release Blend 3: the jump is %.1f mm with 3 and %.1f mm with 0 (B2: a key frame keeps the pose the animator made; the blend of a control ends at its first key; the blend itself is checked in v611k_test.py); hold within the contact %.3f mm" % (j3, j0, hold3), j0 > 20 and abs(j3 - j0) < 3.0 and hold3 < 0.5)   # V611 (B2): was "falls to under half": that was the blend overriding the animator's key on the off frame
        chk("K3 frames outside the release window are as with a cut (frame 14 travel %.1f mm against %.1f mm)" % (res[3][14], res[0][14]), abs(res[3][14] - res[0][14]) < 3.0)
        P.release_blend = 3
        # ---- K4: the label of the contact range
        texts = []; orig_t = PW._text
        def spy_t(x, y, t, size, col=(1, 1, 1, 1)): texts.append((sc.frame_current, t)); return orig_t(x, y, t, size, col)
        PW._text = spy_t
        try:
            rng = re.compile(r"^\d+(-\d+)?$")
            def drawn(frame, hover):
                setframe(frame); texts.clear(); far_ = (r.x + 30, r.y + 30)
                return far_
            for fr, hov, want, lab in ((12, False, False, "after the contact ended, not hovered"), (12, True, True, "after the contact ended, hovered"), (5, False, True, "inside the range")):
                setframe(fr); yield from wait(3)
                if hov: p = at(J(pinj)); yield from settle_on(p, 6)
                else: ev('MOUSEMOVE', 'NOTHING', (r.x + 30, r.y + 30)); yield from wait(4)
                texts.clear(); a.tag_redraw(); yield from wait(5)
                got = [t for _f, t in texts if rng.match(t)]
                chk("K4 contact range label %s: drawn %s (texts %s)" % (lab, bool(got), got[:3]), bool(got) == want)
        finally: PW._text = orig_t
        # ---- K2: channels keyed per P, old and new
        def keyed_by_P(frame, whole):
            P.key_whole_pose = whole; setframe(frame); yield from wait(3); d0 = digest()
            yield from press_key('P', footR or pinj); d1 = digest(); new = {k for k in d1 if k not in d0 or abs(d1[k] - d0[k]) > 1e-6}
            bones = sorted({re.match(r'pose\.bones\["(.+?)"\]', k[0]).group(1) for k in new if k[0].startswith("pose.bones")})
            return len(new), bones
        jn2 = footR or pinj
        n_old, b_old = yield from keyed_by_P(40, True); n_new, b_new = yield from keyed_by_P(44, False); P.key_whole_pose = False
        fing = [b for b in b_new if re.search(r"f_|finger|Hand[A-Z]|thumb|index|middle|ring|pinky|palm", b) and "hand" not in b.lower().replace("handle", "")] if jn2 in ("foot_R", "foot_L") or "Foot" in jn2 else []
        info("K2 P on %s: whole pose (old switch) keyed %d channels on %d bones; chain only (new) %d channels on %d bones: %s" % (jn2, n_old, len(b_old), n_new, len(b_new), b_new))
        chk("K2 P keys far fewer channels than the whole pose (%d against %d) and no finger bone when a foot is pinned %s" % (n_new, n_old, fing), n_new < 0.5 * n_old and not fing)
    if "K" in ENV and not pinj: info("K2 / K3 / K4 skipped: no foot or hand joint found")

    sp.show_region_ui = keep_["ui"]; sp.region_3d.view_rotation = keep_["rot"]; look(keep_["loc"], keep_["dist"]); sc.frame_start = keep_["f0"]; sc.frame_end = keep_["f1"]; sc.tool_settings.use_keyframe_insert_auto = keep_["auto"]; sc.frame_set(keep_["fr"]); wm.facegrab_body = False; wm.facegrab_mode = 'MOVE'; wm.facegrab_level = 50
    yield from wait(6); look(keep_["loc"], keep_["dist"]); yield from wait(4)
    print("MT| %s U result %d ok, %d failed" % (tag, n["ok"], n["bad"]), flush=True)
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
                    import traceback; print("MT| FAIL U step error", repr(e), traceback.format_exc(), flush=True)
                    try: then(PW)
                    except Exception: bpy.ops.wm.quit_blender()
                    return None
                return 0.12
            bpy.app.timers.register(run, first_interval=0.3); return None
        if w["n"] > 600: print("MT| FAIL scan never finished", flush=True); bpy.ops.wm.quit_blender(); return None
        return 0.2
    bpy.app.timers.register(wait, first_interval=0.3)
