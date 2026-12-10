# Part D: windowed run. bforartists.exe --factory-startup --enable-event-simulate --window-geometry 0 0 1600 900 --python screenshot_demo.py
import os, sys
import numpy as np
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import load_addon
addon = load_addon.load()
from bfa_paint_layers_spike import stack, ops, ui


OUT = os.path.join(HERE, "pictures")
os.makedirs(OUT, exist_ok=True)
W, H = 480, 320
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)


def layer_px(fn):
    a = np.zeros((H, W, 4), np.float32)
    fn(a)
    return a


def sky(a):
    t = (yy / H)[..., None]
    a[..., :3] = np.array([0.95, 0.75, 0.55], np.float32) * (1 - t) + np.array([0.25, 0.45, 0.85], np.float32) * t
    a[..., 3] = 1


def hills(a):
    m = yy < 90 + 30 * np.sin(xx / 40.0)
    a[m] = (0.15, 0.45, 0.2, 1)


def sun(a):
    m = (xx - 340) ** 2 + (yy - 220) ** 2 < 38 ** 2
    a[m] = (1.0, 0.85, 0.2, 1)


def tree(a):
    trunk = (abs(xx - 120) < 7) & (yy < 140)
    crown = (xx - 120) ** 2 + (yy - 165) ** 2 < 42 ** 2
    a[trunk] = (0.35, 0.2, 0.1, 1)
    a[crown] = (0.05, 0.3, 0.1, 1)


def glow(a):
    d = np.sqrt((xx - 340) ** 2 + (yy - 220) ** 2)
    a[..., :3] = (1, 0.9, 0.5)
    a[..., 3] = np.clip(1 - d / 150, 0, 1) * 0.9


flat = bpy.data.images.new("Matte_01", W, H, alpha=True)
a = np.zeros((H, W, 4), np.float32); stack.set_pixels(flat, a)
stack.make_layered(flat, "Sky")
stack.set_pixels(stack.layer(flat, 0).image, layer_px(sky))
for name, fn, kw in (("Hills", hills, {}), ("Sun", sun, {}), ("Glow", glow, {"blend": stack.ADD, "opacity": 0.7}), ("Trees", tree, {})):
    L = stack.add_layer(flat, name, pixels=layer_px(fn))
    if kw:
        L.set(**kw)
stack.layer(flat, 3).set(visible=1)
stack.set_active(flat, 2)
stack.flatten(flat)

win = bpy.context.window_manager.windows[0]
area = max(win.screen.areas, key=lambda a_: a_.width * a_.height)
area.type = 'IMAGE_EDITOR'
space = area.spaces.active
space.image = flat
space.show_region_ui = True
region_ui = [r for r in area.regions if r.type == 'UI'][0]
ops._state["flat"] = flat.name
ops.sync(force=True)

step = {"n": 0}


def shot(name, which="window"):
    p = os.path.join(OUT, name)
    with bpy.context.temp_override(window=win, area=area):
        bpy.ops.screen.screenshot(filepath=p, check_existing=False)       # whole window
    print("SHOT: wrote", p, os.path.exists(p))


def sim(**kw):
    win.event_simulate(**kw)


def view_all():
    reg = [r for r in area.regions if r.type == 'WINDOW'][0]
    with bpy.context.temp_override(window=win, area=area, region=reg):
        bpy.ops.image.view_all(fit_view=True)


def paint_on():
    with bpy.context.temp_override(window=win, area=area):
        print("SHOT: paint_toggle ->", bpy.ops.bfa_pl.paint_toggle())


def mode(m):
    space.ui_mode = m


TAB = (1319, 900 - 315)      # "Layers" tab button (measured in a 1600x900 window, tab strip on the right)


def click_tab():
    sim(type='MOUSEMOVE', value='NOTHING', x=TAB[0], y=TAB[1])


ACTIONS = [
    (lambda: sim(type='MOUSEMOVE', value='NOTHING', x=700, y=60), 0.5),       # the splash closes
    (lambda: sim(type='ESC', value='PRESS'), 0.2),
    (lambda: sim(type='ESC', value='RELEASE'), 0.8),
    (lambda: sim(type='MOUSEMOVE', value='NOTHING', x=TAB[0] - 3, y=TAB[1] + 3), 0.5),
    (lambda: sim(type='MOUSEMOVE', value='NOTHING', x=TAB[0], y=TAB[1]), 0.5),
    (lambda: sim(type='LEFTMOUSE', value='PRESS', x=TAB[0], y=TAB[1]), 0.4),
    (lambda: sim(type='LEFTMOUSE', value='RELEASE', x=TAB[0], y=TAB[1]), 0.6),
    (lambda: sim(type='MOUSEMOVE', value='NOTHING', x=500, y=500), 0.4),
    (lambda: mode('VIEW'), 0.5),
    (view_all, 1.0),
    (lambda: shot("layers_panel_view_mode.png"), 0.3),
    (lambda: mode('PAINT'), 0.8),
    (view_all, 1.0),
    (lambda: shot("layers_panel_paint_mode.png"), 0.3),
    (lambda: bpy.ops.wm.quit_blender(), 1.0),
]


def tick():
    n = step["n"]; step["n"] += 1
    print("SHOT: step", n, flush=True)
    if n >= len(ACTIONS):
        return None
    fn, delay = ACTIONS[n]
    fn()
    return delay


bpy.app.timers.register(tick, first_interval=4.0)
