# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - prototype: research spike, not shippable. The roundtrip's view on the layer stack.
"""Reading the layer stack, and the few writes the roundtrip needs, all through the NATIVE operators.

Purpose: the Paint Over loop never edits a stack by hand. It reads the stack (the ``bfa_paint`` ID property
group of the flat image, format in FORMAT.md) and creates / changes it only through ``image.bfa_*``
(image_bfa_layer_ops.cc), so every painting is exactly what the Layers panel and native undo expect:
dot-prefixed layer images (``.<flat>.<layer>``), stack keys, one undo step per native operator.

Connections: __init__.py (creating a painting, Refresh Render), sync.py / planes_*.py / ui.py / toolshelf.py
(read layers, call ``refresh``). Layer buffers are float, scene-linear, premultiplied (see __init__.py).

Limits
- This module never writes the group `bfa_paint`: that would skip the native undo steps. (The Layers add-on
  writes it in two places, see its ops.py.)
- Layers are edited through the native operators and the RNA properties of ``Image.bfa_layers`` only (one undo step each);
  there is no queued panel edit to commit any more.
- The stored flat picture is refreshed lazily by the native code (about 0.35 s after the last change, or on
  save / render / pack). Whoever needs correct flat pixels right now calls ``refresh`` first (Send to Camera,
  Send to Compositor, exports). The toggles and sliders of the add-on never read the flat's pixels.
- Per-layer depth is the native stack key ``depth`` (sync.py: ``layer_override``, ``set_layer_depth``).
"""

import sys

import bpy
import numpy as np

PROP = "bfa_paint"


def get_pixels(img):
    """Image pixels as float32 array (h, w, 4), as stored in the buffer."""
    w, h = img.size
    a = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(h, w, 4)


def is_stack(img):
    return img is not None and PROP in img


def layer_count(flat):
    return int(flat[PROP]["count"])


def layer(flat, index):
    return flat[PROP]["layers"]["L%03d" % index]


def all_stacks():
    return [i for i in bpy.data.images if is_stack(i)]


def leaf_views(flat):
    """[(index, view)] of every real layer (groups skipped), bottom first. ``view`` is a plain dict with the layer's
    ``image``, ``name``, ``blend``, ``depth`` and the EFFECTIVE ``visible``, ``opacity``, ``reference``: what the
    layer's groups make of its own values (FORMAT.md v1.3: pass-through groups multiply opacity, hide, and mark
    reference for every layer inside, nested groups combine the same way). A group is stored after its children, so
    the groups above a layer are the next entries with a lower level."""
    n = layer_count(flat)
    entries = [layer(flat, i) for i in range(n)]
    levels = [int(e.get("level", 0)) for e in entries]
    out = []
    for i, e in enumerate(entries):
        if int(e.get("group", 0)):
            continue
        vis, op, ref = int(e.get("visible", 1)), float(e.get("opacity", 1.0)), int(e.get("reference", 0))
        want = levels[i]
        for j in range(i + 1, n if want else 0):
            if levels[j] < want:
                want = levels[j]
                g = entries[j]
                if int(g.get("group", 0)):
                    vis = vis and int(g.get("visible", 1))
                    op *= float(g.get("opacity", 1.0))
                    ref = ref or int(g.get("reference", 0))
                if want == 0:
                    break
        out.append((i, {"image": e.get("image"), "name": e.get("name", "Layer"), "blend": int(e.get("blend", 0)),
                        "depth": float(e.get("depth", 0.0)), "visible": vis, "opacity": op, "reference": ref,
                        # the layer's own placement (FORMAT.md v1.1 / v1.4), canvas pixels, scale in the layer's axes
                        "offset_x": float(e.get("offset_x", 0.0)), "offset_y": float(e.get("offset_y", 0.0)),
                        "scale": float(e.get("scale", 1.0)),
                        "scale_y": float(e.get("scale_y", e.get("scale", 1.0))),
                        "rotation": float(e.get("rotation", 0.0))}))
    return out


def refresh(flat=None):
    """Bring the stored flat picture up to date NOW (native image.bfa_layers_refresh). With a flat the
    refresh is forced: the stored picture is re-blended even when nothing was marked out of date."""
    if flat is None:
        bpy.ops.image.bfa_layers_refresh()
    else:
        bpy.ops.image.bfa_layers_refresh(force=True, image=flat.name)


def new_painting(name, pixels, props=None, reference_name="Render"):
    """Make a layered painting from a picture: the picture becomes a locked reference layer, and an empty
    active layer above it is the one to paint on. props: custom properties to put on the flat first (the
    first undo step then contains them). One native operator (make_layered with as_reference and
    paint_layer) = one undo step.

    pixels: (h, w, 4) float32, premultiplied. The flat keeps alpha_mode PREMUL, or the compositor and the
    camera background would multiply colour by alpha a second time."""
    h, w = pixels.shape[:2]
    flat = bpy.data.images.new(name, w, h, alpha=True, float_buffer=True)
    flat.generated_color = (0.0, 0.0, 0.0, 0.0)
    flat.alpha_mode = 'PREMUL'
    flat.pixels.foreach_set(np.ascontiguousarray(pixels, np.float32).reshape(-1))
    flat.update()
    for k, v in (props or {}).items():
        flat[k] = v
    try:
        bpy.ops.image.bfa_make_layered(image=flat.name, name=reference_name, as_reference=True, paint_layer=True)
    except RuntimeError:
        bpy.data.images.remove(flat)        # refused (a stroke runs): leave no half made painting behind
        raise
    refresh()       # the stored picture is the paint only (the reference layer is not part of it)
    return flat


