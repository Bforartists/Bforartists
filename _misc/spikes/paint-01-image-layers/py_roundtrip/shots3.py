# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike: pictures of the interface round (windowed). Run with event simulation, see ui_common.py.
"""Writes pictures to D:/bfa_wt/paint-spike/tmp_ui/shots/: Image Editor header in View and Paint mode, the open Layer
menu, Image menu, layer popover, Paint Over popover (nothing sent, then after the toggle initialised the planes),
tool shelf tab Layer at 1 / 2 / 3 / 4 columns, the sidebar, the 3D View. The header of the 3D View in Texture Paint
and Grease Pencil Draw mode are written too, to compare placement and style."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui_common import *      # noqa: E402,F401,F403
from ui_common import spike
from bl_ui import bfa_image_layers_shelf as shelf      # noqa: E402

T = Test("shots3")


def top(ie):
    return ie.y + ie.height


def gen():
    win, ie, v3 = yield from setup_ui_window()
    build_scene()
    with ctx():
        bpy.ops.render.render()
    yield 0.5
    over(bpy.ops.bfa_paint.paint_over_render, source='COMBINED')
    flat = stack_min.all_stacks()[-1]
    sd = S["space"]
    sd.image = flat
    sd.mode = 'PAINT'
    a = np.zeros((270, 480, 4), np.float32)
    a[60:140, 60:200] = (1, 0.7, 0, 1)
    a[120:200, 260:420] = (0, 0.4, 1, 0.7)
    tl.paint_layer(flat, 1, a)
    yield 1.0
    hdr = (ie.x, top(ie) - 30, ie.x + ie.width, top(ie))
    shot("h_paint.png", box=hdr)
    sd.mode = 'VIEW'
    yield 0.6
    shot("h_view.png", box=hdr)
    sd.mode = 'PAINT'
    yield 0.6
    hy = top(ie) - 15
    # Layer menu: click its header entry
    yield from click(ie.x + 327, hy)
    yield 0.3
    shot("layer_menu.png", box=(ie.x, ie.y, ie.x + 700, top(ie)))
    yield from key('ESC')
    # Image menu
    yield from click(ie.x + 232, hy)
    yield 0.3
    shot("image_menu.png", box=(ie.x, ie.y, ie.x + 700, top(ie)))
    yield from key('ESC')
    # centre popover
    yield from click(ie.x + 703, hy)
    yield 0.3
    shot("layer_popover.png", box=(ie.x + 300, ie.y + 400, ie.x + 1100, top(ie)))
    yield from key('ESC')
    # Paint Over popover (arrow right of the toggle)
    yield from click(ie.x + 1185, hy)
    yield 0.3
    shot("paint_over_popover_empty.png", box=(ie.x + 700, ie.y + 400, ie.x + ie.width, top(ie)))
    yield from key('ESC')
    # toggle initialises the planes (the 3D View looks through the camera, so the planes are in frame)
    sd.mode = 'PAINT'
    v3.spaces.active.region_3d.view_perspective = 'CAMERA'
    yield 0.6
    shot("before_toggle_3d.png", area=v3)
    yield from click(ie.x + 1167, hy)
    yield 1.0
    shot("after_toggle_3d.png", area=v3)
    shot("after_toggle_header.png", box=hdr)
    print("planes after toggle:", [o.name for o in bpy.data.objects if o.get(spike.PLANE_PROP)])
    yield from click(ie.x + 1185, hy)
    yield 0.3
    shot("paint_over_popover_planes.png", box=(ie.x + 700, ie.y + 300, ie.x + ie.width, top(ie)))
    yield from key('ESC')
    # sidebar: Layers tab
    yield from click(ie.x + 1308, top(ie) - 200)
    yield 0.6
    shot("sidebar_layers.png", box=(ie.x + 1000, ie.y, ie.x + ie.width, top(ie)))
    # tool shelf tab Layer, then widths
    yield from click(ie.x + 11, top(ie) - 138)
    yield 0.6
    shot("shelf_layer_1col.png", box=(ie.x, ie.y, ie.x + 400, top(ie)))
    for target, name in ((140, "shelf_layer_2col.png"), (185, "shelf_layer_3col.png"), (300, "shelf_layer_4col.png")):
        tr = next(r for r in ie.regions if r.type == 'TOOLS')
        ex = ie.x + tr.width - 3
        ey = ie.y + ie.height // 2
        S["win"].event_simulate(type='MOUSEMOVE', value='NOTHING', x=ex, y=ey)
        yield 0.2
        S["win"].event_simulate(type='LEFTMOUSE', value='PRESS', x=ex, y=ey)
        yield 0.2
        for k in range(1, 7):
            S["win"].event_simulate(type='MOUSEMOVE', value='NOTHING', x=ex + (ie.x + target - ex) * k // 6, y=ey)
            yield 0.1
        S["win"].event_simulate(type='LEFTMOUSE', value='RELEASE', x=ie.x + target, y=ey)
        yield 0.8
        print("shelf width", next(r for r in ie.regions if r.type == 'TOOLS').width)
        shot(name, box=(ie.x, ie.y, ie.x + 500, top(ie)))
    # the 3D View header in Texture Paint and in Grease Pencil Draw mode, to compare with the Image Editor header
    sd.mode = 'PAINT'
    yield 0.3
    # make the 3D View wide for a fair comparison: the header is measured at its own width
    def v3ctx():
        return bpy.context.temp_override(window=win, area=v3, region=S["v3region"])
    with v3ctx():
        bpy.ops.object.select_all(action='DESELECT')
        ob = bpy.data.objects["BrightCube"]
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.mode_set(mode='TEXTURE_PAINT')
    yield 0.8
    shot("h3d_texture_paint.png", box=(v3.x, top(v3) - 30, v3.x + v3.width, top(v3)))
    with v3ctx():
        bpy.ops.object.mode_set(mode='OBJECT')
        bpy.ops.object.grease_pencil_add(type='EMPTY')
        bpy.ops.object.mode_set(mode='PAINT_GREASE_PENCIL')
    yield 0.8
    shot("h3d_gp_draw.png", box=(v3.x, top(v3) - 30, v3.x + v3.width, top(v3)))
    print("done")


run_gen(T, gen)
