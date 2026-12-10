"""Loaded with --python into the animator's own Bforartists window by launch_motion_view.ps1. Registers the Motion View add-on, gets the
window ready (character in Pose Mode, Motion Path tool, Motion tab, side view, defaults) and prints MOTION VIEW READY. Nothing else: no
event simulation, no timer that quits, no watchdog.
bforartists --factory-startup <copy of scene.blend> --python launch_motion_view_user.py -- <walk|tentacle|rigify|custom> <log dir>"""
import sys, os, json, time, traceback
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy

A = sys.argv[sys.argv.index("--") + 1:]
KIND, LOGS = {"biped": "walk"}.get(A[0], A[0]), A[1]
# which bones get a path by default (hands' tips + hips on the biped; the tip of the tentacle; hands' tips + torso on the Rigify rig)
DEFAULTS = {
    "walk": dict(armature="PLAIN ARMATURE A", frame=25, pins=[("mixamorig:LeftHand", "TIP"), ("mixamorig:RightHand", "TIP"), ("mixamorig:Hips", "HEAD")], view="RIGHT"),
    "tentacle": dict(armature="PLAIN ARMATURE T12", frame=20, pins=[("t12", "TIP"), ("t08", "TIP")], view="FRONT"),
    "rigify": dict(armature="RIG BIPED Light", frame=13, pins=[("hand_ik.L", "TIP"), ("hand_ik.R", "TIP"), ("torso", "HEAD")], view="RIGHT"),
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
    try:
        if ST["step"] == 0:
            ST["step"] = 1
            import motion_view as MV
            from motion_view.mv_runtime import RT, CfgView
            MV.register()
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
                    for pb in arm.pose.bones:                          # no bone selected: the paths shown are the default pins only
                        pb.select = False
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
                except Exception as e:
                    ST["errors"].append("view " + repr(e))
            pg = bpy.context.window_manager.motion_view
            pg.use_blender_settings = False
            pg.path_type = 'RANGE'
            pg.frame_start, pg.frame_end, pg.frame_step = sc.frame_start, sc.frame_end, 1
            pg.ghost_mode, pg.ghost_before, pg.ghost_after, pg.ghost_style = 'KEYS', 3, 3, 'SOLID'
            pg.color_mode = 'SPEED'
            pg.path_follow_selection = True
            RT.setup(CfgView(pg, RT), sc)
            if arm is not None:
                RT.pins = [(arm.name, b, pt) for b, pt in cfg.get("pins", [])]
            pg.enabled = True
            ST["info"] = dict(kind=KIND, armature=arm.name if arm else None, pins=RT.pins, frame=sc.frame_current)
            print("MOTION VIEW READY step 1", json.dumps(ST["info"], default=str), flush=True)
            return 1.0
        if ST["step"] == 1:
            ST["step"] = 2
            win, area, region, space = win_area()
            try:
                for r in area.regions:
                    if r.type == 'UI':
                        r.active_panel_category = "Motion"
            except Exception as e:
                ST["errors"].append("category " + repr(e))
            try:
                with override():
                    arm = bpy.context.object
                    tool = "motion_view.path_tool" if (arm and arm.mode == 'POSE') else "motion_view.path_tool_object"
                    bpy.ops.wm.tool_set_by_id(name=tool)
            except Exception as e:
                ST["errors"].append("tool " + repr(e))
            os.makedirs(LOGS, exist_ok=True)
            from motion_view.mv_runtime import RT
            s = dict(ready=True, info=ST["info"], errors=ST["errors"], active=RT.active, specs=[sp.label for sp in RT.specs])
            json.dump(s, open(os.path.join(LOGS, "ready_%s.json" % KIND), "w"), indent=1, default=str)
            print("MOTION VIEW READY", json.dumps(s, default=str), flush=True)
    except Exception:
        ST["errors"].append(traceback.format_exc())
        print("MOTION VIEW ERROR", traceback.format_exc(), flush=True)
    return None


bpy.app.timers.register(tick, first_interval=2.5, persistent=True)
