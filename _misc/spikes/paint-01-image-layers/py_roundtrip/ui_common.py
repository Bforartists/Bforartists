# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike test helpers for the interface round tests (u1_interface.py, u2_pull_flow.py, shots3.py)
"""Window screenshots, real mouse clicks (event_simulate) and the demo painting for the interface round tests.

Run a test with   bforartists.exe --factory-startup --enable-event-simulate --python <test>.py
(set BLENDER_USER_RESOURCES to a folder under tmp_join, never the demo's). ``click`` moves the mouse, presses and
releases the left button in WINDOW coordinates (origin bottom left), exactly what the user does; ``shot`` writes the
window to a PNG so the test can compare pixels and the pictures can be looked at."""
import os

from gui_common import *      # noqa: F401,F403
from gui_common import S, bpy, np, stack_min, TMP

SHOTS = r"D:\bfa_wt\paint-spike\tmp_ui\shots"
os.makedirs(SHOTS, exist_ok=True)


def window_pixels(area=None):
    area = area or S["area"]
    region = next(r for r in area.regions if r.type == 'WINDOW')
    with bpy.context.temp_override(window=S["win"], area=area, region=region):
        bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)
        tmp = os.path.join(TMP, "ui_window.png")
        bpy.ops.screen.screenshot(filepath=tmp)
    im = bpy.data.images.load(tmp)
    a = stack_min.get_pixels(im).copy()
    bpy.data.images.remove(im)
    return a


def save_png(arr, name):
    out = bpy.data.images.new("shot", arr.shape[1], arr.shape[0], alpha=True)
    out.colorspace_settings.name = 'sRGB'
    out.pixels.foreach_set(np.ascontiguousarray(arr, np.float32).reshape(-1))
    out.filepath_raw = os.path.join(SHOTS, name)
    out.file_format = 'PNG'
    out.save()
    bpy.data.images.remove(out)
    return os.path.join(SHOTS, name)


def shot(name, area=None, box=None):
    """Whole window (area None, box None), the pixels of an area, or a box (x0, y0, x1, y1) of the window."""
    a = window_pixels()
    if box is not None:
        x0, y0, x1, y1 = box
        a = a[y0:y1, x0:x1]
    elif area is not None:
        a = a[area.y:area.y + area.height, area.x:area.x + area.width]
    return save_png(a, name), a


def click(x, y, button='LEFTMOUSE', settle=0.15):
    """Generator: ``yield from click(x, y)``. Move, press, release at window coordinates (x, y)."""
    win = S["win"]
    win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
    yield settle
    win.event_simulate(type=button, value='PRESS', x=x, y=y)
    yield 0.05
    win.event_simulate(type=button, value='RELEASE', x=x, y=y)
    yield settle


def move(x, y, settle=0.15):
    S["win"].event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
    yield settle


def key(k, settle=0.1):
    win = S["win"]
    x, y = 10, 10
    win.event_simulate(type=k, value='PRESS', x=x, y=y)
    win.event_simulate(type=k, value='RELEASE', x=x, y=y)
    yield settle


def setup_ui_window(register=True, factor=0.62):
    """The Layout workspace with its 3D View split in half: the left half becomes an Image Editor in paint mode (sidebar
    and shelf tabs open), the right half stays the 3D View. Sets S like find_areas().
    Generator: ``win, ie, v3 = yield from setup_ui_window()``."""
    if register:
        register_addons()
    win = bpy.context.window_manager.windows[0]
    win.workspace = bpy.data.workspaces.get("Main") or bpy.data.workspaces.get("Layout")
    yield 1.0
    win = bpy.context.window_manager.windows[0]
    v3 = max((a for a in win.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)
    before = set(a.as_pointer() for a in win.screen.areas)
    with bpy.context.temp_override(window=win, area=v3, region=next(r for r in v3.regions if r.type == 'WINDOW')):
        bpy.ops.screen.area_split(direction='VERTICAL', factor=factor)
    yield 0.5
    new = [a for a in win.screen.areas if a.as_pointer() not in before]
    left = min((v3, new[0]), key=lambda a: a.x)
    right = max((v3, new[0]), key=lambda a: a.x)
    ie, v3 = left, right
    ie.type = 'IMAGE_EDITOR'
    sd = ie.spaces.active
    sd.mode = 'PAINT'
    sd.show_region_ui = True
    sd.show_region_toolbar = True
    sd.show_toolshelf_tabs = True
    S.update(win=win, area=ie, space=sd, v3=v3, region=next(r for r in ie.regions if r.type == 'WINDOW'),
             v3region=next(r for r in v3.regions if r.type == 'WINDOW'))
    yield 0.5
    return win, ie, v3


# ---- button rectangles (round 12) ----------------------------------------------------------------------------------------
# `image.bfa_ui_rects` (internal operator of the layers code) hit-tests the region with the same function the mouse uses and
# writes the rectangle of every interactive button, in WINDOW pixels. Tests click the centre of what they find: no position is
# measured on a certain window size.
class Rect:
    def __init__(self, x0, y0, x1, y1, label, prop, tip):
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1
        self.label, self.prop, self.tip = label, prop, tip

    @property
    def cx(self):
        return (self.x0 + self.x1) // 2

    @property
    def cy(self):
        return (self.y0 + self.y1) // 2

    def __repr__(self):
        return "Rect(%d,%d..%d,%d %r %r)" % (self.x0, self.y0, self.x1, self.y1, self.label, self.prop)


def button_rects(area=None, region_type='WINDOW'):
    """All buttons of a region of `area` (default: the Image Editor of S): list of Rect, top to bottom, left to right."""
    area = area or S["area"]
    region = next(r for r in area.regions if r.type == region_type)
    path = os.path.join(TMP, "ui_rects.txt")
    with bpy.context.temp_override(window=S["win"], area=area, region=region):
        bpy.ops.image.bfa_ui_rects(filepath=path)
    out = []
    for line in open(path, encoding="utf-8").read().splitlines():
        parts = line.split("\t")
        c = [int(v) for v in parts[0].split()]
        out.append(Rect(c[0], c[1], c[2], c[3], parts[1] if len(parts) > 1 else "", parts[2] if len(parts) > 2 else "",
                        parts[3] if len(parts) > 3 else ""))
    out.sort(key=lambda r: (-r.cy, r.x0))
    return out


def find_rect(rects, label=None, prop=None, tip=None, nth=0):
    """The nth Rect whose label / property identifier / tooltip label equals the given text (None = any), else None."""
    hits = [r for r in rects if (label is None or r.label == label) and (prop is None or r.prop == prop) and (tip is None or r.tip == tip)]
    return hits[nth] if len(hits) > nth else None
