"""Runs inside the user's window (started by launch_user_window.ps1): sets the drop test up.
args after "--": <subject light|heavy|sculpt> <with_rig 0|1> <logs folder>"""
import bpy, sys, os, math
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
subject, with_rig, logs = sys.argv[sys.argv.index("--") + 1:][:3]
import bfa_rig_drop

LOG = os.path.join(logs, "launch_user_%s.log" % subject)
def log(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    try:
        open(LOG, "a").write(s + "\n")
    except OSError:
        pass

bfa_rig_drop.register()
# the part asset as a local asset ("Current File" in the shelf)
asset_file = os.path.join(ROOT, "assets", "rig_parts.blend")
with bpy.data.libraries.load(asset_file, link=False, assets_only=True) as (src, dst):
    dst.objects = list(src.objects)
# and the same folder as a custom library (the "Custom" route); settings are private to this launcher
try:
    libs = bpy.context.preferences.filepaths.asset_libraries
    if "Rig Parts" not in [l.name for l in libs]:
        libs.new(name="Rig Parts", directory=os.path.join(ROOT, "assets"))
except Exception as ex:
    log("asset library not added:", ex)
bpy.context.window_manager.bfa_rig_follow_limb = (subject == "sculpt")
body_names = {"light": "BIPED Light", "heavy": "BIPED Heavy", "sculpt": "Mirrored skin modifier mesh__0.001"}
body = bpy.data.objects[body_names[subject]]
if with_rig == "1":
    sib = os.path.join(ROOT, "..", "7179_arm_noscript", "blend", "arm_noscript.blend")
    if os.path.exists(sib) and subject != "sculpt":
        with bpy.data.libraries.load(sib, link=False) as (src, dst):
            dst.objects = list(src.objects)
        ao = [o for o in dst.objects if o is not None and o.type == 'ARMATURE'][0]
        bpy.context.scene.collection.objects.link(ao)
        sb = ao.data.bones["spine_3"]
        sb["bfa_rig_socket"] = "limb_root"
        # the rig is built in the body's local frame: stand it there, do not move it relative to the body. The socket is a
        # point: spine_3's head plus an offset in the bone's rest space that reaches the left shoulder joint.
        ao.matrix_world = body.matrix_world.copy()
        bpy.context.view_layer.update()
        shoulder_local = ao.matrix_world.inverted() @ (body.matrix_world @ Vector((0.195, 0, 1.415)))
        sb["bfa_rig_socket_offset"] = list(sb.matrix_local.inverted() @ shoulder_local)
        log("socket armature", ao.name, "stands in the body frame; socket = spine_3 + offset at the left shoulder; drop the arm there to see it snap")
    else:
        log("-WithRig: no socket armature added (sibling file missing or subject sculpt)")


def setup():
    wm = bpy.context.window_manager
    win = wm.windows[0] if wm.windows else None
    if win is None:
        return 0.5
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = body
    body.select_set(True)
    for area in win.screen.areas:
        if area.type == 'VIEW_3D':
            sp = area.spaces.active
            sp.show_region_asset_shelf = True
            sp.show_region_ui = True
            region = [r for r in area.regions if r.type == 'WINDOW'][0]
            with bpy.context.temp_override(window=win, area=area, region=region):
                bpy.ops.view3d.view_selected()
            break
    import gpu
    log("DROP READY subject=%s backend=%s" % (subject, gpu.platform.backend_type_get()))
    return None


bpy.app.timers.register(setup, first_interval=1.0)
