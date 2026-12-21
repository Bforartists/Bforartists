"""p_test.py - V611 (P): window checks of the GUI polish batch (real window, simulated events). Chained after m_test: m_test -> p_test -> c_input_test (which quits).
  P1  Full Body and the level are one state and neither traps the other: button on -> Ctrl + wheel down -> Full Body off, level below the top -> Ctrl + wheel up to the top -> on again
  P2  no mode glyph at the pointer: look.flag / hover glyph gone (source check) and a screenshot during a drag
  P4  the Tool Shelf panel sits in the Tools category, polls only with the Puppet tool, label Puppet
  P5  the Puppet tool is a top level toolbar button after the pose tools group
  P6  the context menu uses the short names; P7 its pin / lock entries have composed icons
  P8  Bone Colors: the highlight colour of a control follows its bone colour (palette set by the test) and goes back when off
Prints `MT| ok / FAIL P: ...` and `MT| <rig> polish result N ok, M failed`. Screenshots: screens/P_<rig>_*.png"""
import bpy, os
import numpy as np
from bpy_extras import view3d_utils


def _plan(PW, then):
    C = PW.CORE; win = bpy.context.window_manager.windows[0]; wm = bpy.context.window_manager; n = dict(ok=0, bad=0); tag = os.environ.get("MARRY_TAG", "rig")
    a = next(a for a in win.screen.areas if a.type == 'VIEW_3D'); r = next(x for x in a.regions if x.type == 'WINDOW'); sp = a.spaces.active
    S = C.R.S; names = list(S.names); H = float(C.R.height_world)
    def chk(t, ok): n["ok" if ok else "bad"] += 1; print("MT|", "ok  " if ok else "FAIL", "P:", t, flush=True)
    def info(t): print("MT| info P:", t, flush=True)
    def at(p): q = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, p); return int(r.x + q.x), int(r.y + q.y)
    def ev(t, v, p, **m): win.event_simulate(type=t, value=v, x=p[0], y=p[1], **m)
    def J(jn): return C.joint_positions()[S.idx[jn]].copy()
    def wait(k=3):
        for _ in range(k): yield
    def shot(nm):
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.screen.screenshot_area(filepath=os.path.join(os.environ["MARRY_TEST"], "P_%s_%s.png" % (tag, nm)))
    import face_grab as fg, look, inspect, c_panels as CP
    while not fg.FACEGRAB_OT_run.S.get("ready"): yield
    FS = fg.FACEGRAB_OT_run.S
    # ---- P2 / P4 / P5: static facts
    chk("P2: no mode glyph at the pointer (look.draw_extras draws no hover glyph, drag_line / drag_end no glyph)", "glyph(mode, xy[0]" not in inspect.getsource(look.draw_extras) and "glyph(" not in inspect.getsource(look.drag_line) and "glyph(" not in inspect.getsource(look.drag_end))
    chk("P4: shelf panel category %r label %r" % (CP.VIEW3D_PT_puppet_shelf.bl_category, CP.VIEW3D_PT_puppet_shelf.bl_label), CP.VIEW3D_PT_puppet_shelf.bl_category == "Tools" and CP.VIEW3D_PT_puppet_shelf.bl_label == "Puppet")
    from bl_ui.space_toolsystem_toolbar import VIEW3D_PT_tools_active as TA
    pose = TA._tools['POSE']; idx = [i for i, it in enumerate(pose) if isinstance(it, tuple) and any(getattr(x, "idname", "") == "builtin.relax" for x in it)]
    top = [i for i, it in enumerate(pose) if isinstance(it, tuple) and len(it) == 1 and getattr(it[0], "idname", "") == "puppet.tool"]
    chk("P5: the Puppet tool is a group of one directly after the pose tools group (pose group at %s, puppet at %s)" % (idx, top), bool(idx) and bool(top) and top[0] == idx[0] + 1)
    chk("P5: the tool icon file exists (%s)" % PW.PuppetTool.bl_icon, os.path.exists(PW.PuppetTool.bl_icon + ".dat"))
    # ---- P1: the wheel leaves Full Body and reaches it again
    look_at = lambda p, d: (setattr(sp.region_3d, "view_location", p), setattr(sp.region_3d, "view_distance", d), a.tag_redraw())
    look_at(np.mean(C.joint_positions(), axis=0), 2.2 * H); yield from wait(3)
    wm.facegrab_mode = 'MOVE'
    for jn_ in (names[0], next((x for x in names if "spine" in x.lower()), names[0])):
        hp = at(J(jn_)); ev('MOUSEMOVE', 'NOTHING', (hp[0] + 3, hp[1])); yield from wait(3); ev('MOUSEMOVE', 'NOTHING', hp); yield from wait(3)
        wm.facegrab_body = False; yield from wait(2); wm.facegrab_body = True; yield from wait(3)
        chk("P1 (%s): the Full Body button sets the level to the top (body %s, level %.0f)" % (jn_, wm.facegrab_body, wm.facegrab_level), wm.facegrab_body and wm.facegrab_level >= 99.5)
        ev('WHEELDOWNMOUSE', 'PRESS', hp, ctrl=True); yield from wait(4)
        chk("P1 (%s): Ctrl + wheel down leaves Full Body and steps the level below the top (body %s, level %.0f)" % (jn_, wm.facegrab_body, wm.facegrab_level), (not wm.facegrab_body) and wm.facegrab_level < 99.5)
        k = 0
        while not wm.facegrab_body and k < 12: ev('WHEELUPMOUSE', 'PRESS', hp, ctrl=True); yield from wait(3); k += 1
        chk("P1 (%s): Ctrl + wheel up reaches the top and turns Full Body on again after %d notches (body %s, level %.0f)" % (jn_, k, wm.facegrab_body, wm.facegrab_level), wm.facegrab_body and wm.facegrab_level >= 99.5)
        wm.facegrab_level = 30; yield from wait(3)
        chk("P1 (%s): the header slider below the top releases Full Body (body %s)" % (jn_, wm.facegrab_body), not wm.facegrab_body)
        wm.facegrab_body = True; yield from wait(3); wm.facegrab_body = False; yield from wait(3)
        chk("P1 (%s): the button toggles it off again (body %s)" % (jn_, wm.facegrab_body), not wm.facegrab_body)
        # R-B1: the keyboard way out, and the wheel up shows the state
        wm.facegrab_body = True; yield from wait(3); ev('PAGE_DOWN', 'PRESS', hp); yield from wait(4)
        chk("R-B1 (%s): Page Down leaves Full Body (body %s, level %.0f)" % (jn_, wm.facegrab_body, wm.facegrab_level), (not wm.facegrab_body) and wm.facegrab_level < 99.5)
        wm.facegrab_body = True; yield from wait(3); ev('HOME', 'PRESS', hp); yield from wait(4)
        chk("R-B1 (%s): Home leaves Full Body for the automatic level (body %s)" % (jn_, wm.facegrab_body), not wm.facegrab_body)
        wm.facegrab_level = 30; yield from wait(3); FS["ops"].ov.msg = ""; ev('WHEELUPMOUSE', 'PRESS', hp, ctrl=True); yield from wait(2)
        k = 0
        while not wm.facegrab_body and k < 12: ev('WHEELUPMOUSE', 'PRESS', hp, ctrl=True); yield from wait(3); k += 1
        chk("R-B1 (%s): reaching the top by wheel shows the state: gizmo %s, message %r" % (jn_, FS["ops"].ov.slider, FS["ops"].ov.msg), wm.facegrab_body and FS["ops"].ov.slider is not None and FS["ops"].ov.slider[2] == "Full body" and FS["ops"].ov.msg.startswith("Full Body on"))
        wm.facegrab_body = False; yield from wait(3)
        ev('MOUSEMOVE', 'NOTHING', (hp[0] + 2, hp[1])); yield from wait(2)
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.facegrab.auto()
        yield from wait(3); chk("P1 (%s): Auto level never switches Full Body on by itself (body %s, level %.0f)" % (jn_, wm.facegrab_body, wm.facegrab_level), not wm.facegrab_body)
    # ---- P2: a drag screenshot (line + point, no glyph at the pointer)
    wm.facegrab_mode = 'ROTATE'; hp = at(J(names[0])); a1 = (hp[0] + 60, hp[1] + 20)
    ev('MOUSEMOVE', 'NOTHING', (hp[0] + 2, hp[1])); yield from wait(2); ev('MOUSEMOVE', 'NOTHING', hp); yield from wait(2); ev('LEFTMOUSE', 'PRESS', hp); yield from wait(2)
    for q in range(1, 6): ev('MOUSEMOVE', 'NOTHING', (hp[0] + (a1[0] - hp[0]) * q // 5, hp[1] + (a1[1] - hp[1]) * q // 5)); yield
    yield from wait(4); shot("drag_no_glyph"); ev('LEFTMOUSE', 'RELEASE', a1); yield from wait(4)
    with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.facegrab.reset()
    wm.facegrab_mode = 'MOVE'; yield from wait(3)
    # ---- P6 / P7: the context menu
    ev('MOUSEMOVE', 'NOTHING', (hp[0] + 3, hp[1])); yield from wait(3); ev('MOUSEMOVE', 'NOTHING', hp); yield from wait(3)
    ev('RIGHTMOUSE', 'PRESS', hp); yield from wait(1); ev('RIGHTMOUSE', 'RELEASE', hp); yield from wait(6); shot("context_menu")
    win.event_simulate(type='ESC', value='PRESS', x=hp[0], y=hp[1]); yield from wait(3)
    chk("P6: menu names short (%s)" % ", ".join(PW.PIE_TEXT[k] for k in ("PIN_LOC", "PIN_ROT", "LOCK_STOP", "LOCK_ROT", "LOCK_JOINT", "CLEAR_JOINT", "CLEAR_ALL")), PW.PIE_TEXT["PIN_LOC"] == "Pin Location" and PW.PIE_TEXT["CLEAR_ALL"] == "Clear All")
    ids = {k: look.pin_icon(k) for k in look.PIN_ICON_FILES}; chk("P7: composed icons loaded %s" % ids, all(v > 0 for v in ids.values()))
    # ---- P8: Bone Colors
    hd = next((x for x in names if x == "head" or x.lower().startswith("head")), names[0]); hp = at(J(hd)); look_at(J(hd), 0.5 * H); yield from wait(4); hp = at(J(hd))
    ev('MOUSEMOVE', 'NOTHING', (hp[0] + 2, hp[1])); yield from wait(3); ev('MOUSEMOVE', 'NOTHING', hp); yield from wait(3)
    ci = FS.get("choice")
    if ci is None: info("no control under the mouse at the hover point: Bone Colors shot taken without a control (nothing to check)")
    else:
        rig = bpy.data.objects[FS["rig"]]; nm = FS["scan"].names[ci]; pb = rig.pose.bones[nm]; keep = (pb.color.palette, pb.bone.color.palette)
        pb.color.palette = 'THEME04'; wm.puppet_bone_colors = False; yield from wait(2)
        c_off = look.bone_color(FS["rig"], nm); wm.puppet_bone_colors = True; yield from wait(2); c_on = look.bone_color(FS["rig"], nm)
        chk("P8: Bone Colors off gives no colour (%s), on gives the set's colour (%s) for %s" % (c_off, c_on and tuple(round(x, 2) for x in c_on), nm), c_off is None and c_on is not None)
        pb.color.palette = 'DEFAULT'; pb.bone.color.palette = 'DEFAULT'; chk("P8: a bone with the default colour falls back to the level colour", look.bone_color(FS["rig"], nm) is None)
        pb.color.palette = 'THEME04'; FS["ops"].refresh_overlay(ci); ev('MOUSEMOVE', 'NOTHING', (hp[0] + 1, hp[1])); yield from wait(6); ev('MOUSEMOVE', 'NOTHING', hp); yield from wait(8); shot("bone_colors_on")
        pb.color.palette = keep[0]; pb.bone.color.palette = keep[1]
    wm.puppet_bone_colors = False; wm.facegrab_mode = 'MOVE'; yield from wait(3)
    # ---- R-S13: nothing of ours in the user's file
    chk("R-S13: no icon image data in the file (%s)" % [i.name for i in bpy.data.images if i.name.endswith(".png")], not [i for i in bpy.data.images if i.name.endswith(".png")])
    # ---- R-S10: Smooth keeps a pinned foot exact (the hips and everything above a pinned joint are left alone)
    foot = next((x for x in names if "foot" in x.lower() and (("L" == x[-1]) or x.endswith(".L") or "Left" in x)), None); legj = next((x for x in names if ("thigh" in x.lower() or "upleg" in x.lower() or "leg" in x.lower()) and (x.endswith("L") or "Left" in x)), None)
    if foot and legj:
        import c_input as CI_
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.facegrab.reset()
        yield from wait(3); look_at(np.mean(C.joint_positions(), axis=0), 2.2 * H); yield from wait(3)
        h0 = at(J(names[0])); ev('MOUSEMOVE', 'NOTHING', (h0[0] + 2, h0[1])); yield from wait(2); ev('MOUSEMOVE', 'NOTHING', h0); yield from wait(2); ev('LEFTMOUSE', 'PRESS', h0); yield from wait(2)
        for q in range(1, 7): ev('MOUSEMOVE', 'NOTHING', (h0[0] + 8 * q, h0[1])); yield
        ev('LEFTMOUSE', 'RELEASE', (h0[0] + 48, h0[1])); yield from wait(4)   # the hips are off rest now
        C.toggle(foot, "PIN_LOC"); yield from wait(2); f0 = J(foot).copy(); hip_off = CI_.offset(bpy.data.objects[FS["rig"]].pose.bones[C.R.map["fk"][names[0]]["control"]]) if names[0] in C.R.map["fk"] else -1.0
        hp2 = at(J(names[0])); wm.facegrab_mode = 'SMOOTH'; yield from wait(2)
        ev('MOUSEMOVE', 'NOTHING', (hp2[0] + 2, hp2[1])); yield from wait(2); ev('LEFTMOUSE', 'PRESS', hp2); yield from wait(2)
        for q in range(1, 25): ev('MOUSEMOVE', 'NOTHING', (hp2[0] + (14 if q % 2 else -14), hp2[1] + (3 if q % 2 else -3))); yield from wait(1)
        ev('LEFTMOUSE', 'RELEASE', hp2); yield from wait(5)
        moved_mm = float(np.linalg.norm(J(foot) - f0)) * 1e3
        chk("R-S10: Smooth over the hips with the foot pinned: the pinned foot moved %.2f mm (<= 1.0), the stroke did not crash (dead %s)" % (moved_mm, FS.get("dead")), moved_mm <= 1.0 and not FS.get("dead"))
        C.toggle(None, "CLEAR_ALL"); wm.facegrab_mode = 'MOVE'
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.facegrab.reset()
        yield from wait(3)
    else: info("R-S10 skipped: no left foot / leg joint found")
    print("MT| %s polish result %d ok, %d failed" % (tag, n["ok"], n["bad"]), flush=True)
    then(PW)


def _plan_s1(PW):
    """V611 (R-S1): runs LAST (after c_input_test): a forced error in the modal ends the tool cleanly, the operators do not raise on the dead tool, and Restart starts it again. It is last because the restart re-measures the rig and changes undo history that the other checks rely on."""
    C = PW.CORE; win = bpy.context.window_manager.windows[0]; wm = bpy.context.window_manager; n = dict(ok=0, bad=0); tag = os.environ.get("MARRY_TAG", "rig")
    a = next(a for a in win.screen.areas if a.type == 'VIEW_3D'); r = next(x for x in a.regions if x.type == 'WINDOW'); sp = a.spaces.active
    S = C.R.S; names = list(S.names)
    def chk(t, ok): n["ok" if ok else "bad"] += 1; print("MT|", "ok  " if ok else "FAIL", "P:", t, flush=True)
    def at(p): q = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, p); return int(r.x + q.x), int(r.y + q.y)
    def ev(t, v, p, **m): win.event_simulate(type=t, value=v, x=p[0], y=p[1], **m)
    def J(jn): return C.joint_positions()[S.idx[jn]].copy()
    def wait(k=3):
        for _ in range(k): yield
    def shot(nm):
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.screen.screenshot_area(filepath=os.path.join(os.environ["MARRY_TEST"], "P_%s_%s.png" % (tag, nm)))
    import face_grab as fg
    FS = fg.FACEGRAB_OT_run.S
    # ---- R-S1: a forced error in the modal ends the tool cleanly, and it starts again
    orig_hover = fg.FACEGRAB_OT_run.hover
    def boom(self, context, event): raise RuntimeError("forced test error")
    fg.FACEGRAB_OT_run.hover = boom
    hp = at(J(names[0])); ev('MOUSEMOVE', 'NOTHING', (hp[0] + 4, hp[1])); yield from wait(3); ev('MOUSEMOVE', 'NOTHING', hp); yield from wait(4)
    fg.FACEGRAB_OT_run.hover = orig_hover
    chk("R-S1: a forced error in the modal ends the tool cleanly (dead %s, running %s, error stored %s)" % (FS.get("dead"), FS.get("running"), bool(FS.get("error"))), FS.get("dead") and not FS.get("running") and bool(FS.get("error")))
    with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.facegrab.reset(); bpy.ops.facegrab.auto()   # must not raise on the dead operator
    chk("R-S1: Reset and Auto on the dead tool do not raise", True)
    shot("after_error_restart_button")
    with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.facegrab.restart()
    import time as _t; t0 = _t.time()
    while not FS.get("ready") and _t.time() - t0 < 120: yield
    chk("R-S1: Restart starts the tool again (ready %s, dead %s)" % (FS.get("ready"), FS.get("dead")), FS.get("ready") and not FS.get("dead"))
    print("MT| %s error-handling result %d ok, %d failed" % (tag, n["ok"], n["bad"]), flush=True)
    bpy.ops.wm.quit_blender()


def start_last(PW):
    it = _plan_s1(PW)
    def run():
        try: next(it)
        except StopIteration: return None
        except Exception as e:
            import traceback; traceback.print_exc(); print("MT| FAIL P: error test plan error", repr(e), flush=True); bpy.ops.wm.quit_blender(); return None
        return 0.12
    bpy.app.timers.register(run, first_interval=0.3)


def start(PW, then=None):
    then = then or (lambda PW_: __import__("c_input_test").start(PW_))
    it = _plan(PW, then)
    def run():
        try: next(it)
        except StopIteration: return None
        except Exception as e:
            import traceback; traceback.print_exc(); print("MT| FAIL P: plan error", repr(e), flush=True)
            try: then(PW)
            except Exception: bpy.ops.wm.quit_blender()
            return None
        return 0.12
    bpy.app.timers.register(run, first_interval=0.3)
