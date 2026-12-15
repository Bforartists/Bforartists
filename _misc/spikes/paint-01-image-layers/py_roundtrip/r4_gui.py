# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Windowed run: tool shelf at wide / 1 / 2 / 3 columns, header popovers, camera planes in the 3D view.
# Run: bforartists --factory-startup --python r4_gui.py     (quits by itself; screenshots go to pictures/)
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcommon import *      # noqa: E402,F401,F403
from bfa_paint_roundtrip_spike import ui       # noqa: E402
from bl_ui import bfa_image_layers_shelf as shelf      # noqa: E402

PICS = os.path.join(HERE, "pictures")
LOG = os.path.join(TMP, "r4.log")
open(LOG, "w").close()


def log(*a):
    line = " ".join(str(x) for x in a)
    print(line, flush=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def result(label, ok, extra=""):
    log("%s %s %s" % ("PASS" if ok else "FAIL", label, extra))
    if not ok:
        FAILS.append(label)


def area_of(win, kind):
    return next((a for a in win.screen.areas if a.type == kind), None)


def region_of(area, kind='WINDOW'):
    return next(r for r in area.regions if r.type == kind)


def shot(win, area, name, whole_window=False):
    """Screenshot of the window, cropped to the area (screenshot_area gave empty images here)."""
    region = region_of(area)
    with bpy.context.temp_override(window=win, area=area, region=region):
        bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)
        tmp = os.path.join(TMP, "r4_window.png")
        bpy.ops.screen.screenshot(filepath=tmp)
    im = bpy.data.images.load(tmp)
    w, h = im.size
    arr = stack_min.get_pixels(im).copy()
    bpy.data.images.remove(im)
    if not whole_window:
        arr = arr[area.y:area.y + area.height, area.x:area.x + area.width]
    out = bpy.data.images.new("shot", arr.shape[1], arr.shape[0], alpha=True)
    out.colorspace_settings.name = 'sRGB'
    out.pixels.foreach_set(arr.reshape(-1))
    out.filepath_raw = os.path.join(PICS, name)
    out.file_format = 'PNG'
    out.save()
    bpy.data.images.remove(out)
    log("picture", os.path.join(PICS, name), arr.shape[:2])


