"""W5 NEW FILE. Loaded by launch_user_window.ps1 with --python into the animator's own Bforartists window. Gets the window ready (armature in Pose Mode, Puppet Pose tool
selected, Puppet sidebar tab open, view framed, solid shading) and prints PUPPET READY. Nothing else: no event simulation, no timers that quit, no watchdog.
Test flag (off by default): environment variable PUPPET_W5_SELFTEST=<seconds> makes this script write a status file, take a screenshot and quit after that many seconds.
V54: generic form: kind "custom" with a 4th argument, the path of a json file written by launch_user_window.ps1 (keys blend, map, armature, label, notes, fk_start).
bforartists --factory-startup <copy of rig.blend> --python launch_user.py -- <plain|rigify|custom> <tmp dir> <log dir> [launch json]"""
import sys, os, json, time, traceback
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy

A = sys.argv[sys.argv.index("--") + 1:]
KIND, TMP, LOGS = A[0], A[1], A[2]
LAUNCH = json.load(open(A[3], encoding="utf-8")) if len(A) > 3 else {}  # V54
import re as _re
TAG = KIND if KIND != "custom" else "custom_" + _re.sub(r"[^A-Za-z0-9]+", "_", str(LAUNCH.get("label") or os.path.splitext(os.path.basename(str(LAUNCH.get("blend", "x"))))[0]))[:30]  # V54: name part of the status files
SELFTEST = float(os.environ.get("PUPPET_W5_SELFTEST", "0") or 0)
ST = dict(step=0, t0=time.perf_counter(), info=None, errors=[])


def status(extra=None):
    import window_setup as WS, puppet_window as PW
    d = dict(rig=KIND, tag=TAG, launch=LAUNCH, ready=bool(ST["info"]), info=ST["info"], errors=ST["errors"], selftest_seconds=SELFTEST)
    try:
        win, area, region, space = WS.win_area(); ob = bpy.context.object
        d.update(object=ob.name if ob else None, mode=ob.mode if ob else None, tool=bpy.context.workspace.tools.from_space_view3d_mode('POSE', create=False).idname,
                 sidebar_tab=[r.active_panel_category for r in area.regions if r.type == 'UI'][0], shading=space.shading.type, sidebar_open=bool(space.show_region_ui),
                 puppet_core_ready=bool(PW.CORE.ready), joints=int(PW.CORE.R.S.N), autokey=bool(bpy.context.scene.tool_settings.use_keyframe_insert_auto),
                 overlay_error=getattr(PW.CORE, "_draw_err", None), carry_mode=PW.CORE.carry_mode, solver_carry_mode=getattr(PW.CORE.solver, "carry_mode", None), release_cap_ms=PW.CORE.release_cap_ms, title=PW.TITLE, blend=bpy.data.filepath, label=PW.CORE.label, notes=PW.CORE.notes, bones_overlay=bool(space.overlay.show_bones), bones_hidden_by_tool=bool(PW.CORE.bones_hidden))  # M53, V54
    except Exception as e: d["status_error"] = repr(e)
    if extra: d.update(extra)
    return d


