# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""PROTOTYPE SCAFFOLDING. The panel and the editor do not blend with this module (the native flatten does,
image_bfa_layers.cc). Used here: premultiply/unpremultiply and the sRGB conversions (OpenRaster file
conversion in ora.py). The blend function itself serves the plain-Blender py_layers tests and is an
independent cross-check; it implements Mix, Add and Multiply only.

Numpy blending core. Alpha follows the buffer type (FORMAT.md): float buffers are PREMULTIPLIED,
byte buffers STRAIGHT. `premul` tells flatten() which of the two the layers and the result use.

Definitions (W3C compositing, computed on a premultiplied accumulator):
    as = src_alpha * opacity;  ab = backdrop alpha;  cs, cb = straight source / backdrop colour
    mix      : acc = acc * (1 - as) + opacity * src_premult
    add      : B = cb + cs        (not clamped)
    multiply : B = cb * cs
    others   : co_premult = as*(1-ab)*cs + as*ab*B + (1-as)*acc_rgb ;  ao = as + ab*(1-as)
IMB_BlendMode values: MIX=0, ADD=1, MUL=3 (IMB_imbuf.hh). Other modes are drawn as Mix.
"""
import numpy as np

MIX, ADD, MUL = 0, 1, 3
SUPPORTED = (MIX, ADD, MUL)


def premultiply(px):
    out = px.copy()
    out[..., :3] *= out[..., 3:4]
    return out


def unpremultiply(px):
    out = px.copy()
    a = px[..., 3:4]
    np.divide(px[..., :3], a, out=out[..., :3], where=a > 0)
    out[..., :3][(a <= 0)[..., 0]] = 0
    return out


def blend_into(acc, src, opacity, mode, premul):
    """acc: (h,w,4) float32 premultiplied accumulator, modified in place."""
    if mode not in SUPPORTED:
        mode = MIX
    sa = src[..., 3:4]
    sp = src if premul else premultiply(src)
    if mode == MIX:
        a = sa * np.float32(opacity)
        a *= -1
        a += 1                         # 1 - as
        acc *= a
        acc += sp * np.float32(opacity)
        return
    a = sa * np.float32(opacity)
    cs = np.zeros_like(sp[..., :3])
    np.divide(sp[..., :3], sa, out=cs, where=sa > 0)
    ab = acc[..., 3:4]
    cb = np.zeros_like(cs)
    np.divide(acc[..., :3], ab, out=cb, where=ab > 0)
    B = cb + cs if mode == ADD else cb * cs
    out = a * (1 - ab) * cs + a * ab * B + (1 - a) * acc[..., :3]
    acc[..., :3] = out
    acc[..., 3:4] = a + ab * (1 - a)


def flatten(layers, shape, rect=None, premul=False):
    """layers: bottom first, dicts {px:(h,w,4) f32, opacity, blend, visible, reference}.
    rect = (x0, y0, x1, y1) or None. Returns the region in the same convention as the layers."""
    h, w = shape
    x0, y0, x1, y1 = rect if rect else (0, 0, w, h)
    acc = np.zeros((y1 - y0, x1 - x0, 4), np.float32)
    for L in layers:
        if not L.get("visible", 1) or L.get("reference", 0):
            continue
        op = L.get("opacity", 1.0)
        if op <= 0:
            continue
        blend_into(acc, L["px"][y0:y1, x0:x1], op, L.get("blend", MIX), premul)
    return acc if premul else unpremultiply(acc)


# ---- colour transfer (scene linear <-> sRGB), used for ORA and for bringing byte pictures into float flats
def srgb_to_linear(c):
    c = np.asarray(c, np.float32)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(np.float32)


def linear_to_srgb(c):
    c = np.asarray(c, np.float32)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 0) ** (1 / 2.4) - 0.055).astype(np.float32)