def steps():
    win = bpy.context.window_manager.windows[0]
    bpy.ops.wm.read_factory_settings(use_empty=False)
    spike.register()
    win = bpy.context.window_manager.windows[0]
    # a workspace with an Image Editor and a 3D View
    for ws in bpy.data.workspaces:
        kinds = {a.type for a in ws.screens[0].areas}
        if 'IMAGE_EDITOR' in kinds and 'VIEW_3D' in kinds:
            win.workspace = ws
            break
    yield 1.0
    win = bpy.context.window_manager.windows[0]
    log("workspace", win.workspace.name, [a.type for a in win.screen.areas])
    v3 = area_of(win, 'VIEW_3D')
    big = area_of(win, 'NODE_EDITOR')          # the largest area of this workspace becomes a big Image Editor
    big.type = 'IMAGE_EDITOR'
    ie = big
    tr = region_of(ie, 'TOOLS')
    log("TOOLS region attrs", [n for n in dir(tr) if 'categ' in n or 'panel' in n], "area size", ie.width, ie.height)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    with bpy.context.temp_override(window=win, area=v3, region=region_of(v3)):
        s = make_scene()
    s.render.filter_size = 0.01
    bpy.ops.render.render()
    sd = ie.spaces.active
    sd.show_toolshelf_tabs = True
    sd.show_region_toolbar = True
    sd.show_region_ui = True
    try:
        tr.active_panel_category = "Layer"
    except Exception as e:
        log("active_panel_category not settable:", e)
    with bpy.context.temp_override(window=win, area=ie, region=region_of(ie)):
        bpy.ops.bfa_paint.paint_over_render()
    flat = [i for i in bpy.data.images if stack_min.is_stack(i)][0]
    result("Paint Over Render from the tool shelf context shows the painting in paint mode",
           sd.image == flat and sd.ui_mode == 'PAINT', "image %s, ui_mode %s" % (sd.image.name if sd.image else None, sd.ui_mode))
    for n in ('TOOLS', 'UI', 'HEADER'):
        r = next((r for r in ie.regions if r.type == n), None)
        log("region", n, r.width if r else None)
    yield 1.0
    # select the Paint Over tab by a simulated click on the tab strip (the active tab can not be set from Python)
    log("event_simulate available:", hasattr(win, "event_simulate"))
    tx, ty = ie.x + 11, ie.y + ie.height - 150
    for kind in ('PRESS', 'RELEASE'):
        win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=tx, y=ty)
        win.event_simulate(type='LEFTMOUSE', value=kind, x=tx, y=ty)
    yield 0.8
    shot(win, ie, "toolshelf_wide_start.png")
    yield 0.5
    # paint something and send everywhere
    P = stack_min.layer(flat, 1)["image"]
    a = np.zeros((270, 480, 4), np.float32)
    a[60:140, 60:200] = (1, 0.7, 0, 1)
    a[120:200, 260:420] = (0, 0.4, 1, 0.7)
    tl.paint_layer(flat, 1, a)
    with bpy.context.temp_override(window=win, area=ie, region=region_of(ie)):
        bpy.ops.bfa_paint.show_in_camera(image_name=flat.name)
        bpy.ops.bfa_paint.composite_over_render(image_name=flat.name, by_depth=False)
        bpy.ops.bfa_paint.layers_to_camera_planes(image_name=flat.name, near=1.5, far=5.5, bias=0.0, method='NODES')
    yield 1.0
    shot(win, ie, "toolshelf_1col_sent_real_width.png")
    # drag the shelf's right edge to get 2, 3 and 4 (wide) columns at their real widths
    for target, name in ((140, "toolshelf_2col.png"), (185, "toolshelf_3col.png"), (300, "toolshelf_wide_sent.png")):
        tr = region_of(ie, 'TOOLS')
        ex = ie.x + tr.width - 3
        ey = ie.y + ie.height // 2
        win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=ex, y=ey)
        yield 0.2
        win.event_simulate(type='LEFTMOUSE', value='PRESS', x=ex, y=ey)
        yield 0.2
        for k in range(1, 7):
            win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=ex + (ie.x + target - ex) * k // 6, y=ey)
            yield 0.1
        win.event_simulate(type='LEFTMOUSE', value='RELEASE', x=ie.x + target, y=ey)
        yield 0.8
        log("shelf width after drag to", target, "->", region_of(ie, 'TOOLS').width)
        shot(win, ie, name)
    shelf.FORCE_COLUMNS = None
    # popover in the Image Editor header
    ie.tag_redraw()
    yield 0.5
    with bpy.context.temp_override(window=win, area=ie, region=region_of(ie, 'HEADER')):
        bpy.ops.wm.call_panel(name="IMAGE_EDITOR_PT_bfa_paint_over_popover", keep_open=True)
    yield 1.0
    shot(win, ie, "header_popover_image_editor.png", whole_window=True)
    yield 0.3
    # 3D view: planes seen from the side and through the camera, with the planes drawn
    sp = v3.spaces.active
    sp.shading.type = 'MATERIAL'
    r3 = sp.region_3d
    s.render.film_transparent = False
    r3.view_perspective = 'PERSP'
    from mathutils import Matrix, Vector
    from mathutils import Euler
    r3.view_location = (0, -3.5, 0.5)
    r3.view_rotation = Euler((1.15, 0, 0.75)).to_quaternion()
    r3.view_distance = 9
    yield 1.0
    shot(win, v3, "camera_planes_3d_view_side.png")
    r3.view_perspective = 'CAMERA'
    yield 1.0
    shot(win, v3, "camera_planes_3d_view_camera.png")
    shot(win, v3, "header_3d_view.png")
    # live: the lens changes, the planes follow
    s.camera.data.lens = 24
    yield 1.0
    shot(win, v3, "camera_planes_3d_view_camera_lens24.png")
    result("lens change keeps planes on the frame", corner_dev(flat, s)[0] < 1e-4)
    # ---- 3D view header button: camera view -> a new layer on the painting the Image Editor shows
    n0 = len(stack_min.all_stacks())
    shown0 = sd.image
    nl0 = stack_min.layer_count(shown0)
    with bpy.context.temp_override(window=win, area=v3, region=region_of(v3)):
        r = bpy.ops.bfa_paint.paint_over_here()
    result("3D View header Paint Over: the camera view is added as a layer to the painting shown in the Image Editor (paint mode)",
           len(stack_min.all_stacks()) == n0 and sd.image == shown0 and sd.ui_mode == 'PAINT' and stack_min.layer_count(shown0) == nl0 + 2,
           "%s, stacks %d -> %d, layers %d -> %d" % (r, n0, len(stack_min.all_stacks()), nl0, stack_min.layer_count(shown0)))
    yield 0.5
    # ---- no Compositor header entry any more: the composite comes in through the tool shelf button
    before = set(i.name for i in stack_min.all_stacks())
    shown = sd.image
    n_layers = stack_min.layer_count(shown)
    with bpy.context.temp_override(window=win, area=ie, region=region_of(ie)):
        r = bpy.ops.bfa_paint.paint_over_render(source='COMPOSITE')
    new = [i for i in stack_min.all_stacks() if i.name not in before]
    result("tool shelf Pull Composite: a new reference layer and an empty Paint layer are added to the open painting (no new image)",
           len(new) == 0 and sd.image == shown and stack_min.layer_count(shown) == n_layers + 2, str(r))
    result("no Compositor header entry, no 3D View popover, no depth sidebar panel",
           not hasattr(bpy.types, "NODE_EDITOR_PT_bfa_paint_over_popover") and not hasattr(bpy.types, "VIEW_3D_PT_bfa_paint_over_popover")
           and not hasattr(bpy.types, "IMAGE_PT_bfa_paint_over_depth"))
    # the watch-3D loop (camera background, planes, viewport compositor) is r7_watch_3d.py, undo and redo r6_undo_buttons.py
    shelf.FORCE_COLUMNS = None
    log("done")
    finish("r4")


gen = None


def tick():
    global gen
    try:
        if gen is None:
            gen = steps()
        return next(gen)
    except StopIteration:
        bpy.ops.wm.quit_blender()
        return None
    except Exception:
        log("FAIL exception", traceback.format_exc())
        bpy.ops.wm.quit_blender()
        return None


bpy.app.timers.register(tick, first_interval=2.0, persistent=True)