def reference_layer_index(flat):
    """Index of the topmost reference layer (a copy of a render; a layer inside a reference group counts), -1 when
    the painting has none."""
    for i, v in reversed(leaf_views(flat)):
        if v["reference"]:
            return i
    return -1


def add_reference_layer(flat, pixels, name, tmp_dir):
    """Add a picture to an existing painting as a new locked reference layer, directly above the existing topmost
    reference layer (above the active layer when there is none), resized to the painting's size and converted to
    its colour depth (byte or float) by the native operator. ONE native call, so one undo step: the operator takes
    the name, the reference and locked flags and the place, and leaves the active layer where it was.

    The pixels travel through a float EXR file: the operator deletes the image it loads itself before its undo
    step is pushed, while a temporary image of ours would be in that step and come back on redo.
    Returns the index of the new layer."""
    import os
    prev_active = int(flat[PROP]["active"])
    ref = reference_layer_index(flat)
    path = os.path.join(tmp_dir, "bfa_reference_layer.exr")
    h, w = pixels.shape[:2]
    tmp = bpy.data.images.new("bfa_reference_tmp", w, h, alpha=True, float_buffer=True)
    try:
        tmp.alpha_mode = 'PREMUL'
        tmp.pixels.foreach_set(np.ascontiguousarray(pixels, np.float32).reshape(-1))
        tmp.filepath_raw = path
        tmp.file_format = 'OPEN_EXR'
        tmp.save()
    finally:
        bpy.data.images.remove(tmp)
    above = ref if ref >= 0 else prev_active
    try:
        bpy.ops.image.bfa_layer_new_from_image(image=flat.name, filepath=path, name=name, reference=True,
                                               locked=True, above_index=above, make_active=False,
                                               resample=True)   # Paint Over reference layers have the painting's size
    finally:
        if os.path.exists(path):
            os.remove(path)
    refresh()
    return above + 1


def add_pull_layer(flat, pixels, name, tmp_dir):
    """Pull a picture into an existing painting: a new locked reference layer on top of the whole stack and an empty
    "Paint" layer above it that becomes the active one, in ONE native call (image.bfa_layer_new_from_image with
    ``paint_layer``), so one undo step. Resized to the painting's size and colour depth by the operator.

    The pixels travel through a float EXR file (see add_reference_layer for why). Returns the index of the new
    reference layer."""
    import os
    top = layer_count(flat) - 1
    taken = {layer(flat, i)["name"] for i in range(top + 1)}
    base, n = name, 1
    while name in taken:        # the operator uses a given name as it is: make it unique here (Render, Render 1, ...),
        name = "%s %d" % (base, n)      # numbered like the native Paint layer next to it (Paint, Paint 1, ...): a pair has one number
        n += 1
    path = os.path.join(tmp_dir, "bfa_pull_layer.exr")
    h, w = pixels.shape[:2]
    tmp = bpy.data.images.new("bfa_reference_tmp", w, h, alpha=True, float_buffer=True)
    try:
        tmp.alpha_mode = 'PREMUL'
        tmp.pixels.foreach_set(np.ascontiguousarray(pixels, np.float32).reshape(-1))
        tmp.filepath_raw = path
        tmp.file_format = 'OPEN_EXR'
        tmp.save()
    finally:
        bpy.data.images.remove(tmp)
    try:
        bpy.ops.image.bfa_layer_new_from_image(image=flat.name, filepath=path, name=name, reference=True,
                                               locked=True, above_index=top, sibling=True, make_active=False,
                                               resample=True, paint_layer=True)
    finally:
        if os.path.exists(path):
            os.remove(path)
    refresh()
    return top + 1


def replace_layer(flat, index, pixels):
    """Give layer ``index`` new pixels (a new render for the reference layer) without touching the others.
    Native only, so undo restores the old pixels exactly (a script writing the layer image's buffer would not
    be undoable: the memfile step regenerates generated images). One operator, one undo step. A byte painting
    gets the render converted by the operator."""
    w, h = flat.size
    tmp = bpy.data.images.new("bfa_replace_tmp", w, h, alpha=True, float_buffer=True)
    tmp.alpha_mode = 'PREMUL'
    tmp.pixels.foreach_set(np.ascontiguousarray(pixels, np.float32).reshape(-1))
    try:
        bpy.ops.image.bfa_layer_replace_pixels(image=flat.name, index=index, source=tmp.name, delete_source=True)
    finally:
        if bpy.data.images.get("bfa_replace_tmp") is not None:      # the operator refused: do not leave it
            bpy.data.images.remove(bpy.data.images["bfa_replace_tmp"])
    refresh()
