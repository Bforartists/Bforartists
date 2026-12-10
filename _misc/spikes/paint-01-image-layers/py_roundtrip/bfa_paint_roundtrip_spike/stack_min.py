# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - prototype: research spike, not shippable. Minimal helpers for the layer stack format in FORMAT.md.
# Every caller of this module should later call the native ``image.bfa_*`` layer operators instead.
"""Create a stack, add layers, flatten with numpy. Float images only are expected to be exact.

Pixel convention: Blender float image buffers are *premultiplied* (associated alpha). Everything
here reads and writes the buffer as is, so a layer is premultiplied and "over" is
out = top + bottom * (1 - top_alpha). Opacity scales colour and alpha of the layer.
"""

import bpy
import numpy as np

PROP = "bfa_paint"


def get_pixels(img):
    """Image pixels as float32 array (h, w, 4), as stored in the buffer."""
    w, h = img.size
    a = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(h, w, 4)


def set_pixels(img, arr, update=True):
    img.pixels.foreach_set(np.ascontiguousarray(arr, np.float32).reshape(-1))
    if update:
        img.update()


def _new_image(name, w, h, float_buffer):
    img = bpy.data.images.new(name, w, h, alpha=True, float_buffer=float_buffer)
    img.generated_color = (0.0, 0.0, 0.0, 0.0)   # images.new() fills opaque black otherwise
    img.alpha_mode = 'PREMUL'
    return img


def is_stack(img):
    return img is not None and PROP in img.keys()


def stack(flat):
    return flat[PROP]


def layer_keys(flat):
    """Layer keys bottom first."""
    return sorted(flat[PROP]["layers"].keys())


def layer(flat, index):
    return flat[PROP]["layers"]["L%03d" % index]


def layer_count(flat):
    return int(flat[PROP]["count"])


def create_stack(name, w, h, float_buffer=True):
    flat = _new_image(name, w, h, float_buffer)
    flat[PROP] = {"version": 1, "active": -1, "count": 0, "layers": {}}
    # Nothing else uses the flat, so without a user it is dropped on save and the stack with it.
    flat.use_fake_user = True
    return flat


def add_layer(flat, name, pixels=None, visible=1, locked=0, opacity=1.0, blend=0,
              reference=0, make_active=True):
    """Add a layer on top. pixels: (h, w, 4) array or None for transparent."""
    w, h = flat.size
    n = layer_count(flat)
    # leading dot: layer images stay out of image pickers, the display name is the "name" key below
    img = _new_image(".%s.%s" % (flat.name, name), w, h, flat.is_float)
    if pixels is not None:
        set_pixels(img, pixels, update=False)
    flat[PROP]["layers"]["L%03d" % n] = {
        "image": img, "name": name, "visible": int(visible), "locked": int(locked),
        "opacity": float(opacity), "blend": int(blend), "reference": int(reference),
        "offset_x": 0, "offset_y": 0,
    }
    flat[PROP]["count"] = n + 1
    if make_active:
        flat[PROP]["active"] = n
    return n


def flatten_array(flat, include_reference=False, only_layer=None):
    """Blend visible layers (non-reference unless asked) bottom to top. Mix blend only."""
    w, h = flat.size
    out = np.zeros((h, w, 4), np.float32)
    for i in range(layer_count(flat)):
        L = layer(flat, i)
        if only_layer is not None and i != only_layer:
            continue
        if not L["visible"]:
            continue
        if L["reference"] and not include_reference:
            continue
        top = get_pixels(L["image"]) * np.float32(L["opacity"])
        out = top + out * (1.0 - top[..., 3:4])
    return out


def flatten(flat, include_reference=False):
    """Write the flat result into the flat image and return it."""
    out = flatten_array(flat, include_reference)
    set_pixels(flat, out)
    return out


def all_stacks():
    return [i for i in bpy.data.images if is_stack(i)]


def pack_all(flat):
    """Pack the flat and every layer image so the pixels are written into the .blend."""
    for i in range(layer_count(flat)):
        img = layer(flat, i)["image"]
        if img is not None:
            img.pack()
    flat.pack()
