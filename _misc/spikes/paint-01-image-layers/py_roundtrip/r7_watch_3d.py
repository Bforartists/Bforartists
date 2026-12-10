# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike test: the loop "paint in 2D, watch the result in the 3D view", without pressing any button.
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

T = Test("r7_watch_3d")
PICS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pictures")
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
    setup_paint_brush(30)
    over(bpy.ops.bfa_paint.paint_over_render, source='COMBINED')
    flat = stack_min.all_stacks()[-1]
    S["space"].image = flat
    yield 0.4
    with ctx():
        bpy.ops.image.view_all(fit_view=True)
    stroke(0.25, (1.0, 0.1, 0.1))          # something on the painting from the start
    yield 0.8
    sp = setup_view('MATERIAL')
    paint_row = stack_min.layer_count(flat) - 1
    pl_ops = layers_addon.ops

    # ================================================================ (a) camera background
    over(bpy.ops.bfa_paint.toggle_target, target='CAMERA', image_name=flat.name)
    yield 1.0
    a0 = capture(name="watch_a_camera_before.png", force=True)
    yield 0.3
    a0 = capture(force=True)
    res = yield from watch("(a) camera background, brush stroke", a0, lambda: stroke(0.7, (0.1, 0.9, 0.1)), tag="watch_a_camera_after_stroke.png")
    verdict("(a) camera background, brush stroke", res)
    yield 1.0
    a1 = capture(force=True)
    yield 0.3

    def slider():
        pl_ops.sync(force=True)
        wm = bpy.context.window_manager
        row = next(i for i in wm.bfa_pl_items if i.stack_index == paint_row)
        row.opacity = 0.2          # what dragging the Layers panel slider does; the commit and the refresh are lazy
    res = yield from watch("(a) camera background, Opacity slider of the paint layer", a1, slider)
    verdict("(a) camera background, Opacity slider of the paint layer", res)
    yield 1.0
    over(bpy.ops.image.bfa_layer_set, image=flat.name, index=paint_row, opacity=1.0)
    over(bpy.ops.bfa_paint.toggle_target, target='CAMERA', image_name=flat.name)       # camera off

    # ================================================================ (b) Geometry Nodes planes
    over(bpy.ops.bfa_paint.toggle_target, target='PLANES', image_name=flat.name)
    yield 1.5
    b0 = capture(name="watch_b_planes_before.png", force=True)
    yield 0.3
    b0 = capture(force=True)
    res = yield from watch("(b) Geometry Nodes planes, brush stroke", b0, lambda: stroke(0.45, (0.2, 0.3, 1.0)), tag="watch_b_planes_after_stroke.png")
    verdict("(b) Geometry Nodes planes, brush stroke", res)
    yield 1.0
    b1 = capture(force=True)

    def slider_b():
        pl_ops.sync(force=True)
        wm = bpy.context.window_manager
        row = next(i for i in wm.bfa_pl_items if i.stack_index == paint_row)
        row.opacity = 0.2
    res = yield from watch("(b) Geometry Nodes planes, Opacity slider of the paint layer", b1, slider_b)
    verdict("(b) Geometry Nodes planes, Opacity slider of the paint layer", res)
    yield 1.0
    over(bpy.ops.image.bfa_layer_set, image=flat.name, index=paint_row, opacity=1.0)
    over(bpy.ops.bfa_paint.toggle_target, target='PLANES', image_name=flat.name)        # planes off
    yield 0.5

    # ================================================================ (c) rendered viewport with the compositor
    for t in ('CAMERA', 'PLANES', 'COMPOSITOR', 'DEPTH'):
        if ui.target_state(flat, s, t):
            over(bpy.ops.bfa_paint.toggle_target, target=t, image_name=flat.name)
    T.log("INFO", "before (c): camera %s, planes %s, compositor %s, depth %s" % tuple(ui.target_state(flat, s, t) for t in ('CAMERA', 'PLANES', 'COMPOSITOR', 'DEPTH')))
    ng = s.compositing_node_group
    T.log("INFO", "data before (c): backgrounds %d, show_background_images %s, plane objects %d, effects %s, compositor nodes %s, objects %s" % (
        len(s.camera.data.background_images), s.camera.data.show_background_images, len(spike.find_planes(flat.name)),
        [e.name for e in s.compositor_effects], [n.name for n in ng.nodes] if ng else None, [o.name for o in bpy.data.objects]))
    sp = setup_view('RENDERED')
    try:
        sp.shading.use_compositor = 'ALWAYS'
    except Exception as e:
        T.log("INFO", "use_compositor not settable: %s" % e)
    s.render.use_compositing = True
    yield 2.0
    c0 = capture(name="watch_c_compositor_before.png", force=True)
    yield 0.3
    c0 = capture(force=True)
    compositor_runs = []
    for method in ('EFFECT', 'SPLICE'):
        over(bpy.ops.bfa_paint.composite_over_render, image_name=flat.name, method=method)
        yield 2.0
        c1 = capture(name="watch_c_compositor_%s_sent.png" % method.lower(), force=True)
        yield 0.3
        c1 = capture(force=True)
        T.log("INFO", "(c) viewport compositor, method %s: painting sent, %d px differ from before (red stroke at y 0.25 expected)"
              % (method, changed(c1, c0)))
        res = yield from watch("(c) viewport compositor %s, brush stroke" % method, c1, lambda: stroke(0.6, (0.1, 0.9, 0.9)),
                               max_wait=4.0)
        verdict("(c) viewport compositor %s, brush stroke" % method, res, must_work=False)
        compositor_runs.append(res)
        over(bpy.ops.bfa_paint.composite_remove)
        yield 1.0
    # the compositor view is informational (must_work=False above): what is checked is that both methods were
    # measured, i.e. captures of the view exist before and after the stroke
    T.check("viewport compositor measurements ran for both methods", len(compositor_runs) == 2 and all(
        r["after"] is not None and r["pixels"] is not None for r in compositor_runs),
        "%d runs" % len(compositor_runs))


run_gen(T, gen)
