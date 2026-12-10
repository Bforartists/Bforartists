# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike: pictures of the Layers panel (View and Paint mode, with the depth row), the tool shelf,
# the header popover and the 3D view with planes.
#   bforartists.exe --factory-startup --enable-event-simulate --python shots.py
# Layers panel pictures go to py_layers/pictures, the rest to py_roundtrip/pictures.
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gui_common import *      # noqa: E402,F401,F403

T = Test("shots")
HERE_ = os.path.dirname(os.path.abspath(__file__))
PIC_RT = os.path.join(HERE_, "pictures")
PIC_PL = os.path.join(os.path.dirname(HERE_), "py_layers", "pictures")
SHOT = os.path.join(TMP, "shots_window.png")


def shoot(area, region_type, path, whole=False):
    with bpy.context.temp_override(window=S["win"], area=area, region=next(r for r in area.regions if r.type == region_type)):
        bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)
        bpy.ops.screen.screenshot(filepath=SHOT)
    im = bpy.data.images.load(SHOT)
    arr = stack_min.get_pixels(im).copy()
    bpy.data.images.remove(im)
    if not whole:
        r = next(r for r in area.regions if r.type == region_type)
        arr = arr[r.y:r.y + r.height, r.x:r.x + r.width]
    out = bpy.data.images.new("shot", arr.shape[1], arr.shape[0], alpha=True)
    out.colorspace_settings.name = 'sRGB'
    out.pixels.foreach_set(np.ascontiguousarray(arr).reshape(-1))
    out.filepath_raw = path
    out.file_format = 'PNG'
    out.save()
    bpy.data.images.remove(out)
    T.log("picture", path, arr.shape[:2])


def gen():
    register_addons()
    win, ie, v3 = find_areas()
    yield 0.5
    s = build_scene()
    s.render.filter_size = 0.01
    with ctx():
        bpy.ops.render.render()
    yield 0.5
    over(bpy.ops.bfa_paint.paint_over_render, source='COMBINED')
    flat = stack_min.all_stacks()[-1]
    sp = S["space"]
    sp.image = flat
    sp.show_region_ui = True
    for name, col in (("Hills", (0.1, 0.5, 0.2, 1)), ("Sun", (1, 0.8, 0.1, 1))):
        px = np.zeros((270, 480, 4), np.float32)
        px[60:150, 40:200] = col
        tl.add_layer(flat, name, px)
    bpy.ops.image.bfa_layer_set(image=flat.name, index=3, blend=3, opacity=0.8)    # Multiply: shows the warning
    ie.tag_redraw()
    # the sidebar tab "Layers" is the first tab of the sidebar here; try to click the tab to be sure
    yield 1.0
    over(bpy.ops.bfa_paint.toggle_target, target='PLANES', image_name=flat.name)
    over(bpy.ops.bfa_paint.toggle_target, target='CAMERA', image_name=flat.name)
    yield 1.0
    bpy.ops.image.bfa_layer_set(image=flat.name, index=2, depth=3.0)
    bpy.ops.image.bfa_layer_set(image=flat.name, index=2, make_active=True)
    layers_addon.ops.sync(force=True)
    yield 1.0
    # the 3D area is the tall one: it shows the Image Editor for the pictures of its sidebar, tool shelf and popover
    v3.type = 'IMAGE_EDITOR'
    big = v3
    sb = big.spaces.active
    sb.image = flat
    sb.show_region_ui = True
    sb.show_region_toolbar = True
    try:
        sb.show_toolshelf_tabs = True
    except AttributeError:
        pass
    yield 1.0
    for mode, name in (('VIEW', "layers_panel_view_mode.png"), ('PAINT', "layers_panel_paint_mode.png")):
        sb.mode = mode
        yield 1.0
        # the sidebar tab can not be switched from Python and a simulated click collapsed the region: for the
        # picture the panel is put into the tab that is open in this mode (Image in View mode, Tool in Paint mode)
        panel = bpy.types.IMAGE_PT_bfapl_layers
        bpy.utils.unregister_class(panel)
        panel.bl_category = "Tool"
        bpy.utils.register_class(panel)
        yield 1.0
        with bpy.context.temp_override(window=win, area=big, region=next(r for r in big.regions if r.type == 'UI')):
            for _ in range(12):
                bpy.ops.view2d.scroll_down(deltay=400)         # the Layers panel is the last one of the tab
        yield 0.8
        shoot(big, 'UI', os.path.join(PIC_PL, name))
    sb.mode = 'PAINT'
    yield 0.5
    shoot(big, 'TOOLS', os.path.join(PIC_RT, "toolshelf_current.png"))
    with bpy.context.temp_override(window=win, area=big, region=next(r for r in big.regions if r.type == 'HEADER')):
        bpy.ops.wm.call_panel(name="IMAGE_EDITOR_PT_bfa_paint_over_popover", keep_open=True)
    yield 1.0
    shoot(big, 'WINDOW', os.path.join(PIC_RT, "header_popover_image_editor.png"), whole=True)
    v3.type = 'VIEW_3D'
    yield 0.5
    v3.spaces.active.region_3d.view_perspective = 'CAMERA'
    v3.spaces.active.shading.type = 'MATERIAL'
    yield 1.0
    shoot(v3, 'WINDOW', os.path.join(PIC_RT, "camera_planes_3d_view_camera.png"))
    shoot(v3, 'HEADER', os.path.join(PIC_RT, "header_3d_view.png"))


run_gen(T, gen)
