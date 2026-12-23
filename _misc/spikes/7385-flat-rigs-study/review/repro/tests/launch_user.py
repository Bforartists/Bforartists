# SPDX-License-Identifier: GPL-2.0-or-later
"""Start-up of a hand-testing window of the flat rigs study: the add-on from this folder (-- ... today: the unchanged copy), kit on, front view,
material colours. Arguments: -- <log folder> <trial|today> [selfquit]"""
import sys, os
sys.dont_write_bytecode = True
ARGS = sys.argv[sys.argv.index("--") + 1:]
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(W, "baseline") if ARGS[1] == "today" else W)
import bpy
import bfa_rigging
bfa_rigging.register()


def ready():
    wm = bpy.context.window_manager
    win = wm.windows[0]
    area = next(a for a in win.screen.areas if a.type == 'VIEW_3D')
    region = next(r for r in area.regions if r.type == 'WINDOW')
    wm.bfa_rig_kit = True
    space = area.spaces.active
    space.shading.type = 'MATERIAL'
    space.overlay.show_floor = False
    space.overlay.show_axis_x = space.overlay.show_axis_y = False
    with bpy.context.temp_override(window=win, area=area, region=region):
        for o in bpy.context.view_layer.objects:
            o.select_set(o.type in ('MESH', 'GREASEPENCIL'))
        bpy.ops.view3d.view_axis(type='FRONT')
        bpy.ops.view3d.view_selected()
        bpy.ops.object.select_all(action='DESELECT')
    print("KIT READY", ARGS[1], os.path.dirname(bfa_rigging.__file__), flush=True)
    if "selfquit" in ARGS:
        def shot():
            with bpy.context.temp_override(window=win):
                bpy.ops.screen.screenshot(filepath=os.path.join(W, "screens", "launch_selfcheck.png"))
                bpy.ops.wm.quit_blender()
        bpy.app.timers.register(shot, first_interval=25.0)
    return None


bpy.app.timers.register(ready, first_interval=1.0)
