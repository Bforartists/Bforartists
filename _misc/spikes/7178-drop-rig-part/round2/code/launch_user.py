"""Runs inside the hands-on window (started by launch_user_window.ps1): sets the drag-to-build test up.
args after "--": <subject light|heavy|apose|sculpt> <with_rig 0|1> <logs folder>"""
import bpy, sys, os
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
# the part asset as a local asset ("Current File" in the shelf). The object is loaded into the file's data but never linked into the scene.
asset_file = os.path.join(ROOT, "assets", "rig_parts.blend")
with bpy.data.libraries.load(asset_file, link=False, assets_only=True) as (src, dst):
    dst.objects = list(src.objects)
try:
    libs = bpy.context.preferences.filepaths.asset_libraries
    if "Rig Parts" not in [l.name for l in libs]:
        libs.new(name="Rig Parts", directory=os.path.join(ROOT, "assets"))
except Exception as ex:
    log("asset library not added:", ex)
bodies = {"light": "BIPED Light", "heavy": "BIPED Heavy", "apose": "GEO-body_female_stylized", "sculpt": "Mirrored skin modifier mesh__0.001"}
body = bpy.data.objects[bodies[subject]]
if subject == "sculpt":
    bpy.context.window_manager.bfa_rig_max_radius = 0.2          # the sculpted arm is much thicker than a human arm
if with_rig == "1":
    log("torso stand: spine and left arm with the right-arm socket on spine_3 (the blue ring). Drop the arm on the ring, then drop a second arm on the first arm's wrist socket")
stray = [o.name for o in bpy.context.scene.objects if o.name.startswith("Part")]
log("part objects linked into the scene (must be empty):", stray)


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
            ui = next((r for r in area.regions if r.type == 'UI'), None)
            if ui is not None:
                try:
                    ui.active_panel_category = "Rig"
                except Exception as ex:
                    log("could not open the Rig tab:", ex)
            break
    import gpu
    log("DROP READY subject=%s backend=%s" % (subject, gpu.platform.backend_type_get()))
    return None


bpy.app.timers.register(setup, first_interval=1.0)
