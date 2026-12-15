"""T9, the one live window run (Bforartists window, simulated events, self-quitting): the S-curved 12-bone chain with a tube.
Opens the Armature menu (screenshot), runs Quick Bendy Bone with 3 units from Edit Mode through the operator's invoke, checks one undo and
redo in the real window, goes to Pose Mode, bends the chain with the controls, opens the sidebar section and the Pose menu (screenshots).
Args after "--": <tag> ; started by run_live.ps1 (watchdog on exactly that PID)."""
import sys, os, json, time, traceback, math
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); REV = os.path.dirname(HERE); W = os.path.dirname(REV)
# Review copy of the builder's tests/live_t9.py: the add-on is imported from the builder's folder (read only),
# everything is written into review/ (screens, results, logs). Only these path lines are changed.
sys.path.insert(0, W); sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils import Vector, Matrix
SCREENS = os.path.join(REV, "screens"); RESULTS = os.path.join(REV, "results"); LOGS = os.path.join(REV, "logs")
TAG = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "t9"
OUT = dict(tag=TAG, checks=[], backend=None)
_log = open(os.path.join(LOGS, "live_%s.log" % TAG), "w")
perf = time.perf_counter


def log(*a):
    s = " ".join(str(x) for x in a); _log.write(s + "\n"); _log.flush(); print(s, flush=True)


def check(name, ok, **kw):
    OUT["checks"].append(dict(name=name, ok=bool(ok), **kw)); log("CHECK", "PASS" if ok else "FAIL", name, json.dumps(kw, default=str)[:300])


def win(): return bpy.context.window_manager.windows[0]


def area3d():
    for a in win().screen.areas:
        if a.type == 'VIEW_3D': return a
    raise RuntimeError("no 3D view")


def region(a, t):
    return [r for r in a.regions if r.type == t][0]


def override(t='WINDOW'):
    a = area3d()
    return bpy.context.temp_override(window=win(), area=a, region=region(a, t), screen=win().screen)


def send(type_, value, x=0, y=0, **kw): win().event_simulate(type=type_, value=value, x=int(x), y=int(y), **kw)


def shot(name):
    p = os.path.join(SCREENS, "%s_%s.png" % (TAG, name))
    with override():
        bpy.ops.screen.screenshot(filepath=p)
    log("screenshot", p)
    return p


def sleep(s): return ("sleep", s)


def state(arm, tube):
    bpy.context.view_layer.update()
    ob = arm
    cons = sum(len(pb.constraints) for pb in ob.pose.bones)
    return dict(bones=len(ob.data.edit_bones if ob.mode == 'EDIT' else ob.data.bones), cons=cons, groups=sorted(g.name for g in tube.vertex_groups))


