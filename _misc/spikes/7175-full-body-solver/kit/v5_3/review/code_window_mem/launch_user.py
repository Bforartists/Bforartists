"""W5 NEW FILE. Loaded by launch_user_window.ps1 with --python into the animator's own Bforartists window. Gets the window ready (armature in Pose Mode, Puppet Pose tool
selected, Puppet sidebar tab open, view framed, solid shading) and prints PUPPET READY. Nothing else: no event simulation, no timers that quit, no watchdog.
Test flag (off by default): environment variable PUPPET_W5_SELFTEST=<seconds> makes this script write a status file, take a screenshot and quit after that many seconds.
bforartists --factory-startup <copy of rig.blend> --python launch_user.py -- <plain|rigify> <tmp dir> <log dir>"""
import sys, os, json, time, traceback
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy

A = sys.argv[sys.argv.index("--") + 1:]
KIND, TMP, LOGS = A[0], A[1], A[2]
SELFTEST = float(os.environ.get("PUPPET_W5_SELFTEST", "0") or 0)
ST = dict(step=0, t0=time.perf_counter(), info=None, errors=[])


def status(extra=None):
    import window_setup as WS, puppet_window as PW
    d = dict(rig=KIND, ready=bool(ST["info"]), info=ST["info"], errors=ST["errors"], selftest_seconds=SELFTEST)
    try:
        win, area, region, space = WS.win_area(); ob = bpy.context.object
        d.update(object=ob.name if ob else None, mode=ob.mode if ob else None, tool=bpy.context.workspace.tools.from_space_view3d_mode('POSE', create=False).idname,
                 sidebar_tab=[r.active_panel_category for r in area.regions if r.type == 'UI'][0], shading=space.shading.type, sidebar_open=bool(space.show_region_ui),
                 puppet_core_ready=bool(PW.CORE.ready), joints=int(PW.CORE.R.S.N), autokey=bool(bpy.context.scene.tool_settings.use_keyframe_insert_auto),
                 overlay_error=getattr(PW.CORE, "_draw_err", None), carry_mode=PW.CORE.carry_mode, solver_carry_mode=getattr(PW.CORE.solver, "carry_mode", None), release_cap_ms=PW.CORE.release_cap_ms, title=PW.TITLE, blend=bpy.data.filepath)  # M53
    except Exception as e: d["status_error"] = repr(e)
    if extra: d.update(extra)
    return d


def tick():
    import window_setup as WS
    try:
        if ST["step"] == 0:
            ST["step"] = 1
            ST["info"] = WS.prepare(KIND, TMP, mode="keep"); print("PUPPET READY step 1 (tool, pose mode, view)", json.dumps(ST["info"], default=str), flush=True)
            return 1.0
        if ST["step"] == 1:
            ST["step"] = 2
            ok = WS.select_category(); print("PUPPET READY step 2 (sidebar tab Puppet:", ok, ")", flush=True)
            return 1.0
        if ST["step"] == 2:
            ST["step"] = 3; s = status()
            os.makedirs(LOGS, exist_ok=True); json.dump(s, open(os.path.join(LOGS, "ready_%s.json" % KIND), "w"), indent=1, default=str)
            print("PUPPET READY", json.dumps(s, default=str), flush=True)
            if SELFTEST > 0: return SELFTEST
            return None
        if ST["step"] == 3 and SELFTEST > 0:                                           # test flag only
            ST["step"] = 4
            scr = os.path.join(os.path.dirname(os.path.abspath(LOGS)), "screens", "launcher_%s.png" % KIND)
            try:
                with WS.override(): bpy.ops.screen.screenshot(filepath=scr)
            except Exception as e: ST["errors"].append("screenshot " + repr(e))
            s = status(dict(screenshot=scr)); json.dump(s, open(os.path.join(LOGS, "selftest_%s.json" % KIND), "w"), indent=1, default=str)
            return 1.5
        if ST["step"] == 4: bpy.ops.wm.quit_blender()
    except Exception:
        ST["errors"].append(traceback.format_exc()); print("PUPPET ERROR", traceback.format_exc(), flush=True)
        try:
            os.makedirs(LOGS, exist_ok=True); json.dump(status(), open(os.path.join(LOGS, "ready_%s.json" % KIND), "w"), indent=1, default=str)
        except Exception: pass
        if SELFTEST > 0: bpy.ops.wm.quit_blender()
    return None


bpy.app.timers.register(tick, first_interval=2.5, persistent=True)
