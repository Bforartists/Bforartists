# SPDX-License-Identifier: GPL-2.0-or-later
"""Runs inside the hands-on window (started by launch_user_window.ps1): enables the add-on from the work folder, switches the kit on,
frames the subject and prints KIT READY with the active shelf and the backend.
args after "--": <subject stand|light|apose|sculpt> <logs folder> [selfquit]"""
import sys, os
sys.dont_write_bytecode = True      # Blender ignores PYTHONDONTWRITEBYTECODE: keep caches out of the add-on folder
HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, W)
A = sys.argv[sys.argv.index("--") + 1:]
subject, logs = A[0], A[1]
selfquit = len(A) > 2 and A[2] == "selfquit"
import bpy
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
bodies = {"stand": "BIPED Light", "light": "BIPED Light", "apose": "GEO-body_female_stylized", "sculpt": "Mirrored skin modifier mesh__0.001"}
body = bpy.data.objects[bodies[subject]]
if subject == "sculpt":
    bpy.context.window_manager.bfa_rig_max_radius = 0.2          # the sculpted arm is thicker than a human arm
if subject == "stand":
    # the stand's spine socket points up; an arm built on it with no mesh under the cursor goes out to the side
    for o in bpy.data.objects:
        if o.type == 'ARMATURE' and "spine_3" in o.data.bones:
            o.data.bones["spine_3"]["bfa_rig_socket_dir"] = [-1.0, 0.0, 0.0]
log("part objects linked into the scene (must be empty):", [o.name for o in bpy.context.scene.objects if o.name.startswith("Part")])
step = [0]


def setup():
    step[0] += 1
    wm = bpy.context.window_manager
    win = wm.windows[0] if wm.windows else None
    if win is None:
        return 0.5
    if step[0] == 1:
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        bpy.context.view_layer.objects.active = body
        body.select_set(True)
        wm.bfa_rig_kit = True
        for area in win.screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces.active.show_region_asset_shelf = True
                region = [r for r in area.regions if r.type == 'WINDOW'][0]
                with bpy.context.temp_override(window=win, area=area, region=region):
                    bpy.ops.view3d.view_axis(type='FRONT')
                    bpy.ops.view3d.view_selected()
        return 1.0
    shelf = None
    for area in win.screen.areas:
        if area.type == 'VIEW_3D':
            reg = [r for r in area.regions if r.type == 'ASSET_SHELF']
            if reg:
                with bpy.context.temp_override(window=win, area=area, region=reg[0]):
                    sh = getattr(bpy.context, "asset_shelf", None)
                    shelf = sh.bl_idname if sh else None
    import gpu
    log("KIT READY subject=%s shelf=%s backend=%s" % (subject, shelf, gpu.platform.backend_type_get()))
    if selfquit:
        try:
            bpy.ops.screen.screenshot(filepath=os.path.join(W, "screens", "launcher_%s_%s.png" % (subject, gpu.platform.backend_type_get())))
        except Exception as ex:
            log("screenshot failed", ex)
        bpy.ops.wm.quit_blender()
    return None


bpy.app.timers.register(setup, first_interval=1.5)
