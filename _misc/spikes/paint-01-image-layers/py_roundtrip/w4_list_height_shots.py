# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Round 10, step 2 (windowed): screenshots of the sidebar Layers panel at UI scale 1.0 and 1.5, to see that the button column
# next to the layer list (new, delete, group, specials, up, down, duplicate, merge down, merge selected) is not clipped by the
# list height. Saves D:\bfa_wt\paint-spike\tmp_ui\shots\sel_list_scale10.png and sel_list_scale15.png and measures, on the
# screen, the bottom of the list and of the last button of the column (the lowest non-background row of the column).
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui_common import *      # noqa: E402,F401,F403

T = Test("w4_list_height_shots")


def gen():
    win, ie, v3 = yield from setup_ui_window()
    sd = S["space"]
    src = bpy.data.images.new("shot_src", 128, 128)
    sd.image = src
    with ctx():
        bpy.ops.image.bfa_make_layered(image=src.name)
        for _ in range(6):
            bpy.ops.image.bfa_layer_new(image=src.name)
    for i, l in enumerate(src.bfa_layers.layers):
        l.name = "Layer %d" % (i + 1)
    src.bfa_layers.layers[2].select = True
    src.bfa_layers.layers[4].select = True
    sd.mode = 'VIEW'
    sd.show_region_ui = True
    yield 0.5
    ui = next(r for r in ie.regions if r.type == 'UI')
    ui.active_panel_category = "Layers"
    for scale, name in ((1.0, "sel_list_scale10.png"), (1.5, "sel_list_scale15.png")):
        bpy.context.preferences.view.ui_scale = scale
        ie.tag_redraw()
        yield 1.0
        path, a = shot(name, box=(ui.x, ie.y, ie.x + ie.width, ie.y + ie.height))
        T.check("screenshot saved at UI scale %.1f: %s" % (scale, path), os.path.exists(path))
        T.log("region UI: x %d y %d w %d h %d, area y %d h %d" % (ui.x, ui.y, ui.width, ui.height, ie.y, ie.height))
    bpy.context.preferences.view.ui_scale = 1.0


run_gen(T, gen)
