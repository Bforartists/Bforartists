"""Open the merged paint layers prototype by hand.

    bforartists.exe --python try_it.py        (try_it.bat in the worktree does exactly this)

Needs the prototype build (native stroke redirect, GPU stack drawing, image.bfa_* layer operators).
Loads both prototype add-ons from the source folders without installing them, builds the layered
demo picture "Matte_01" THROUGH THE NATIVE OPERATORS (image.bfa_make_layered, image.bfa_layer_new_from_image,
image.bfa_layer_set, image.bfa_layer_new) and shows it in the Image Editor with the sidebar open (tab "Layers").
Set BFA_SPIKE_ORA to a file path to only write the demo as OpenRaster (works headless with -b) and quit.
"""
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for sub in ("py_layers", "py_roundtrip"):
    path = os.path.join(HERE, sub)
    if path not in sys.path:
        sys.path.insert(0, path)

import bfa_paint_layers_spike as layers_addon
import bfa_paint_roundtrip_spike as roundtrip_addon
from bfa_paint_layers_spike import ops, ora, stack

for addon in (layers_addon, roundtrip_addon):
    try:
        addon.unregister()
    except Exception:
        pass
    addon.register()

W, H = 1920, 1080
S = H / 320.0  # The shapes were designed on a 480 x 320 canvas.
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)


def sky(a):
    t = (yy / H)[..., None]
    warm = np.array([0.95, 0.75, 0.55], np.float32)
    blue = np.array([0.25, 0.45, 0.85], np.float32)
    a[..., :3] = warm * (1 - t) + blue * t
    a[..., 3] = 1


def hills(a):
    a[yy < (90 + 30 * np.sin(xx / (40.0 * S))) * S] = (0.15, 0.45, 0.2, 1)


def sun(a):
    a[(xx - 1400) ** 2 + (yy - 220 * S) ** 2 < (38 * S) ** 2] = (1.0, 0.85, 0.2, 1)


def glow(a):
    d = np.sqrt((xx - 1400) ** 2 + (yy - 220 * S) ** 2)
    a[..., :3] = (1, 0.9, 0.5)
    a[..., 3] = np.clip(1 - d / (150 * S), 0, 1) * 0.9


def tree(a):
    trunk = (abs(xx - 480) < 7 * S) & (yy < 140 * S)
    crown = (xx - 480) ** 2 + (yy - 165 * S) ** 2 < (42 * S) ** 2
    a[trunk] = (0.35, 0.2, 0.1, 1)
    a[crown] = (0.05, 0.3, 0.1, 1)


def pixels(fn):
    a = np.zeros((H, W, 4), np.float32)
    fn(a)
    return a


def build():
    """Sky is the picture itself, made layered (it becomes layer "Sky"); every other layer starts as a
    temporary image named like the layer and is copied in by the native operator."""
    flat = bpy.data.images.new("Matte_01", W, H, alpha=True)
    stack.set_pixels(flat, pixels(sky))
    bpy.ops.image.bfa_make_layered(image=flat.name)
    bpy.ops.image.bfa_layer_set(image=flat.name, index=0, name="Sky")
    for i, (name, fn, settings) in enumerate((("Hills", hills, {}), ("Sun", sun, {}), ("Glow", glow, {"blend": 1, "opacity": 0.7}),
                                              ("Trees", tree, {}))):
        tmp = bpy.data.images.new(name, W, H, alpha=True)
        stack.set_pixels(tmp, pixels(fn))
        bpy.ops.image.bfa_layer_new_from_image(image=flat.name, source=tmp.name)
        bpy.ops.image.bfa_layer_set(image=flat.name, index=i + 1, name=name, **settings)
        bpy.data.images.remove(tmp)
    # An empty layer on top to paint on (new layers start transparent and become the active layer).
    bpy.ops.image.bfa_layer_new(image=flat.name)
    bpy.ops.image.bfa_layer_set(image=flat.name, index=5, name="Paint")
    bpy.ops.image.bfa_layers_refresh()
    return flat


flat = build()

ora_path = os.environ.get("BFA_SPIKE_ORA")
if ora_path:
    ora.export_ora(flat, ora_path)
    print("Wrote", ora_path)
    bpy.ops.wm.quit_blender()
elif not bpy.app.background:
    def show():
        win = bpy.context.window_manager.windows[0]
        area = max(win.screen.areas, key=lambda a: a.width * a.height)
        area.type = 'IMAGE_EDITOR'
        space = area.spaces.active
        space.image = flat
        space.show_region_ui = True
        ops._state["flat"] = flat.name
        ops.sync(force=True)
        return None

    bpy.app.timers.register(show, first_interval=0.5)
