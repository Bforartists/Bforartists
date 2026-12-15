# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike: pictures and pixel measurements of the reworked Paint Over UI (windowed).
"""Pictures into pictures/: header with the overlay-area button and the open popover (layered image, image without layers),
the Paint Over menu, the tool shelf, planes Flat vs Lit. Then the popover measurements: the built-in Image Editor
overlay popover, the Grease Pencil overlay popover (3D View) and the Paint Over popover are drawn at the same UI
scale; each is found by differencing two screenshots (with / without), the popover background is the most common
colour inside its box, "ink" is everything else. Printed per popover: box width / height, left margin of the first
ink, row pitch (distance of text lines), label column (left edge of the second ink block in rows that have a
property split).

    bforartists.exe --factory-startup --enable-event-simulate --python shots2.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gui_common import *      # noqa: E402,F401,F403

T = Test("shots2")
PIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pictures")
WIN = os.path.join(TMP, "shots2_window.png")


def grab(area=None):
    with bpy.context.temp_override(window=S["win"], area=area or S["area"], region=next(r for r in (area or S["area"]).regions if r.type == 'WINDOW')):
        bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)
        bpy.ops.screen.screenshot(filepath=WIN)
    im = bpy.data.images.load(WIN)
    a = stack_min.get_pixels(im).copy()
    bpy.data.images.remove(im)
    return a


def save(arr, name):
    out = bpy.data.images.new("shot", arr.shape[1], arr.shape[0], alpha=True)
    out.colorspace_settings.name = 'sRGB'
    out.pixels.foreach_set(np.ascontiguousarray(arr, np.float32).reshape(-1))
    out.filepath_raw = os.path.join(PIC, name)
    out.file_format = 'PNG'
    out.save()
    bpy.data.images.remove(out)
    T.log("picture", os.path.join(PIC, name), arr.shape[:2])


def crop(a, box, pad=6):
    x0, y0, x1, y1 = box
    return a[max(y0 - pad, 0):y1 + pad, max(x0 - pad, 0):x1 + pad]


def diff_box(a, b):
    d = np.abs(a[..., :3] - b[..., :3]).max(axis=2) > 0.02
    ys, xs = np.where(d)
    if not len(xs):
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def measure(a, box):
    """Numbers of a popover in screenshot ``a`` (origin bottom left) inside ``box`` (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = box
    p = a[y0:y1, x0:x1, :3]
    flat = (p * 255).round().astype(np.int32).reshape(-1, 3)
    vals, counts = np.unique(flat, axis=0, return_counts=True)
    bg = vals[counts.argmax()]
    ink = (np.abs((p * 255).round() - bg).max(axis=2) > 24)
    ink[:, :2] = False
    ink[:, -2:] = False
    ink[:2] = False
    ink[-2:] = False
    cols = np.where(ink.any(axis=0))[0]
    rows_any = ink.any(axis=1)[::-1]          # top to bottom
    runs, start = [], None
    for i, v in enumerate(rows_any):
        if v and start is None:
            start = i
        if not v and start is not None:
            runs.append((start, i))
            start = None
    if start is not None:
        runs.append((start, len(rows_any)))
    centres = [(r0 + r1) / 2.0 for r0, r1 in runs]
    pitch = np.diff(centres)
    out = {"box_w": x1 - x0, "box_h": y1 - y0, "left_margin": int(cols.min()) if len(cols) else None,
           "right_margin": int(p.shape[1] - 1 - cols.max()) if len(cols) else None, "text_rows": len(runs),
           "row_pitch_median": float(np.median(pitch)) if len(pitch) else None,
           "row_pitch_min": float(pitch.min()) if len(pitch) else None}
    # label column: for each ink row run, left edges of ink blocks separated by > 12 px gaps
    seconds = []
    for r0, r1 in runs:
        c = np.where(ink[r0:r1].any(axis=0))[0]
        if len(c) < 2:
            continue
        gaps = np.where(np.diff(c) > 12)[0]
        if len(gaps):
            seconds.append(int(c[gaps[0] + 1]))
    out["second_block_x_median"] = float(np.median(seconds)) if seconds else None
    return out


def popover_measure(header_area, panel, label, ctx_area=None):
    base = grab()
    with bpy.context.temp_override(window=S["win"], area=header_area, region=next(r for r in header_area.regions if r.type == 'HEADER')):
        bpy.ops.wm.call_panel(name=panel, keep_open=True)
    return base


def park():
    """Mouse into a dead corner of the window so no tooltip or hover highlight ends up in a difference picture."""
    S["win"].event_simulate(type='MOUSEMOVE', value='NOTHING', x=2, y=2)


def gen():
    register_addons()
    win, ie, v3 = find_areas()
    # the big 3D area becomes a wide Image Editor for the header / menu / popover pictures (the other one is only
    # a few hundred pixels wide and collapses the header menus); it turns back into the 3D View before the Grease
    # Pencil popover
    ie = v3
    ie.type = 'IMAGE_EDITOR'
    S["area"], S["space"] = ie, ie.spaces.active
    ie.spaces.active.mode = 'PAINT'
    for a in win.screen.areas:
        if a.type in {'IMAGE_EDITOR', 'OUTLINER', 'PROPERTIES', 'TIMELINE'} and a != ie:
            a.type = 'VIEW_3D'
    v3 = next(a for a in win.screen.areas if a.type == 'VIEW_3D')
    S["v3"], S["v3region"] = v3, next(r for r in v3.regions if r.type == 'WINDOW')
    S["region"] = next(r for r in ie.regions if r.type == 'WINDOW')
    yield 0.5
    s = build_scene()
    s.render.filter_size = 0.01
    sd = S["space"]
    with ctx():
        bpy.ops.render.render()
    yield 0.5
    over(bpy.ops.bfa_paint.paint_over_render, source='COMBINED')
    flat = stack_min.all_stacks()[-1]
    sd.image = flat
    a = np.zeros((270, 480, 4), np.float32)
    a[60:150, 40:200] = (0.1, 0.5, 0.2, 1)
    tl.paint_layer(flat, 1, a)
    sd.show_region_toolbar = True
    sd.show_region_ui = True
    try:
        sd.show_toolshelf_tabs = True
    except AttributeError:
        pass
    # the big area is the Image Editor; the pictures are cropped to the popover / menu boxes
    ie.tag_redraw()
    yield 1.0
    # --- header (right part) with nothing sent
    base = grab()
    hdr = next(r for r in ie.regions if r.type == 'HEADER')
    save(base[hdr.y:hdr.y + hdr.height, ie.x:ie.x + ie.width], "header_image_editor_rework.png")
    # --- Paint Over menu
    with bpy.context.temp_override(window=win, area=ie, region=hdr):
        bpy.ops.wm.call_menu(name="IMAGE_MT_bfa_paint_over")
    yield 0.8
    shot = grab()
    box = diff_box(base, shot)
    save(crop(shot, box), "menu_paint_over.png") if box else T.log("no menu box")
    win.event_simulate(type='ESC', value='PRESS', x=ie.x + 5, y=ie.y + 5)
    win.event_simulate(type='ESC', value='RELEASE', x=ie.x + 5, y=ie.y + 5)
    yield 0.6
    # --- popover: layered painting, everything sent
    for t in ('CAMERA', 'COMPOSITOR', 'PLANES'):
        over(bpy.ops.bfa_paint.toggle_target, target=t, image_name=flat.name)
    flat.bfa_paint_over.shading = 'LIT'
    yield 1.0
    park()
    yield 0.3
    base = grab()
    with bpy.context.temp_override(window=win, area=ie, region=hdr):
        bpy.ops.wm.call_panel(name="IMAGE_EDITOR_PT_bfa_paint_over_popover", keep_open=True)
    park()
    yield 1.0
    shot = grab()
    box = diff_box(base, shot)
    if box:
        save(crop(shot, box), "popover_layered_all_sections.png")
        T.log("MEASURE paint_over_popover_layered", measure(shot, box))
    win.event_simulate(type='ESC', value='PRESS', x=ie.x + 5, y=ie.y + 5)
    win.event_simulate(type='ESC', value='RELEASE', x=ie.x + 5, y=ie.y + 5)
    yield 0.6
    save(base[hdr.y:hdr.y + hdr.height, ie.x:ie.x + ie.width], "header_image_editor_sent.png")
    # tool shelf
    tr = next(r for r in ie.regions if r.type == 'TOOLS')
    save(base[tr.y:tr.y + tr.height, tr.x:tr.x + tr.width], "toolshelf_rework.png")
    # --- popover: image without layers
    plain = bpy.data.images.new("Image Without Layers", 480, 270, alpha=True)
    sd.image = plain
    yield 0.6
    park()
    yield 0.3
    base = grab()
    with bpy.context.temp_override(window=win, area=ie, region=hdr):
        bpy.ops.wm.call_panel(name="IMAGE_EDITOR_PT_bfa_paint_over_popover", keep_open=True)
    park()
    yield 1.0
    shot = grab()
    box = diff_box(base, shot)
    if box:
        save(crop(shot, box), "popover_image_without_layers.png")
    save(base[hdr.y:hdr.y + hdr.height, ie.x:ie.x + ie.width], "header_image_editor_without_layers.png")
    win.event_simulate(type='ESC', value='PRESS', x=ie.x + 5, y=ie.y + 5)
    win.event_simulate(type='ESC', value='RELEASE', x=ie.x + 5, y=ie.y + 5)
    yield 0.6
    sd.image = flat
    yield 0.4
    # --- built-in Image Editor overlay popover (mode PAINT, an image open)
    park()
    yield 0.3
    base = grab()
    with bpy.context.temp_override(window=win, area=ie, region=hdr):
        bpy.ops.wm.call_panel(name="IMAGE_PT_overlay", keep_open=True)
    park()
    yield 1.0
    shot = grab()
    box = diff_box(base, shot)
    if box:
        save(crop(shot, box), "popover_builtin_image_overlay.png")
        T.log("MEASURE builtin_image_overlay", measure(shot, box))
    win.event_simulate(type='ESC', value='PRESS', x=ie.x + 5, y=ie.y + 5)
    win.event_simulate(type='ESC', value='RELEASE', x=ie.x + 5, y=ie.y + 5)
    yield 0.6
    # --- Grease Pencil overlay popover in the 3D View (a GP object, draw mode)
    with ctx3d():
        bpy.ops.object.grease_pencil_add(type='EMPTY')
    yield 0.5
    h3 = next(r for r in v3.regions if r.type == 'HEADER')
    park()
    yield 0.3
    base = grab()
    with bpy.context.temp_override(window=win, area=v3, region=h3):
        bpy.ops.wm.call_panel(name="VIEW3D_PT_overlay_grease_pencil_options", keep_open=True)
    park()
    yield 1.0
    shot = grab()
    box = diff_box(base, shot)
    if box:
        save(crop(shot, box), "popover_builtin_gp_overlay.png")
        T.log("MEASURE builtin_gp_overlay", measure(shot, box))
    win.event_simulate(type='ESC', value='PRESS', x=v3.x + 5, y=v3.y + 5)
    win.event_simulate(type='ESC', value='RELEASE', x=v3.x + 5, y=v3.y + 5)
    yield 0.6
    # --- planes Flat vs Lit renders (EEVEE), strong sun
    for o in [o for o in bpy.data.objects if o.type == 'GREASEPENCIL']:
        bpy.data.objects.remove(o)
    for t in ('CAMERA', 'COMPOSITOR'):
        over(bpy.ops.bfa_paint.toggle_target, target=t, image_name=flat.name)
    yield 0.5
    bpy.data.objects["Sun"].data.energy = 1.0
    out = []
    for shading in ('FLAT', 'LIT'):
        flat.bfa_paint_over.shading = shading
        bpy.context.view_layer.update()
        arr = render_file_array_local(shading)
        out.append(arr)
    both = np.concatenate([np.concatenate([srgb(x), np.ones(x.shape[:2] + (1,), np.float32)], -1) for x in out], axis=1)
    save(both, "planes_flat_left_lit_right.png")
    T.done = T.done


def srgb(x):
    x = np.clip(x[..., :3], 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055).astype(np.float32)


def render_file_array_local(name):
    from common import render_file_array
    return render_file_array(bpy.context.scene, "s2_" + name)


run_gen(T, gen)