def tick():
    import window_setup as WS
    try:
        if ST["step"] == 0:
            ST["step"] = 1
            ST["info"] = WS.prepare(KIND, TMP, mode="keep") if KIND != "custom" else WS.prepare("custom", TMP, mode="keep", map_path=LAUNCH.get("map"), armature=LAUNCH.get("armature") or None, label=LAUNCH.get("label", ""), notes=LAUNCH.get("notes", ""), first_fk="fk" if LAUNCH.get("fk_start") else False, default_pins=bool(LAUNCH.get("default_pins")))  # V54
            print("PUPPET READY step 1 (tool, pose mode, view)", json.dumps(ST["info"], default=str), flush=True)
            return 1.0
        if ST["step"] == 1:
            ST["step"] = 2
            ok = WS.select_category(); print("PUPPET READY step 2 (sidebar tab Puppet:", ok, ")", flush=True)
            return 1.0
        if ST["step"] == 2:
            ST["step"] = 3; s = status()
            os.makedirs(LOGS, exist_ok=True); json.dump(s, open(os.path.join(LOGS, "ready_%s.json" % TAG), "w"), indent=1, default=str)
            print("PUPPET READY", json.dumps(s, default=str), flush=True)
            try:   # v6.8: the face joins; without a usable face the window stays as it was
                import puppet_window as PW, face_bridge; face_bridge.start(PW.CORE, PW, ST["info"]["map"])
            except Exception: print("FACE BRIDGE off:", traceback.format_exc(), flush=True)
            if os.environ.get("MARRY_TEST"):
                import puppet_window as PW, marry_test
                if os.environ.get("ANIM_TEST"): import anim_test; anim_test.start(PW); return None   # V611 (AN): the animation pass (anim.sh): two shots animated in the window with Auto key on, then measured; quits at the end
                if os.environ.get("S7_ONLY"): import s7_diag; s7_diag.start(PW, lambda PW_: bpy.ops.wm.quit_blender()); return None   # V611 (S7): the forearm turn diagnosis (s7.sh)
                if os.environ.get("L_ONLY"): import v611l_test; v611l_test.start(PW, lambda PW_: bpy.ops.wm.quit_blender()); return None   # V611 (L-1): the Crisp outline pictures (l.sh)
                if os.environ.get("H_ONLY"): import v611h_test; v611h_test.start(PW, lambda PW_: bpy.ops.wm.quit_blender()); return None   # V611 (H2): gestures and keys on other keymaps (h.sh)
                if os.environ.get("K_ONLY"): import v611k_test; v611k_test.start(PW, lambda PW_: bpy.ops.wm.quit_blender()); return None   # V611 (pfix_keys): the release / keys checks alone (k.sh)
                if os.environ.get("U_ONLY"): import v611u_test; v611u_test.start(PW, lambda PW_: bpy.ops.wm.quit_blender()); return None   # V611 (U/G/K): the polish checks alone (u.sh, quick loop while fixing)
                if os.environ.get("R2_ONLY"): import r2_test; r2_test.start(PW, lambda PW_: bpy.ops.wm.quit_blender()); return None   # V611 (R2-S1, S2, S3, S7): the exit-path checks alone (t_x.sh)
                if os.environ.get("RE_ONLY"): import re_test; re_test.start(PW, lambda PW_: bpy.ops.wm.quit_blender()); return None   # V611 (RE-5): the re-entry cache checks alone (t_re.sh)
                if os.environ.get("F_ONLY"):   # V611 (F2): F_ONLY=1 runs only the final-slice checks (f_test), F_ONLY=2 runs the bend checks (bend_test) and then f_test; both quit at the end (quick loop while fixing)
                    import f_test, bend_test; (bend_test.start(PW, lambda PW_: f_test.start(PW_, lambda PW__: bpy.ops.wm.quit_blender())) if os.environ["F_ONLY"] == "2" else f_test.start(PW, lambda PW__: bpy.ops.wm.quit_blender())); return None
                if os.environ.get("V611SC_ONLY") == "1": import scale_test; scale_test.start(PW, lambda PW_: bpy.ops.wm.quit_blender()); return None   # V611 (SC-1): the scale checks alone (quick loop while fixing)
                if os.environ.get("V611A_TEST", "1") == "1": import v611a_test, scale_test; v611a_test.start(PW, (lambda PW_: scale_test.start(PW_, marry_test.start)) if os.environ.get("V611SC_TEST", "1") == "1" else marry_test.start); return None   # V611 (SC-1): the scale checks run after slice A (and its I part is inside it), before the v6.10 checks  # V611 (A): slice A window checks first, then the v6.10 checks (which quit the window)
                marry_test.start(PW); return None
            if SELFTEST > 0: return SELFTEST
            return None
        if ST["step"] == 3 and SELFTEST > 0:                                           # test flag only
            ST["step"] = 4
            scr = os.path.join(os.path.dirname(os.path.abspath(LOGS)), "screens", "launcher_%s.png" % TAG)
            try:
                with WS.override(): bpy.ops.screen.screenshot(filepath=scr)
            except Exception as e: ST["errors"].append("screenshot " + repr(e))
            s = status(dict(screenshot=scr)); json.dump(s, open(os.path.join(LOGS, "selftest_%s.json" % TAG), "w"), indent=1, default=str)
            return 1.5
        if ST["step"] == 4: bpy.ops.wm.quit_blender()
    except Exception:
        ST["errors"].append(traceback.format_exc()); print("PUPPET ERROR", traceback.format_exc(), flush=True)
        try:
            os.makedirs(LOGS, exist_ok=True); json.dump(status(), open(os.path.join(LOGS, "ready_%s.json" % TAG), "w"), indent=1, default=str)
        except Exception: pass
        if SELFTEST > 0: bpy.ops.wm.quit_blender()
    return None


bpy.app.timers.register(tick, first_interval=2.5, persistent=True)
