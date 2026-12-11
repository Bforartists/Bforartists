# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Pictures of the native Layers panel (compare with pictures/grease_pencil_layers_panel.png, made by screenshot_gp.py):
# a layered painting with one group, the sidebar in Paint and in View mode, and the header popover.
#   bforartists.exe --factory-startup --enable-event-simulate --window-geometry 0 0 1600 900 --python screenshot_layers.py
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, "pictures")
os.makedirs(OUT, exist_ok=True)
import bfa_paint_layers_spike as addon          # noqa: E402

TMP = os.environ.get("BFA_SHOT_TMP", r"D:\bfa_wt\paint-spike\tmp_native")
os.makedirs(TMP, exist_ok=True)
SHOT = os.path.join(TMP, "layers_window.png")
win = bpy.context.window_manager.windows[0]
area = next(a for a in win.screen.areas if a.type == 'VIEW_3D')
S = {}


def build():
    addon.register()
    flat = bpy.data.images.new("Matte", 480, 270, alpha=True)
    bpy.ops.image.bfa_make_layered(image="Matte")
    bpy.ops.image.bfa_layer_set(image="Matte", index=0, name="Sky")
    for n in ("Sun", "Hills", "Trees", "Paint"):
        bpy.ops.image.bfa_layer_new(image="Matte")
        bpy.ops.image.bfa_layer_set(image="Matte", index=int(bpy.data.images["Matte"]["bfa_paint"]["active"]), name=n)
    bpy.ops.image.bfa_layer_set(image="Matte", index=3, make_active=True)       # Hills
    bpy.ops.image.bfa_layer_group_new(image="Matte")                              # index 4, Trees at 3? see below
    names = [l.name for l in bpy.data.images["Matte"].bfa_layers.layers]
    print("SHOT: stack", names)
    gi = next(i for i, l in enumerate(bpy.data.images["Matte"].bfa_layers.layers) if l.is_group)
    bpy.ops.image.bfa_layer_set(image="Matte", index=gi, name="Landscape")
    hills = names.index("Hills")
    bpy.ops.image.bfa_layer_move_to(image="Matte", index=hills, target=gi, location='INTO')
    trees = [l.name for l in bpy.data.images["Matte"].bfa_layers.layers].index("Trees")
    gi = next(i for i, l in enumerate(bpy.data.images["Matte"].bfa_layers.layers) if l.is_group)
    bpy.ops.image.bfa_layer_move_to(image="Matte", index=trees, target=gi, location='INTO')
    paint = [l.name for l in bpy.data.images["Matte"].bfa_layers.layers].index("Paint")
    bpy.ops.image.bfa_layer_set(image="Matte", index=paint, make_active=True)
    bpy.ops.image.bfa_layer_set(image="Matte", index=paint, blend=3, opacity=0.8)
    print("SHOT: stack now", [(l.name, l.level, l.is_group) for l in bpy.data.images["Matte"].bfa_layers.layers])
    area.type = 'IMAGE_EDITOR'
    sp = area.spaces.active
    sp.image = bpy.data.images["Matte"]
    sp.show_region_ui = True
    sp.mode = 'PAINT'
    S["sp"] = sp
    # the sidebar tab cannot be switched from Python: the panel goes into the tab that is open in this mode
    panel = bpy.types.IMAGE_PT_bfapl_layers
    bpy.utils.unregister_class(panel)
    panel.bl_category = "Tool"
    bpy.utils.register_class(panel)


def shoot(region_type, name, whole=False):
    r = next(r for r in area.regions if r.type == region_type)
    with bpy.context.temp_override(window=win, area=area, region=r):
        bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)
        bpy.ops.screen.screenshot(filepath=SHOT)
    im = bpy.data.images.load(SHOT)
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(im.size[1], im.size[0], 4)
    if not whole:
        a = a[r.y:r.y + r.height, r.x:r.x + r.width]
    bpy.data.images.remove(im)
    out = bpy.data.images.new("shot_" + name, a.shape[1], a.shape[0], alpha=True)
    out.colorspace_settings.name = 'sRGB'
    out.pixels.foreach_set(np.ascontiguousarray(a).ravel())
    out.filepath_raw = os.path.join(OUT, name)
    out.file_format = 'PNG'
    out.save()
    print("SHOT: wrote", out.filepath_raw)


def scroll():
    r = next(r for r in area.regions if r.type == 'UI')
    with bpy.context.temp_override(window=win, area=area, region=r):
        for _ in range(12):
            bpy.ops.view2d.scroll_down(deltay=400)


def popover():
    r = next(r for r in area.regions if r.type == 'HEADER')
    with bpy.context.temp_override(window=win, area=area, region=r):
        bpy.ops.wm.call_panel(name="IMAGE_PT_bfapl_layers_popover", keep_open=True)


def maximize():
    global area
    with bpy.context.temp_override(window=win, area=area, region=next(r for r in area.regions if r.type == 'WINDOW')):
        bpy.ops.screen.screen_full_area()
    area = next(a for a in win.screen.areas if a.type == 'IMAGE_EDITOR')


def view_mode():
    S["sp"].mode = 'VIEW'


STEPS = [
    (lambda: win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=700, y=60), 0.5),
    (lambda: win.event_simulate(type='ESC', value='PRESS'), 0.2),
    (lambda: win.event_simulate(type='ESC', value='RELEASE'), 0.8),
    (build, 2.0),
    (scroll, 1.0),
    (lambda: shoot('UI', "layers_panel_native_paint_mode.png"), 0.5),
    (view_mode, 1.0),
    (scroll, 1.0),
    (lambda: shoot('UI', "layers_panel_native_view_mode.png"), 0.5),
    (maximize, 1.5),
    (lambda: shoot('HEADER', "layers_header_button_native.png"), 0.5),
    (popover, 1.0),
    (lambda: shoot('WINDOW', "layers_header_popover_native.png", whole=True), 0.5),
    (lambda: bpy.ops.wm.quit_blender(), 1.0),
]
st = {"i": 0}


def tick():
    if st["i"] >= len(STEPS):
        return None
    fn, wait = STEPS[st["i"]]
    st["i"] += 1
    try:
        fn()
    except Exception as e:
        import traceback
        print("SHOT: step", st["i"], "failed:", traceback.format_exc())
    return wait


bpy.app.timers.register(tick, first_interval=1.0)
