# Weights Test (issue #7356): run by try.ps1 at start-up. Registers the package, opens a test character
# and shows the sidebar tab. Must never: save a file or preferences.
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy

# The bundled asset library add-on copies about 540 MB of assets into a fresh settings folder. This
# tool needs none of them, so its delayed copy is cancelled for this session.
library = sys.modules.get("bfa_default_library")
if library is not None:
    while bpy.app.timers.is_registered(library.delayed_setup):
        bpy.app.timers.unregister(library.delayed_setup)

import weights_test

weights_test.register()
prefs = bpy.context.preferences
prefs.view.show_splash = False
prefs.use_preferences_save = False


def show():
    """Needs a window, so it runs from a timer once the interface is up."""
    from weights_test import cases, common, ui
    window = bpy.context.window_manager.windows[0]
    own_file = os.environ.get("WTEST_FILE")
    areas = [a for a in window.screen.areas if a.type == 'VIEW_3D']
    if not areas:
        print("Weights Test: no 3D View in this file's layout; open one and press N")
        return None
    area = max(areas, key=lambda a: a.width * a.height)
    region = next(r for r in area.regions if r.type == 'WINDOW')
    area.spaces.active.show_region_ui = True
    with bpy.context.temp_override(window=window, area=area, region=region):
        ui.fill_ticks(bpy.context.scene)
        if not own_file:
            bpy.data.batch_remove(list(bpy.data.objects))          # the start-up cube, camera and light
            bpy.context.scene.wtest_method = "Volume: Controls"
            cases.build(bpy.context, os.environ.get("WTEST_CASE") or "biped_light")
            cases.frame(bpy.context)
    area.tag_redraw()
    bpy.app.timers.register(tab, first_interval=0.3)
    return None


def tab():
    """The tab can only be chosen after the sidebar has been drawn once."""
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type != 'VIEW_3D':
                continue
            for region in area.regions:
                if region.type == 'UI':
                    try:
                        region.active_panel_category = "Weights Test"
                    except (AttributeError, TypeError) as error:
                        print("Weights Test: click the tab yourself (%s)" % error)
                    region.tag_redraw()
    drive = os.environ.get("WTEST_DRIVE")
    if drive:                                                       # the window test
        import runpy
        runpy.run_path(drive, run_name="__drive__")
    return None


bpy.app.timers.register(show, first_interval=0.5)
