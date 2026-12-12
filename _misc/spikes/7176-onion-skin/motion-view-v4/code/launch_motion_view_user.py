"""Loaded with --python into the animator's own Bforartists window by launch_motion_view.ps1.

What: registers the Motion View add-on, gets the window ready (character in Pose Mode with one bone selected, view, defaults) and prints
MOTION VIEW READY. Nothing else: no event simulation, no timer that quits, no watchdog.
  bforartists --factory-startup <copy of scene.blend> --python launch_motion_view_user.py -- <walk|tentacle|rigify|custom> <log dir> [gizmo|tool]
v2: paths follow the selection; nothing is pinned. The character is put in Pose Mode with ONE bone selected (the hips on the walk) so one path
with tangent handles is visible at once, and the key nearest the playhead is selected. Select the Ball in Object Mode to see its curve handles.

PROTOTYPE ONLY: this whole script exists because the add-on is started from outside. A native feature is simply part of the build.
"""
import sys, os, json, time, traceback
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy

A = sys.argv[sys.argv.index("--") + 1:]
KIND, LOGS = {"biped": "walk"}.get(A[0], A[0]), A[1]
HANDLES = (A[2] if len(A) > 2 else "gizmo").lower()
# which bone is selected at the start (its path shows; nothing is pinned)
DEFAULTS = {
    "walk": dict(armature="PLAIN ARMATURE A", frame=25, select="mixamorig:Hips", point='HEAD', view="RIGHT"),
    "tentacle": dict(armature="PLAIN ARMATURE T12", frame=20, select="t12", point='TIP', view="FRONT"),
    "rigify": dict(armature="RIG BIPED Light", frame=13, select="torso", point='HEAD', view="RIGHT"),
}
ST = dict(step=0, info={}, errors=[])


def win_area():
    win = bpy.context.window_manager.windows[0]
    for a in win.screen.areas:
        if a.type == 'VIEW_3D':
            return win, a, [r for r in a.regions if r.type == 'WINDOW'][0], a.spaces.active
    raise RuntimeError("no 3D view")


def override():
    win, a, r, sp = win_area()
    return bpy.context.temp_override(window=win, area=a, region=r)


def tick():
    """Two timer steps: step 1 sets up the character, view and Motion View defaults; step 2 reads the result into a ready file. Timer-driven because
    the window must exist before the view and the tool can be set (a --python script runs before the window is up)."""
    try:
        if ST["step"] == 0:
            ST["step"] = 1
            import motion_view as MV
            from motion_view.mv_runtime import RT, CfgView
            MV.register()
            from motion_view import mv_log
            mv_log.start(LOGS)                                             # v3: one JSON line per event in logs\events_<stamp>.jsonl (PROTOTYPE ONLY)
            sc = bpy.context.scene
            cfg = DEFAULTS.get(KIND, {})
            arm = bpy.data.objects.get(cfg.get("armature", "")) or next((o for o in bpy.data.objects if o.type == 'ARMATURE' and not o.name.startswith(("META", "WGT"))), None)
            win, area, region, space = win_area()
            with override():
                for o in bpy.context.view_layer.objects:
                    o.select_set(False)
                if arm is not None:
                    bpy.context.view_layer.objects.active = arm
                    arm.select_set(True)
                    if arm.mode != 'POSE':
                        bpy.ops.object.mode_set(mode='POSE')
                    for pb in arm.pose.bones:                          # v2: exactly one bone selected: its path (with handles) is the one shown
                        pb.select = pb.name == cfg.get("select")
                    if cfg.get("select") in arm.data.bones:
                        arm.data.bones.active = arm.data.bones[cfg["select"]]
                if cfg.get("frame"):
                    sc.frame_set(cfg["frame"])
                space.shading.type = 'SOLID'
                space.show_region_ui = True
                try:
                    bpy.ops.view3d.view_axis(type=cfg.get("view", "RIGHT"))
                    for o in bpy.context.view_layer.objects:           # frame the whole character, then select just the armature again
                        if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == arm for m in o.modifiers):
                            o.select_set(True)
                    bpy.ops.view3d.view_selected()
                    for o in bpy.context.view_layer.objects:
                        o.select_set(o == arm)
                except Exception as e:   # the window is not ready for a view change: report in the ready file, keep going
                    ST["errors"].append("view " + repr(e))
            pg = bpy.context.window_manager.motion_view
            pg.use_blender_settings = False
            pg.path_type = 'RANGE'
            pg.frame_start, pg.frame_end, pg.frame_step = sc.frame_start, sc.frame_end, 1
            pg.ghost_mode, pg.ghost_before, pg.ghost_after, pg.ghost_style = 'KEYS', 3, 3, 'SOLID'
            pg.color_mode = 'SPEED'
            pg.path_follow_selection = True
            pg.path_bone_point = 'AUTO'                                    # per bone: Head for roots and controls, Tip for limbs
            pg.ghost_target = 'ACTIVE'                                     # v3.1: onion skins only on what you work on
            pg.path_edit = True
            pg.edit_ghost = 'ACTIVE'
            pg.handles_mode = 'TOOL' if HANDLES == "tool" else 'GIZMO'
            RT.setup(CfgView(pg, RT), sc)
            RT.pins = []                                                   # nothing pinned: paths follow the selection
            pg.ghost_on = True                                             # the Overlays checkboxes start the runtime
            pg.paths_on = True
            for _ in range(8):                                             # fill the first frames now, then select the key nearest the playhead
                RT.tick()
            try:
                from motion_view import mv_edit as E, mv_cache as C
                sp = next((x for x in RT.specs if x.kind == 'BONE'), None)
                if sp is not None:
                    ks = [int(round(k)) for k in C.key_frames_of_bone(RT.cache.arms[sp.owner], sp.bone)]
                    if ks:
                        E.set_selection(RT, {sp.key: {min(ks, key=lambda k: abs(k - sc.frame_current))}})
            except Exception as e:   # the first key selection is a convenience
                ST["errors"].append("select key " + repr(e))
            ST["info"] = dict(kind=KIND, armature=arm.name if arm else None, pins=RT.pins, frame=sc.frame_current, handles=HANDLES, selected={str(k): sorted(v) for k, v in RT.sel.items()})
            print("MOTION VIEW READY step 1", json.dumps(ST["info"], default=str), flush=True)
            return 1.0
        if ST["step"] == 1:
            ST["step"] = 2
            win, area, region, space = win_area()
            if HANDLES == "tool":                                          # only the tool route needs the tool; the gizmo works with any tool
                try:
                    with override():
                        arm = bpy.context.object
                        tool = "motion_view.path_tool" if (arm and arm.mode == 'POSE') else "motion_view.path_tool_object"
                        bpy.ops.wm.tool_set_by_id(name=tool)
                except Exception as e:   # tool selection needs a real window: report it
                    ST["errors"].append("tool " + repr(e))
            os.makedirs(LOGS, exist_ok=True)
            from motion_view.mv_runtime import RT
            s = dict(ready=True, info=ST["info"], errors=ST["errors"], active=RT.active, specs=[sp.label for sp in RT.specs])
            json.dump(s, open(os.path.join(LOGS, "ready_%s.json" % KIND), "w"), indent=1, default=str)
            print("MOTION VIEW READY", json.dumps(s, default=str), flush=True)
    except Exception:   # any error is printed and written to the ready file, never silent
        ST["errors"].append(traceback.format_exc())
        print("MOTION VIEW ERROR", traceback.format_exc(), flush=True)
    return None


bpy.app.timers.register(tick, first_interval=2.5, persistent=True)
