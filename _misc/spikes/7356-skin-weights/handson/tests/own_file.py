# Weights Test (issue #7356): test of try.ps1 -File. "make": write a small stand-in for the artist's own file
# into tmp (headless). As the window driver: report what the tool sees in it, weigh once, take a picture, quit.
import os
import tempfile
import sys

import bpy

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.environ.get("SKIN_WORK") or os.path.join(tempfile.gettempdir(), "skin_weights_7356")
PATH = os.path.join(WORK, "own.blend")
os.makedirs(os.path.join(WORK, "shots"), exist_ok=True)

if bpy.app.background:
    sys.dont_write_bytecode = True
    sys.path.insert(0, HERE)
    import weights_test
    from weights_test import cases, ui
    bpy.ops.wm.read_factory_settings(use_empty=False)
    weights_test.register()
    arm, meshes = cases.build(bpy.context, "biped_light")
    arm.name, meshes[0].name = "My Rig", "My Body"
    weights_test.unregister()
    bpy.ops.wm.save_as_mainfile(filepath=PATH)
else:
    from weights_test import common as C

    def tick():
        context = bpy.context
        window = context.window_manager.windows[0]
        area = max((a for a in window.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)
        region = next(r for r in area.regions if r.type == 'WINDOW')
        ui_region = next(r for r in area.regions if r.type == 'UI')
        with context.temp_override(window=window, area=area, region=region):
            arm, meshes = C.target_arm(context), C.target_meshes(context)
            print("DRIVE file", os.path.basename(bpy.data.filepath), "tab", ui_region.active_panel_category,
                  "armature", arm and arm.name, "meshes", [o.name for o in meshes])
            context.scene.wtest_method = C.reference()["name"]
            print("DRIVE weigh", bpy.ops.wtest.weigh('EXEC_DEFAULT', True))
            bpy.ops.screen.screenshot(filepath=os.path.join(WORK, "shots", "11_own_file.png"))
        print("DRIVE END", flush=True)
        bpy.ops.wm.quit_blender()

    bpy.app.timers.register(tick, first_interval=4.0)
