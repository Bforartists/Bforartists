# SPDX-License-Identifier: GPL-2.0-or-later
"""Runs inside the hands-on window (started by launch_user_window.ps1): swaps in the changed interface script, enables the add-on from the work folder, shows the
character from the front, starts Add > Armature > Armature Assets (Edit Mode with the shelf) and prints KIT READY.  args after "--": <subject> <logs folder> [selfquit]"""
import sys, os
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, W)
sys.path.insert(0, HERE)
A = sys.argv[sys.argv.index("--") + 1:]
subject, logs = A[0], A[1]
selfquit = len(A) > 2 and A[2] == "selfquit"
import bpy
import intree_swap
intree_swap.swap(quiet=True)
import bfa_rigging

LOG = os.path.join(logs, "launch_user_%s.log" % subject)


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    try:
        open(LOG, "a").write(s + "\n")
    except OSError:
        pass


bfa_rigging.register()
step = [0]


def view3d(win):
    for area in win.screen.areas:
        if area.type == 'VIEW_3D':
            return area, next(r for r in area.regions if r.type == 'WINDOW')
    return None, None


def setup():
    step[0] += 1
    wm = bpy.context.window_manager
    win = wm.windows[0] if wm.windows else None
    if win is None:
        return 0.5
    area, region = view3d(win)
    if step[0] == 1:
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        area.spaces.active.shading.type = 'MATERIAL'
        with bpy.context.temp_override(window=win, area=area, region=region):
            bpy.ops.view3d.view_axis(type='FRONT')
            bpy.ops.view3d.view_all()
        return 1.0
    if step[0] == 2:
        with bpy.context.temp_override(window=win, area=area, region=region):
            bpy.ops.bfa_rig.armature_assets_add()
        return 1.0
    if selfquit and step[0] < 12:          # the shaders compile first
        return 1.5
    import gpu
    log("KIT READY subject=%s backend=%s mode=%s shelf=%s" % (subject, gpu.platform.backend_type_get(), bpy.context.view_layer.objects.active.mode,
                                                             area.spaces.active.show_region_asset_shelf))
    if selfquit:
        try:
            bpy.ops.screen.screenshot(filepath=os.path.join(W, "local", "screens", "launcher_%s_%s.png" % (subject, gpu.platform.backend_type_get())))
        except Exception as ex:
            log("screenshot failed", ex)
        bpy.ops.wm.quit_blender()
    return None


bpy.app.timers.register(setup, first_interval=1.5)
