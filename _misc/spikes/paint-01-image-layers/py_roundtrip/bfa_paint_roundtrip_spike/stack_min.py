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


def commit_panel_edits():
    """Send an edit the Layers panel still holds (a slider just moved) to the native operator first, so it is
    applied to its own layer and its undo step comes before the step this add-on is about to push. No-op when
    the Layers add-on is not loaded."""
    ops = sys.modules.get("bfa_paint_layers_spike.ops")
    if ops is not None:
        ops.commit_pending(force=True)


def refresh(flat=None):
    """Bring the stored flat picture up to date NOW (native image.bfa_layers_refresh). With a flat the
    refresh is forced: the stored picture is re-blended even when nothing was marked out of date."""
    commit_panel_edits()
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


def replace_layer(flat, index, pixels):
    """Give layer ``index`` new pixels (a new render for the reference layer) without touching the others.
    Native only, so undo restores the old pixels exactly (a script writing the layer image's buffer would not
    be undoable: the memfile step regenerates generated images). One operator, one undo step."""
    commit_panel_edits()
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