def test():
    # splash: click Continue (position as in the other live tests of this machine for the 1300x800 window)
    # review change: the splash of this settings folder is closed with Esc (the builder's click closed theirs)
    send('MOUSEMOVE', 'NOTHING', 648, 199); yield sleep(0.3)
    send('ESC', 'PRESS', 648, 199); yield sleep(0.1); send('ESC', 'RELEASE', 648, 199); yield sleep(0.5)
    send('MOUSEMOVE', 'NOTHING', 700, 300); yield sleep(0.3)
    import bfa_quick_bendy as qb
    qb.register()
    arm = bpy.data.objects["Rig"]; tube = bpy.data.objects["Tube"]
    OUT["backend"] = __import__("gpu").platform.backend_type_get()
    OUT["blender"] = bpy.app.version_string
    arm.show_in_front = True
    a = area3d()
    a.spaces.active.shading.type = 'SOLID'
    a.spaces.active.shading.show_xray = False
    tube.display_type = 'SOLID'
    for o in bpy.context.view_layer.objects: o.select_set(False)
    bpy.context.view_layer.objects.active = arm; arm.select_set(True)
    with override():
        bpy.ops.view3d.view_axis(type='FRONT')
        bpy.ops.view3d.view_selected()
        a.spaces.active.region_3d.view_distance *= 1.6
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.armature.select_all(action='SELECT')
    yield sleep(0.8)
    before = state(arm, tube)
    shot("01_edit_chain_selected")
    # the Armature menu with the new entries
    with override():
        bpy.ops.wm.call_menu(name='VIEW3D_MT_edit_armature')
    yield sleep(0.8)
    shot("02_armature_menu")
    send('ESC', 'PRESS'); yield sleep(0.1); send('ESC', 'RELEASE'); yield sleep(0.5)
    # run the operator through its invoke (as the menu entry does), with undo pushing
    with override():
        r = bpy.ops.armature.bfa_quick_bendy_bone('INVOKE_DEFAULT', action='CONVERT', units='COUNT', unit_count=3, segments_mode='AUTO', handle_type='TANGENT')
    yield sleep(1.0)
    after = state(arm, tube)
    check("operator ran from the window", 'FINISHED' in r, result=str(r), before=before, after=after)
    check("3 units: 4 controls + 3 bendy bones, 3 Stretch To, groups merged", after["bones"] == 7 and after["cons"] == 3 and len(after["groups"]) == 3, **after)
    shot("03_converted_edit_mode_redo_panel")
    # Pose Mode: bend with the controls
    a = area3d()
    with override():
        bpy.ops.object.mode_set(mode='POSE')
    yield sleep(0.5)
    ctrls = sorted([b for b in arm.data.bones if not b.use_deform], key=lambda b: b.head_local.z)
    unit_bones = sorted([b for b in arm.data.bones if b.use_deform], key=lambda b: b.head_local.z)
    pb = arm.pose.bones
    for p in pb: p.select = False
    pb[ctrls[-1].name].rotation_mode = 'XYZ'
    pb[ctrls[-1].name].rotation_euler = (0, math.radians(70), 0)
    pb[ctrls[-1].name].location = (0.15, 0.35, 0.0)
    pb[ctrls[2].name].rotation_mode = 'XYZ'
    pb[ctrls[2].name].rotation_euler = (0, math.radians(-35), 0)
    pb[unit_bones[1].name].select = True
    arm.data.bones.active = arm.data.bones[unit_bones[1].name]
    a.spaces.active.show_region_ui = True
    region(a, 'UI').active_panel_category = "Item"
    bpy.context.view_layer.update()
    for r_ in a.regions: r_.tag_redraw()
    win().screen.areas.update() if hasattr(win().screen.areas, "update") else None
    yield sleep(1.5)
    for r_ in a.regions: r_.tag_redraw()
    yield sleep(1.0)
    dg = bpy.context.evaluated_depsgraph_get()
    ev = tube.evaluated_get(dg).data
    V = np.empty(len(ev.vertices) * 3); ev.vertices.foreach_get('co', V)
    V0 = np.empty_like(V); tube.data.vertices.foreach_get('co', V0)
    check("the mesh bends in Pose Mode with the controls moved", float(np.abs(V - V0).max()) > 0.2, max_move_m=float(np.abs(V - V0).max()))
    shot("04_pose_mode_controls_moved_sidebar")
    # the slider section really edits the selected bendy bones
    pb[unit_bones[1].name].select = True
    bpy.context.window_manager.bfa_quick_bendy.segments = 6
    yield sleep(0.5)
    check("sidebar slider sets the selected bendy bone's segments", arm.data.bones[unit_bones[1].name].bbone_segments == 6, seg=arm.data.bones[unit_bones[1].name].bbone_segments)
    with override():
        bpy.ops.wm.call_menu(name='VIEW3D_MT_pose')
    yield sleep(0.8)
    shot("05_pose_menu")
    send('ESC', 'PRESS'); yield sleep(0.1); send('ESC', 'RELEASE'); yield sleep(0.4)
    # Undo with REAL key presses (Ctrl+Z, Ctrl+Shift+Z) over the 3D view, last because the first run crashed in a Python-called undo.
    # The operator ended in Pose Mode (one memfile undo step): press Ctrl+Z until the 12 plain bones are back, recording what each press did.
    log("UNDO TEST starts; state", state(arm, tube), arm.mode)
    OUT["undo_presses"] = []
    for i in range(5):
        win().event_simulate(type='Z', value='PRESS', x=500, y=400, ctrl=True)
        yield sleep(0.2)
        win().event_simulate(type='Z', value='RELEASE', x=500, y=400, ctrl=True)
        yield sleep(1.0)
        arm = bpy.data.objects["Rig"]; tube = bpy.data.objects["Tube"]
        st_ = state(arm, tube); st_["mode"] = arm.mode
        OUT["undo_presses"].append(st_); log("after Ctrl+Z press", i + 1, st_)
        if st_["bones"] == 12 and st_["cons"] == 0:
            break
    check("Ctrl+Z (real key presses) brings back the 12 plain bones, no constraints and the 12 vertex groups",
          st_["bones"] == 12 and st_["cons"] == 0 and len(st_["groups"]) == 12, presses=len(OUT["undo_presses"]), final=st_)
    shot("06_after_undo")
    win().event_simulate(type='Z', value='PRESS', x=500, y=400, ctrl=True, shift=True)
    yield sleep(0.2)
    win().event_simulate(type='Z', value='RELEASE', x=500, y=400, ctrl=True, shift=True)
    yield sleep(1.0)
    arm = bpy.data.objects["Rig"]; tube = bpy.data.objects["Tube"]
    st2 = state(arm, tube); st2["mode"] = arm.mode
    log("after Ctrl+Shift+Z", st2)
    OUT["redo_press"] = st2
    shot("07_after_redo")


def run():
    t0 = perf(); gen = test(); st = dict(wait=None)

    def finish():
        OUT["elapsed_s"] = round(perf() - t0, 1)
        OUT["all_ok"] = all(c["ok"] for c in OUT["checks"]) and "error" not in OUT
        json.dump(OUT, open(os.path.join(RESULTS, "live_%s.json" % TAG), "w"), indent=1, default=str)
        log("RESULT all_ok=", OUT["all_ok"])
        try: bpy.ops.wm.quit_blender()
        except Exception: os._exit(0)

    def tick():
        if perf() - t0 > 150:
            OUT["error"] = "watchdog: more than 150 s"; finish(); return None
        if st["wait"] is not None:
            if perf() < st["wait"]: return 0.01
            st["wait"] = None
        try:
            r = next(gen)
        except StopIteration:
            finish(); return None
        except Exception:
            OUT["error"] = traceback.format_exc(); log(OUT["error"]); finish(); return None
        if r and r[0] == "sleep": st["wait"] = perf() + r[1]
        return 0.01
    bpy.app.timers.register(tick, first_interval=1.0)


run()
