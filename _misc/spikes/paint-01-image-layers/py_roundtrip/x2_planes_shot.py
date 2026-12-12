# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike test (round 2): a layer moved, scaled and rotated in the Image Editor shows in the 3D view (planes, camera background) without Apply.
"""Paint a real brush stroke in the Image Editor and watch the 3D View (camera view) change by itself:

  (a) the painting is the camera's background image          (b) the painting is Geometry Nodes camera planes
  (c) rendered viewport with the viewport compositor, painting sent to the compositor (effect, spliced nodes)

    bforartists.exe --factory-startup --enable-event-simulate --python r7_watch_3d.py

How it is measured: a draw handler on the 3D View counts its natural redraws; the window is captured (screenshot
of the window, cropped to the 3D area) every 0.1 s after the stroke / slider change until it differs from the
capture before. ``delay`` = time from the end of the operation to the first capture that differs (resolution is
the capture period plus the screenshot time). Nothing forces a redraw (no redraw_timer, no tag_redraw) unless
a line says "after a forced redraw".

(c) is exploratory: the verdict is printed as INFO, the checks only assert that the measurement ran.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gui_common import *      # noqa: E402,F401,F403
import gui_common as G         # noqa: E402

T = Test("x2_planes_shot")
PICS = r"D:\bfa_wt\paint-spike\tmp_xform2\shots"
os.makedirs(PICS, exist_ok=True)
SHOT = os.path.join(TMP, "r7_window.png")
redraws = {"v3": 0, "ie": 0}
MAX_DELAY = 2.0          # seconds: the loop must be visibly updated within this to count as "works by itself"


def count_v3():
    redraws["v3"] += 1


def capture(name=None, force=False):
    """Window screenshot cropped to the 3D area, float (h, w, 4) in display values."""
    area = S["v3"]
    if force:
        area.tag_redraw()
    with bpy.context.temp_override(window=S["win"], area=area, region=S["v3region"]):
        bpy.ops.screen.screenshot(filepath=SHOT)
    im = bpy.data.images.load(SHOT)
    try:
        arr = stack_min.get_pixels(im).copy()
    finally:
        bpy.data.images.remove(im)
    arr = arr[area.y:area.y + area.height, area.x:area.x + area.width]
    if name:
        out = bpy.data.images.new("r7shot", arr.shape[1], arr.shape[0], alpha=True)
        out.colorspace_settings.name = 'sRGB'
        out.pixels.foreach_set(np.ascontiguousarray(arr).reshape(-1))
        out.filepath_raw = os.path.join(PICS, name)
        out.file_format = 'PNG'
        out.save()
        bpy.data.images.remove(out)
    return arr


def changed(a, b, thresh=0.04):
    return int((np.abs(a[..., :3] - b[..., :3]).max(-1) > thresh).sum())


def watch(label, before, act, max_wait=5.0, min_pixels=300, tag=None):
    """Generator: run act(), then capture until the 3D view differs from `before`. Returns dict with the delay
    and the number of natural redraws. Use ``res = yield from watch(...)``."""
    r0 = redraws["v3"]
    act()
    t_end = time.time()
    first_redraw = None
    delay = None
    n = 0
    cap = None
    while time.time() - t_end < max_wait:
        yield 0.05
        if first_redraw is None and redraws["v3"] > r0:
            first_redraw = time.time() - t_end
        cap = capture()
        n = changed(cap, before)
        if n >= min_pixels:
            delay = time.time() - t_end
            break
    forced = None
    if delay is None:
        cap = capture(force=True)
        yield 0.3
        cap = capture(force=True)
        forced = changed(cap, before)
    if tag and cap is not None:
        capture(name=tag, force=False)
    return {"delay": delay, "redraws": redraws["v3"] - r0, "first_redraw": first_redraw, "pixels": n, "forced_pixels": forced,
            "after": cap}


def verdict(label, res, must_work=True):
    d = res["delay"]
    if d is not None:
        info = "%s: the 3D view changed by itself after %.2f s (%d px differ, first natural redraw after %s, %d redraws)" % (
            label, d, res["pixels"], ("%.2f s" % res["first_redraw"]) if res["first_redraw"] is not None else "never", res["redraws"])
    else:
        info = "%s: NO change within %.0f s (%d natural redraws); after a forced redraw %d px differ" % (
            label, 5.0, res["redraws"], res["forced_pixels"] or 0)
    T.log("INFO", info)
    if must_work:
        T.check(label + ": 3D view updates by itself within %.1f s" % MAX_DELAY, d is not None and d <= MAX_DELAY, info)


def setup_view(shading='MATERIAL'):
    sp = S["v3"].spaces.active
    sp.shading.type = shading
    sp.overlay.show_overlays = True
    for name in ("show_floor", "show_axis_x", "show_axis_y", "show_cursor", "show_text", "show_stats", "show_extras", "show_outline_selected"):
        if hasattr(sp.overlay, name):
            setattr(sp.overlay, name, False)
    sp.region_3d.view_perspective = 'CAMERA'
    sp.show_gizmo = False
    return sp


def setup_view(shading):
    sp = S["v3"].spaces.active
    sp.shading.type = shading
    sp.overlay.show_overlays = True
    for name in ("show_floor", "show_axis_x", "show_axis_y", "show_cursor", "show_text", "show_stats", "show_extras", "show_outline_selected"):
        if hasattr(sp.overlay, name):
            setattr(sp.overlay, name, False)
    sp.region_3d.view_perspective = 'CAMERA'
    sp.show_gizmo = False
    return sp


def gen():
    register_addons()
    win, ie, v3 = find_areas()
    bpy.types.SpaceView3D.draw_handler_add(count_v3, (), 'WINDOW', 'POST_PIXEL')
    yield 0.5
    s = build_scene()
    s.render.filter_size = 0.01
    with ctx():
        bpy.ops.render.render()
    yield 0.5
    over(bpy.ops.bfa_paint.paint_over_render, source='COMBINED')
    flat = stack_min.all_stacks()[-1]
    S["space"].image = flat
    yield 0.4
    w, h = flat.size
    patch = np.zeros((h, w, 4), np.float32)           # a recognisable asymmetric picture on the paint layer
    patch[h // 5:h // 2, w // 10:w // 3] = (1.0, 0.1, 0.1, 1.0)
    patch[h // 2:h // 2 + 40, w // 2:w // 2 + 90] = (0.1, 0.9, 0.1, 1.0)
    paint_row = stack_min.layer_count(flat) - 1
    layers_addon.stack.set_pixels(stack_min.layer(flat, paint_row)["image"], patch) if False else None
    from layer_test_util import set_pixels
    set_pixels(stack_min.layer(flat, paint_row)["image"], patch)
    stack_min.refresh(flat)
    sp = setup_view('MATERIAL')
    for target, label, tagname in (('PLANES', "planes", "planes"), ('CAMERA', "camera background", "camera")):
        over(bpy.ops.bfa_paint.toggle_target, target=target, image_name=flat.name)
        yield 1.5
        b0 = capture(name="x2_%s_before_move.png" % tagname, force=True)
        yield 0.3
        b0 = capture(force=True)

        def move():
            bpy.ops.image.bfa_layer_set(image=flat.name, index=paint_row, offset_x=70.0, offset_y=-30.0, scale=0.6, scale_y=1.1, rotation=0.5)
        res = yield from watch("%s: layer moved, scaled non-uniformly and rotated in the Image Editor (no Apply)" % label, b0, move,
                               tag="x2_%s_after_move.png" % tagname)
        verdict("%s: layer transform" % label, res)
        yield 0.8
        over(bpy.ops.image.bfa_layer_set, image=flat.name, index=paint_row, offset_x=0.0, offset_y=0.0, scale=1.0, scale_y=1.0, rotation=0.0)
        over(bpy.ops.bfa_paint.toggle_target, target=target, image_name=flat.name)
        yield 0.5


run_gen(T, gen)
