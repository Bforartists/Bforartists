# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Round 12, C2 (windowed): Pull Viewport against what the 3D View shows. The 3D View is in camera view, overlays and gizmos off.
# The render resolution is set to the pixel size of the camera frame in the region, so that the screenshot of the frame and the pulled
# layer have the SAME pixel size (no scaling). Per shading mode (Solid, Material Preview, Rendered): max and mean difference in 8-bit
# steps, share of pixels over 2 steps, and the same without the pixels at geometric edges (anti-aliasing differs).
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui_common import *      # noqa: E402,F401,F403
from bpy_extras import view3d_utils      # noqa: E402

T = Test("y1_viewport_vs_screenshot")


def frame_rect(scene, region, rv3d):
    cam = scene.camera
    pts = [view3d_utils.location_3d_to_region_2d(region, rv3d, cam.matrix_world @ v) for v in cam.data.view_frame(scene=scene)]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def sample_frame(pix_all, region, x0, y0, fw, fh, w, h):
    """Fix round 9 item 9: the camera frame of the 3D View is rarely a whole number of pixels (403.5 x 226.7 at the window size of 15 December, with
    a fractional offset), so a plain integer crop of the screenshot is shifted by up to half a pixel and is a fraction of a pixel too small, which is what
    failed this test for no fault of the pull. The pulled layer is the whole frame at w x h pixels; here the screenshot is sampled at exactly the places of
    the centres of those pixels (bilinear, frame coordinates scaled by fw / w), so the two pictures are compared point by point whatever the fractions
    are. For a frame of whole pixels at a whole offset (w == fw) the sample is the very pixel, nothing is blurred. Returns (h, w, 3)."""
    xs = region.x + x0 + (np.arange(w) + 0.5) * (fw / w) - 0.5
    ys = region.y + y0 + (np.arange(h) + 0.5) * (fh / h) - 0.5
    ix = np.clip(np.floor(xs).astype(int), 0, pix_all.shape[1] - 2)
    iy = np.clip(np.floor(ys).astype(int), 0, pix_all.shape[0] - 2)
    fx = np.clip(xs - ix, 0.0, 1.0)[None, :, None]
    fy = np.clip(ys - iy, 0.0, 1.0)[:, None, None]
    p = pix_all[..., :3]
    a00, a10 = p[np.ix_(iy, ix)], p[np.ix_(iy, ix + 1)]
    a01, a11 = p[np.ix_(iy + 1, ix)], p[np.ix_(iy + 1, ix + 1)]
    return (a00 * (1 - fx) + a10 * fx) * (1 - fy) + (a01 * (1 - fx) + a11 * fx) * fy


def layer_rgb(flat):
    ref = [i for i, v in stack_min.leaf_views(flat) if v["reference"]][-1]
    img = stack_min.layer(flat, ref)["image"]
    a = stack_min.get_pixels(img)
    if img.is_float:
        a = srgb_encode(a[..., :3])
    return a[..., :3].copy()


def srgb_encode(v):
    v = np.clip(v, 0, 1)
    return np.where(v <= 0.0031308, 12.92 * v, 1.055 * np.power(v, 1 / 2.4) - 0.055)


def dilate(m, n):
    out = m.copy()
    for _ in range(n):
        o = out.copy()
        o[1:] |= out[:-1]
        o[:-1] |= out[1:]
        o[:, 1:] |= out[:, :-1]
        o[:, :-1] |= out[:, 1:]
        out = o
    return out


