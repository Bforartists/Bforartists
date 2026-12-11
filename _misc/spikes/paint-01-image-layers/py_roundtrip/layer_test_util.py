# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike test helpers: edit a painting the way a user does, through the native operators.
"""What the r*/t* tests need to build and change paintings.

- ``add_layer``    new layer on top with given pixels (native ``image.bfa_layer_new_from_image`` + ``bfa_layer_set``)
- ``set_pixels``   write pixels into a layer image (a script write is noticed by the native pixel token: the
                   flat turns out of date and refreshes itself when an editor is open; ``paint_layer`` forces
                   the refresh at once so a test reads the result without waiting)
- ``flatten``      bring the stored flat picture up to date now (native ``image.bfa_layers_refresh``)
- ``flatten_array``  independent numpy blend of the stack (Mix only) used as the expected value
"""
import bpy
import numpy as np

from bfa_paint_roundtrip_spike import stack_min


def get_pixels(img):
    return stack_min.get_pixels(img)


def set_pixels(img, arr, update=True):
    img.pixels.foreach_set(np.ascontiguousarray(arr, np.float32).reshape(-1))
    if update:
        img.update()


def paint_layer(flat, index, arr):
    """Write ``arr`` into layer ``index`` and refresh the flat (the lazy refresh is tested in r7)."""
    set_pixels(stack_min.layer(flat, index)["image"], arr)
    stack_min.refresh(flat)


def add_layer(flat, name, pixels=None, visible=1, locked=0, opacity=1.0, blend=0, reference=0, make_active=True):
    """New layer on top of the stack. pixels: (h, w, 4) float32 array or None for transparent."""
    n = stack_min.layer_count(flat)
    act = int(flat[stack_min.PROP]["active"])
    if act != n - 1:
        bpy.ops.image.bfa_layer_set(image=flat.name, index=n - 1, make_active=True)
    if pixels is None:
        bpy.ops.image.bfa_layer_new(image=flat.name)
    else:
        w, h = flat.size
        tmp = bpy.data.images.new(".tmp_layer", w, h, alpha=True, float_buffer=flat.is_float)
        set_pixels(tmp, pixels)
        try:
            bpy.ops.image.bfa_layer_new_from_image(image=flat.name, source=tmp.name)
        finally:
            bpy.data.images.remove(tmp)
    bpy.ops.image.bfa_layer_set(image=flat.name, index=n, name=name, visible=bool(visible), locked=bool(locked),
                                opacity=float(opacity), blend=int(blend), reference=bool(reference))
    if not make_active:
        bpy.ops.image.bfa_layer_set(image=flat.name, index=act, make_active=True)
    return n


def flatten(flat, include_reference=False):
    stack_min.refresh(flat)
    return stack_min.get_pixels(flat)


def flatten_array(flat, include_reference=False, only_layer=None):
    """Blend visible layers (non-reference unless asked) bottom to top, Mix only, premultiplied float."""
    w, h = flat.size
    out = np.zeros((h, w, 4), np.float32)
    for i, v in stack_min.leaf_views(flat):          # groups skipped, effective visibility / opacity / reference
        if only_layer is not None and i != only_layer:
            continue
        if not v["visible"] or (v["reference"] and not include_reference):
            continue
        top = stack_min.get_pixels(v["image"]) * np.float32(v["opacity"])
        out = top + out * (1.0 - top[..., 3:4])
    return out
