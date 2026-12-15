# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike test: with both add-ons off the Image Editor looks exactly as before (windowed, standalone).
"""Run with the NEW build and with the SNAPSHOT build taken before the interface round (BFA_EXE=...bin_snapshot), both
with the add-ons NOT loaded (this script imports nothing of them: the snapshot build has no hook module). Writes the Image
Editor header, the opened Image menu and the shelf of a plain image in View and Paint mode, and of no image, as PNG files
named by env OFF_LABEL into tmp_ui/off/. ``compare_off.py`` compares the two sets pixel by pixel: the interface round
must add nothing while the add-ons are off. Also prints whether the hook slots are empty (new build only).

    OFF_LABEL=new bforartists.exe --factory-startup --enable-event-simulate --python u3_off_compare.py"""
import os

import bpy
import numpy as np

LABEL = os.environ.get("OFF_LABEL", "new")
OUT = r"D:\bfa_wt\paint-spike\tmp_ui\off"
os.makedirs(OUT, exist_ok=True)
TMPPNG = os.path.join(OUT, "_window_%s.png" % LABEL)
S = {}
RESULTS = []


def check(label, ok, extra=""):
    RESULTS.append(bool(ok))
    print("RESULT %s %s %s" % ("PASS" if ok else "FAIL", label, extra), flush=True)


def window_pixels():
    area, win = S["area"], S["win"]
    with bpy.context.temp_override(window=win, area=area, region=next(r for r in area.regions if r.type == 'WINDOW')):
        bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)
        bpy.ops.screen.screenshot(filepath=TMPPNG)
    im = bpy.data.images.load(TMPPNG)
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(h, w, 4)


def shot(name, box):
    x0, y0, x1, y1 = box
    arr = window_pixels()[y0:y1, x0:x1]
    out = bpy.data.images.new("shot", arr.shape[1], arr.shape[0], alpha=True)
    out.colorspace_settings.name = 'sRGB'
    out.pixels.foreach_set(np.ascontiguousarray(arr, np.float32).reshape(-1))
    out.filepath_raw = os.path.join(OUT, name)
    out.file_format = 'PNG'
    out.save()
    bpy.data.images.remove(out)


def click(x, y):
    win = S["win"]
    win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
    yield 0.15
    win.event_simulate(type='LEFTMOUSE', value='PRESS', x=x, y=y)
    yield 0.05
    win.event_simulate(type='LEFTMOUSE', value='RELEASE', x=x, y=y)
    yield 0.15


def gen():
    win = bpy.context.window_manager.windows[0]
    win.workspace = bpy.data.workspaces.get("Main") or bpy.data.workspaces.get("Layout")
    yield 1.0
    win = bpy.context.window_manager.windows[0]
    v3 = max((a for a in win.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)
    before = set(a.as_pointer() for a in win.screen.areas)
    with bpy.context.temp_override(window=win, area=v3, region=next(r for r in v3.regions if r.type == 'WINDOW')):
        bpy.ops.screen.area_split(direction='VERTICAL', factor=0.62)
    yield 0.5
    new = [a for a in win.screen.areas if a.as_pointer() not in before][0]
    ie = min((v3, new), key=lambda a: a.x)
    ie.type = 'IMAGE_EDITOR'
    sd = ie.spaces.active
    sd.show_region_ui = True
    sd.show_region_toolbar = True
    sd.show_toolshelf_tabs = True
    S.update(win=win, area=ie)
    try:
        from bl_ui import bfa_image_layers_hooks as hooks
        check("every hook slot is empty (no add-on loaded)", hooks.is_empty())
    except ImportError:
        print("INFO this build has no hook module")
    sd.image = bpy.data.images.new("plain_off", 256, 256)
    top = ie.y + ie.height
    for mode in ('PAINT', 'VIEW'):
        sd.mode = mode
        yield 0.8
        shot("%s_header_%s.png" % (LABEL, mode), (ie.x, top - 30, ie.x + ie.width, top))
        yield from click(ie.x + 232, top - 15)       # Image menu
        yield 0.4
        shot("%s_image_menu_%s.png" % (LABEL, mode), (ie.x, top - 520, ie.x + 500, top))
        win.event_simulate(type='ESC', value='PRESS', x=10, y=10)
        win.event_simulate(type='ESC', value='RELEASE', x=10, y=10)
        yield 0.3
        shot("%s_shelf_%s.png" % (LABEL, mode), (ie.x, ie.y, ie.x + 140, top))
    sd.image = None
    sd.mode = 'PAINT'
    yield 0.6
    shot("%s_header_noimage.png" % LABEL, (ie.x, top - 30, ie.x + ie.width, top))
    print("RESULT SUMMARY u3_off_%s: %d pass, %d fail" % (LABEL, sum(RESULTS), len(RESULTS) - sum(RESULTS)))


def run():
    g = gen()
    st = {"first": True}

    def tick():
        if st["first"]:
            st["first"] = False
            return 1.5
        try:
            return max(float(next(g)), 0.02)
        except StopIteration:
            bpy.ops.wm.quit_blender()
            return None
    bpy.app.timers.register(tick, first_interval=1.0)


run()