def gen():
    win, ie, v3 = yield from setup_ui_window()
    scene = build_scene()
    sd = S["space"]
    sp3 = v3.spaces.active
    sp3.overlay.show_overlays = False
    sp3.show_gizmo = False
    sp3.region_3d.view_perspective = 'CAMERA'
    region3 = S["v3region"]
    yield 1.0
    rv3d = sp3.region_3d
    x0, y0, x1, y1 = frame_rect(scene, region3, rv3d)
    w, h = int(round(x1 - x0)), int(round(y1 - y0))
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = w, h, 100
    yield 0.5
    x0, y0, x1, y1 = frame_rect(scene, region3, rv3d)
    T.log("INFO camera frame in the region: %.2f,%.2f .. %.2f,%.2f = %.2f x %.2f px; render %d x %d" % (x0, y0, x1, y1, x1 - x0, y1 - y0, w, h))
    modes = [("SOLID", "Solid"), ("MATERIAL", "Material Preview"), ("RENDERED", "Rendered")]
    for shading, label in modes:
        for variant in ("gradient", "flat"):
            if shading == "RENDERED" and variant == "flat":
                continue       # Rendered shows the scene world, no theme background
            sp3.shading.type = shading
            sp3.shading.background_type = 'THEME' if variant == "gradient" else 'VIEWPORT'
            if variant == "flat":
                sp3.shading.background_color = (0.35, 0.35, 0.35)
            if shading == "MATERIAL":
                # Material Preview shows the theme gradient unless the HDRI is made the background (same picture whatever the region size)
                sp3.shading.studiolight_background_alpha = 1.0 if variant == "flat" else 0.0
                sp3.shading.studiolight_background_blur = 0.0
            yield 3.0 if shading != "SOLID" else 1.0
            sd.image = None
            with ctx():
                r = bpy.ops.bfa_paint.paint_over_viewport()
            yield 0.8
            flat = sd.image
            tag = ("%s, %s background" % (label, "theme gradient" if variant == "gradient" else ("HDRI" if shading == "MATERIAL" else "flat viewport colour"))
                   if shading != "RENDERED" else label)
            if 'FINISHED' not in r or flat is None:
                T.check("%s: Pull Viewport finished" % tag, False, str(r))
                continue
            lay = layer_rgb(flat)
            yield 1.5
            pix_all = window_pixels(v3)
            rx = int(round(region3.x + x0))
            ry = int(round(region3.y + y0))
            crop = sample_frame(pix_all, region3, x0, y0, x1 - x0, y1 - y0, lay.shape[1], lay.shape[0])
            nm = "y1_%s_%s" % (shading.lower(), variant)
            shot(nm + "_screenshot_crop.png", box=(rx, ry, rx + lay.shape[1], ry + lay.shape[0]))
            save_png(np.concatenate([lay, np.ones(lay.shape[:2] + (1,), np.float32)], -1), nm + "_pulled.png")
            T.check("%s: the sampled frame has the pulled layer's size" % tag, crop.shape == lay.shape, "%s vs %s" % (crop.shape, lay.shape))
            d = np.abs(crop - lay) * 255.0
            gx = np.abs(np.diff(lay, axis=1, prepend=lay[:, :1])).max(axis=2)
            gy = np.abs(np.diff(lay, axis=0, prepend=lay[:1])).max(axis=2)
            edge = dilate((np.maximum(gx, gy) * 255.0) > 12.0, 2)
            dm = d.max(axis=2)
            inner = dm[~edge]
            T.log("INFO %s: %dx%d px, ALL: max %.1f mean %.3f over2 %.2f%% | NOT AT EDGES (%.1f%% of px): max %.1f mean %.3f over2 %.2f%% | AT EDGES: max %.1f mean %.3f" % (
                tag, lay.shape[1], lay.shape[0], dm.max(), d.mean(), 100.0 * (dm > 2).mean(), 100.0 * (~edge).mean(), inner.max(), inner.mean(),
                100.0 * (inner > 2).mean(), dm[edge].max() if edge.any() else -1, dm[edge].mean() if edge.any() else -1))
            if variant == "gradient":
                # the theme gradient is drawn over the WHOLE region of the 3D View, the pull renders only the camera frame: it is the
                # same gradient squeezed into the frame. Not a pixel error of the pull; reported, not asserted.
                continue
            # 8-bit steps: the mean and the share over 2 steps are asserted; the largest value is a handful of pixels at soft edges inside
            # the objects (the edge mask only knows gradients above 12 steps) and at edges, where the anti-aliasing of the viewport and of the
            # offscreen render differ (reported).
            # A frame of whole pixels at a whole offset is compared pixel for pixel (0.2 percent over 2 steps, measured 0.02 - 0.10 on 12 December); a
            # fractional frame is sampled bilinearly between screenshot pixels (see sample_frame), which softens soft edges inside the objects: measured
            # 0.50 and 0.68 percent over 2 steps there (mean 0.71 and 0.36 steps), so 1 percent.
            whole = abs(x1 - x0 - w) < 0.01 and abs(y1 - y0 - h) < 0.01 and abs(region3.x + x0 - round(region3.x + x0)) < 0.01 and abs(region3.y + y0 - round(region3.y + y0)) < 0.01
            share_max = 0.002 if whole else 0.01
            T.check("%s: pulled layer == screenshot of the 3D View: mean %.3f steps (<= 1), %.3f%% of the pixels not at edges over 2 steps (<= %.1f%%, %s frame), max %.1f"
                    % (tag, inner.mean(), 100.0 * (inner > 2).mean(), 100.0 * share_max, "whole pixel" if whole else "fractional", inner.max()), inner.mean() <= 1.0 and (inner > 2).mean() <= share_max,
                    "at edges max %.1f mean %.3f (anti-aliasing differs)" % (dm[edge].max(), dm[edge].mean()))


run_gen(T, gen)
