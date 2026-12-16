"""Starts inside the hands-on window: loads the rig operators (not in -Plain mode), selects the armature, enters Pose Mode,
opens the sidebar on the Rig tab, frames the view and prints RIG READY.
  <program> ... --python launch_user.py -- <ops|plain> [code dir]
This file is for the hands-on window only. The tests call the operators headless.
"""
import bpy, sys, os

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["ops"]
MODE = args[0]
HERE = os.path.dirname(os.path.abspath(__file__))
if MODE == "ops":
    sys.path.insert(0, HERE)
    import bfa_rig_ops
    bfa_rig_ops.register()
    print("bfa_rig_ops registered (the buttons come from this module, not from the file)")
else:
    print("PLAIN: no operators module loaded, the file is used as any Blender user would find it")


def setup():
    wm = bpy.context.window_manager
    if not wm.windows:
        return 0.5                                   # window not ready yet, try again
    rig = next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
    if rig is None:
        print("RIG NOT FOUND")
        return None
    win = wm.windows[0]
    for o in bpy.data.objects:
        o.select_set(False)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    area = next((a for a in win.screen.areas if a.type == 'VIEW_3D'), None)
    with bpy.context.temp_override(window=win, area=area, region=next(r for r in area.regions if r.type == 'WINDOW')):
        bpy.ops.object.mode_set(mode='POSE')
        rig.data.bones.active = rig.data.bones["ik_hand.L"] if "ik_hand.L" in rig.data.bones else rig.data.bones[0]
        area.spaces[0].show_region_ui = True          # the sidebar
        try:
            bpy.ops.pose.select_all(action='DESELECT')
            bpy.ops.view3d.view_selected()
            bpy.ops.view3d.view_axis(type='FRONT')    # the arm is easiest to read from the front
            bpy.ops.view3d.view_all()
        except Exception as e:                        # a framing failure must not stop the demo
            print("framing skipped:", e)
    ui = next((r for r in area.regions if r.type == 'UI'), None)
    if MODE == "ops" and ui is not None:
        try:
            ui.active_panel_category = "Rig"          # open the Rig tab
        except Exception as e:
            print("could not select the Rig tab by script, click it in the sidebar:", e)
    print("RIG READY", MODE, rig.name)
    return None


bpy.app.timers.register(setup, first_interval=1.0)
