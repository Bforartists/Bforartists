# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Python access to the layer stack (data model: `_misc/spikes/paint-01-image-layers/FORMAT.md`, versions 1 to 3).

The stack lives in flat["bfa_paint"] (custom properties of the flat Image). The NATIVE code
(editors/space_image/image_bfa_layers.cc and image_bfa_layer_ops.cc) edits it through the operators image.bfa_*
(new / duplicate / delete / merge / move / set / make layered) and blends through image.bfa_layers_flatten.
This module is used for:
  * READING the stack for the panel and the tests (is_layered, layers, active_index, signature, owner_of);
  * writing a whole stack in one go for file import (OpenRaster): _new_image + _write, then flatten() which
    calls the native flatten. Such a stack must be in the state the native code expects: layer images named
    ".<flat name>.<layer name>", same size and float/byte type as the flat, float images PREMUL, the flat
    with a fake user. _write replaces the whole group, so it drops the stored `signature` and every key the
    caller does not pass (the native writer keeps unknown keys, this one does not);
  * file conversion helpers (get/set pixels, colour space conversion, resampling) used by ora.py.
PROTOTYPE SCAFFOLDING to be replaced: make_layered, add_layer, duplicate_layer, remove_layer, move_layer, merge_down,
make_plain and duplicate_flat are numpy implementations of what the native operators do. The panel does not call
them (they are not undoable and re-blend in Python); only the plain-Blender tests py_layers/test_*.py use them.
Delete them when those tests are retired.

Invariants worth knowing (found by the data model tests, see py_layers/test_datamodel.py):
  * the flat image needs a fake user, else it is not saved (and its layers go with it);
  * generated, unpacked, painted images lose their pixels on save -> the native save-pre callback packs them;
  * Image.copy() of a generated, painted image loses the pixels -> layers are cloned through pixels;
  * flat.copy() shares the layer images -> duplicate_flat() clones them;
  * alpha follows the buffer: float buffers premultiplied, byte straight (FORMAT.md). Float images are
    kept at alpha_mode PREMUL, or every pack/save/reload multiplies colour by alpha again;
  * an image that other things still use (another stack, a material) is only unlinked, never deleted;
  * linked (library) flats and layers are never modified.
"""
import zlib
import numpy as np
import bpy

from . import blend_np

KEY = "bfa_paint"
VERSION = 1
MIX, ADD, MUL = blend_np.MIX, blend_np.ADD, blend_np.MUL
# IMB_BlendMode values the native flatten and the GPU drawing implement (image_bfa_layers.cc).
BLEND_ITEMS = [
    (str(MIX), "Mix", "Normal, straight over"),
    (str(ADD), "Add", "Add to the layers below"),
    ("2", "Subtract", "Subtract from the layers below"),
    (str(MUL), "Multiply", "Multiply with the layers below"),
    ("4", "Lighten", "Keep the lighter of the two"),
    ("5", "Darken", "Keep the darker of the two"),
    ("13", "Screen", "Screen with the layers below"),
    ("8", "Overlay", "Overlay on the layers below"),
    ("9", "Hard Light", "Hard light on the layers below"),
    ("18", "Difference", "Absolute difference to the layers below"),
    ("19", "Exclusion", "Exclusion with the layers below"),
]
DEFAULTS = {"name": "Layer", "visible": 1, "locked": 0, "opacity": 1.0, "blend": MIX,
            "reference": 0, "offset_x": 0, "offset_y": 0, "depth": 0.0,
            "level": 0, "expanded": 1}


class StackError(Exception):
    pass


# ----------------------------------------------------------------------------- reading

def is_layered(flat):
    return flat is not None and KEY in flat and "layers" in flat[KEY]


def keys(flat):
    return sorted(flat[KEY]["layers"].keys())


def count(flat):
    return len(flat[KEY]["layers"]) if is_layered(flat) else 0


class Layer:
    """View on one layer group. Attribute writes go straight to the custom properties."""
    __slots__ = ("flat", "index", "key")

    def __init__(self, flat, index, key):
        self.flat, self.index, self.key = flat, index, key

    @property
    def group(self):
        return self.flat[KEY]["layers"][self.key]

    @property
    def image(self):
        return self.group.get("image")

    @property
    def is_group(self):
        """FORMAT.md v1.3: a group entry has no image and is stored after its children."""
        return bool(self.group.get("group", 0))

    def __getattr__(self, n):
        if n in DEFAULTS:
            return self.group.get(n, DEFAULTS[n])
        raise AttributeError(n)

    def set(self, **kw):
        g = self.group
        for k, v in kw.items():
            g[k] = v


def placement(L):
    """(offset_x, offset_y, scale, scale_y, rotation) of a layer entry, FORMAT.md v1.1 and v1.4 (scale_y absent =
    scale)."""
    g = L.group
    sx = float(g.get("scale", 1.0))
    return (float(g.get("offset_x", 0.0)), float(g.get("offset_y", 0.0)), sx, float(g.get("scale_y", sx)),
            float(g.get("rotation", 0.0)))


def is_placed(flat, L):
    """True when the layer shows differently than its own pixels at the canvas origin: moved, scaled, rotated
    or another size than the canvas."""
    ox, oy, sx, sy, rot = placement(L)
    return (ox != 0 or oy != 0 or sx != 1 or sy != 1 or rot != 0 or tuple(L.image.size) != tuple(flat.size))


def place_on_canvas(flat, L):
    """The pixels of layer L as the editor shows it on the canvas: (h, w, 4) in the storage convention of the layer
    image (byte straight, float premultiplied). Scale (per axis) first, then rotation, then the offset, all about
    the layer centre; bilinear on premultiplied pixels (byte layers in linear light), edge clamped, pixels the layer
    does not cover are transparent. Pixel aligned layers (integer offset, no scale or rotation) are copied without
    filtering. Used to bake a transform that a file format cannot hold (ORA export), it changes no data."""
    px = get_pixels(L.image).astype(np.float64)
    ox, oy, sx, sy, rot = placement(L)
    w, h = flat.size
    lw, lh = L.image.size
    fl = bool(L.image.is_float)
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float64)
    pxc, pyc = xs + 0.5, ys + 0.5
    pcx, pcy = lw / 2 + ox, lh / 2 + oy
    c, sn = np.cos(rot), np.sin(rot)
    lx = (c * (pxc - pcx) + sn * (pyc - pcy)) / sx + lw / 2
    ly = (-sn * (pxc - pcx) + c * (pyc - pcy)) / sy + lh / 2
    inside = (lx >= 0) & (ly >= 0) & (lx < lw) & (ly < lh)
    if sx == 1 and sy == 1 and rot == 0 and ox == round(ox) and oy == round(oy):
        smp = px[np.clip(np.floor(ly).astype(int), 0, lh - 1), np.clip(np.floor(lx).astype(int), 0, lw - 1)]
        return np.where((inside & (smp[..., 3] > 0))[..., None], smp, 0.0).astype(np.float32)
    if fl:
        pm = px
    else:
        a = px[..., 3:4]
        pm = np.concatenate([blend_np.srgb_to_linear(px[..., :3]) * a, a], -1)
    qx, qy = lx - 0.5, ly - 0.5
    x0, y0 = np.floor(qx).astype(int), np.floor(qy).astype(int)
    fx, fy = (qx - x0)[..., None], (qy - y0)[..., None]

    def tap(xx, yy):
        return pm[np.clip(yy, 0, lh - 1), np.clip(xx, 0, lw - 1)]
    t00, t10, t01, t11 = tap(x0, y0), tap(x0 + 1, y0), tap(x0, y0 + 1), tap(x0 + 1, y0 + 1)
    a_ = t00 + (t10 - t00) * fx
    b_ = t01 + (t11 - t01) * fx
    tt = a_ + (b_ - a_) * fy
    al = tt[..., 3:4]
    ok = inside[..., None] & (al > 0)
    if fl:
        return np.where(ok, tt, 0.0).astype(np.float32)
    straight = blend_np.linear_to_srgb(np.where(al > 0, tt[..., :3] / np.maximum(al, 1e-30), 0))
    return np.where(ok, np.concatenate([straight, al], -1), 0.0).astype(np.float32)


def layers(flat):
    """Iterate Layer views, bottom first."""
    if not is_layered(flat):
        return
    for i, k in enumerate(keys(flat)):
        yield Layer(flat, i, k)


def layer(flat, i):
    ks = keys(flat)
    if not 0 <= i < len(ks):
        raise StackError("no layer %d" % i)
    return Layer(flat, i, ks[i])


def active_index(flat):
    return min(max(int(flat[KEY].get("active", 0)), 0), count(flat) - 1)


def active_layer(flat):
    return layer(flat, active_index(flat)) if is_layered(flat) else None


def owner_of(img):
    """The flat image whose stack uses img as a layer (scan, no back pointer: a back pointer would
    be a second user and a reference cycle)."""
    if img is None:
        return None
    for f in bpy.data.images:
        if f is not img and is_layered(f):
            for L in layers(f):
                if L.image == img:
                    return f
    return None


def signature(flat):
    """Cheap value that changes whenever anything the UI mirrors changes."""
    if not is_layered(flat):
        return None
    return (flat.name, active_index(flat), tuple(
        (L.key, L.image.name if L.image else None, L.name, L.visible, L.locked, round(L.opacity, 4), L.blend, L.reference, round(float(L.depth), 4))
        for L in layers(flat)))


# ----------------------------------------------------------------------------- pixels

def get_pixels(img):
    w, h = img.size
    a = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(h, w, 4)


def set_pixels(img, arr):
    img.pixels.foreach_set(np.ascontiguousarray(arr, np.float32).ravel())
    img.update()


def checksum(img):
    return zlib.adler32(get_pixels(img))


def is_linear(img):
    """True when the stored numbers are linear light, False when they are encoded as they are shown (sRGB).

    Fix round 8 (item 6): this looked only at `is_float`, so a float painting whose colour space was set to sRGB (its
    numbers are then the shown sRGB values, no transfer function applies) was exported to ORA with a second linear ->
    sRGB conversion (0.5 became 0.737). The colour space decides, float or byte alike: the scene-linear spaces
    (Linear ..., ACEScg) are linear, every other one (sRGB, Non-Color, Filmic / AgX display spaces) is shown as stored.
    A float image in the default colour space (Linear Rec.709) is unchanged. Lost if reverted: ORA export of a float
    painting in sRGB is too bright."""
    name = img.colorspace_settings.name
    return name.startswith("Linear") or name.startswith("ACEScg") or name == "scene_linear"


def convert_pixels(px, src, dst):
    """Pixels read from image `src` (its own alpha and colour convention) expressed in the convention of
    image `dst`: float = premultiplied linear, byte = straight in the byte image's colour space."""
    out = px
    if src.is_float:
        out = blend_np.unpremultiply(out)           # to straight
    else:
        out = out.copy()
    if is_linear(src) != is_linear(dst):
        f = blend_np.srgb_to_linear if is_linear(dst) else blend_np.linear_to_srgb
        out[..., :3] = f(np.clip(out[..., :3], 0, None))
    if dst.is_float:
        out = blend_np.premultiply(out)
    return out


def _new_image(flat, name, pixels=None):
    w, h = flat.size
    # BFA - paint layers spike: the leading dot hides layer images from every image picker (OPTIONS.md),
    # same name the native operators give them. The layer's display name is the "name" key.
    img = bpy.data.images.new(".%s.%s" % (flat.name, name), w, h, alpha=True, float_buffer=flat.is_float)
    # Assign only when different: merely writing colorspace_settings.name (even the same value) makes a global
    # undo throw away the pixels of an unpacked generated image (measured, see test_undo_stack.py).
    if img.colorspace_settings.name != flat.colorspace_settings.name:
        img.colorspace_settings.name = flat.colorspace_settings.name
    # float buffers are premultiplied: PREMUL stops pack/save/reload multiplying by alpha again
    want = 'PREMUL' if flat.is_float else 'STRAIGHT'
    if img.alpha_mode != want:
        img.alpha_mode = want
    if pixels is None:
        pixels = np.zeros((h, w, 4), np.float32)   # images.new() fills opaque black, layers start transparent
    set_pixels(img, pixels)
    return img


def _unique_name(flat, base):
    names = {L.name for L in layers(flat)}
    if base not in names:
        return base
    n = 1
    while "%s %d" % (base, n) in names:
        n += 1
    return "%s %d" % (base, n)


# ----------------------------------------------------------------------------- writing

def _entries(flat):
    return [dict(L.group) for L in layers(flat)]


def _write(flat, entries, active):
    grp = {}
    for i, e in enumerate(entries):
        d = dict(DEFAULTS)
        d.update(e)
        if d.get("image", 0) is None:
            del d["image"]            # a group has no image (a custom property cannot hold a null pointer)
        grp["L%03d" % i] = d
    # Version 2 when the stack has groups: a reader from before groups existed then refuses the image
    # instead of editing it and damaging the nesting (FORMAT.md, Compatibility).
    version = 2 if any(d.get("group") for d in grp.values()) else VERSION
    # Version 3 for a layer scaled non-uniformly (`scale_y` != `scale`), same refusal rule (FORMAT.md v1.4).
    if any(abs(float(d.get("scale_y", d.get("scale", 1.0))) - float(d.get("scale", 1.0))) > 0 for d in grp.values()):
        version = 3
    flat[KEY] = {"version": version, "active": int(min(max(active, 0), len(entries) - 1)),
                 "count": len(entries), "layers": grp}


def make_layered(flat, base_name="Background"):
    """Turn a plain image into a layered one: layer 0 = copy of the flat pixels."""
    if is_layered(flat):
        return flat
    if flat.size[0] == 0:
        raise StackError("image has no pixels")
    if flat.library is not None:
        raise StackError("image is linked from a library file")
    if flat.is_float:
        flat.alpha_mode = 'PREMUL'       # see _new_image
    flat.use_fake_user = True            # rule: else the flat is not saved
    img = _new_image(flat, base_name, get_pixels(flat))
    _write(flat, [{"image": img, "name": base_name}], 0)
    return flat


def make_plain(flat, flatten_first=True):
    if not is_layered(flat):
        return
    _need(flat)
    if flatten_first:
        flatten(flat)
    imgs = [L.image for L in layers(flat) if L.image]
    del flat[KEY]
    for im in imgs:
        _release(im)


def _release(img):
    """After a layer's pointer was dropped: delete the image only if nothing else uses it (another
    stack, a material, a fake user). Otherwise it is just unlinked."""
    if img is not None and img.users == 0:
        bpy.data.images.remove(img)


def add_layer(flat, name=None, pixels=None, image=None, index=None):
    """New layer above the active one (or at `index`). `image` adopts an existing image of the right size."""
    _need(flat)
    name = _unique_name(flat, name or "Layer")
    if image is None:
        image = _new_image(flat, name, pixels)
    else:
        _check_compatible(flat, image)
    ents = _entries(flat)
    at = active_index(flat) + 1 if index is None else index
    ents.insert(at, {"image": image, "name": name})
    _write(flat, ents, at)
    return layer(flat, at)


def duplicate_layer(flat, i):
    _need(flat)
    src = layer(flat, i)
    ents = _entries(flat)
    e = dict(ents[i])
    e["name"] = _unique_name(flat, src.name + " copy")
    e["image"] = _new_image(flat, e["name"], get_pixels(src.image))
    ents.insert(i + 1, e)
    _write(flat, ents, i + 1)
    return layer(flat, i + 1)


def remove_layer(flat, i):
    _need(flat)
    if count(flat) <= 1:
        raise StackError("cannot delete the last layer, use Flatten to Image")
    L = layer(flat, i)
    if L.locked:
        raise StackError("layer is locked")
    ents = _entries(flat)
    img = ents.pop(i)["image"]
    act = active_index(flat)
    act = act - 1 if act >= i and act > 0 else act
    _write(flat, ents, act)
    _release(img)


def move_layer(flat, i, delta):
    _need(flat)
    j = i + delta
    if not 0 <= j < count(flat):
        return False
    ents = _entries(flat)
    ents[i], ents[j] = ents[j], ents[i]
    act = active_index(flat)
    act = j if act == i else i if act == j else act
    _write(flat, ents, act)
    return True


def set_active(flat, i):
    _need(flat)
    flat[KEY]["active"] = min(max(int(i), 0), count(flat) - 1)


def _visible_below(flat, i):
    return any(L.visible and not L.reference and L.image for L in layers(flat) if L.index < i)


def merge_down(flat, i):
    """Blend layer i into the layer below. The flat picture stays exactly the same, or the merge is
    refused: the lower layer's own opacity is baked in first (and its opacity set to 1), a hidden or
    reference layer on either side, or a lower layer / upper layer whose blend mode is not Mix while
    visible layers exist below, cannot be merged without changing the picture."""
    _need(flat)
    if i <= 0:
        raise StackError("nothing below")
    top, low = layer(flat, i), layer(flat, i - 1)
    if low.locked:
        raise StackError("layer below is locked")
    if not top.visible or top.reference or not low.visible or low.reference:
        raise StackError("merge needs two visible, non-reference layers")
    if (low.blend != MIX or top.blend != MIX) and _visible_below(flat, i - 1):
        raise StackError("blend mode is not Mix and there are visible layers below: merging would change the picture")
    h, w = flat.size[1], flat.size[0]
    pm = flat.is_float
    res = blend_np.flatten([
        {"px": get_pixels(low.image), "opacity": low.opacity, "blend": low.blend},       # bake own opacity
        {"px": get_pixels(top.image), "opacity": top.opacity, "blend": top.blend}], (h, w), premul=pm)
    set_pixels(low.image, res)
    ents = _entries(flat)
    ents[i - 1]["opacity"] = 1.0
    if low.blend != MIX:                 # only reachable when nothing visible is below: Mix is identical
        ents[i - 1]["blend"] = MIX
    gone = ents.pop(i)["image"]
    _write(flat, ents, i - 1)
    _release(gone)


def duplicate_flat(flat):
    """flat.copy() would share the layer images; this clones them."""
    cp = flat.copy()
    if not is_layered(flat):
        return cp
    cp.use_fake_user = True
    ents = []
    for L in layers(flat):
        e = dict(L.group)
        e["image"] = _new_image(cp, L.name, get_pixels(L.image))
        ents.append(e)
    _write(cp, ents, active_index(flat))
    return cp


# ----------------------------------------------------------------------------- flatten

def flatten(flat, rect=None, cache=None):
    """Re-blend the stack into the flat image with the native flatten (the same code and the same layer
    placement the editor's GPU drawing uses). rect = (x0, y0, x1, y1) pixels, row 0 at the bottom.
    `cache` is ignored (kept so existing callers keep working)."""
    _need(flat)
    kw = {}
    if rect is not None:
        x0, y0, x1, y1 = rect
        kw = dict(x=x0, y=y0, width=x1 - x0, height=y1 - y0)
    r = bpy.ops.image.bfa_layers_flatten(image=flat.name, **kw)
    if 'FINISHED' not in r:
        raise StackError("native flatten refused the stack")


def _check_compatible(flat, img):
    if tuple(img.size) != tuple(flat.size) or img.is_float != flat.is_float:
        raise StackError("image must have the same size and float/byte type as the flat image (v1)")


def _need(flat):
    if not is_layered(flat):
        raise StackError("image is not layered")
    r = linked_reason(flat)
    if r:
        raise StackError(r)


def linked_reason(flat):
    """Why this flat image must not be edited, or None. Linked data cannot be written or saved."""
    if flat is None:
        return None
    if flat.library is not None:
        return "image is linked from a library file, make it local first"
    if is_layered(flat):
        for L in layers(flat):
            if L.image is not None and L.image.library is not None:
                return "layer '%s' is linked from a library file" % L.name
    return None


# ----------------------------------------------------------------------------- bringing images in

def fit_pixels(src_px, canvas_wh, mode="FIT", premul=False):
    """Resample src (h, w, 4) float into the canvas (cw, ch). FIT keeps aspect ratio and centres
    (transparent bars), FILL stretches. Uses Image.scale-free numpy bilinear resize, so no extra
    datablock is needed."""
    cw, ch = canvas_wh
    sh, sw = src_px.shape[:2]
    if (sw, sh) == (cw, ch):
        return src_px
    if mode == "FIT":
        s = min(cw / sw, ch / sh)
        nw, nh = max(1, round(sw * s)), max(1, round(sh * s))
    else:
        nw, nh = cw, ch
    out = _resize_bilinear(src_px, nw, nh, premul)
    if (nw, nh) == (cw, ch):
        return out
    canvas = np.zeros((ch, cw, 4), np.float32)
    ox, oy = (cw - nw) // 2, (ch - nh) // 2
    canvas[oy:oy + nh, ox:ox + nw] = out
    return canvas


def _resize_bilinear(a, nw, nh, premul=False):
    h, w = a.shape[:2]
    # interpolate premultiplied so transparent texels do not bleed colour (never twice)
    p = a if premul else blend_np.premultiply(a)
    ys = (np.arange(nh) + 0.5) * h / nh - 0.5
    xs = (np.arange(nw) + 0.5) * w / nw - 0.5
    y0 = np.clip(np.floor(ys).astype(int), 0, h - 1); y1 = np.clip(y0 + 1, 0, h - 1)
    x0 = np.clip(np.floor(xs).astype(int), 0, w - 1); x1 = np.clip(x0 + 1, 0, w - 1)
    fy = np.clip(ys - y0, 0, 1)[:, None, None].astype(np.float32)
    fx = np.clip(xs - x0, 0, 1)[None, :, None].astype(np.float32)
    top = p[y0][:, x0] * (1 - fx) + p[y0][:, x1] * fx
    bot = p[y1][:, x0] * (1 - fx) + p[y1][:, x1] * fx
    o = top * (1 - fy) + bot * fy
    return o if premul else blend_np.unpremultiply(o)


def layer_from_image(flat, src, name=None, mode="FIT", remove_src=False):
    """Wrap any image as a new layer on top of the active one. Resampled to the canvas if sizes differ."""
    _need(flat)
    px = fit_pixels(convert_pixels(get_pixels(src), src, flat), tuple(flat.size), mode, premul=flat.is_float)
    lay = add_layer(flat, name or src.name, pixels=px)
    if remove_src and src.users <= 1:
        bpy.data.images.remove(src)
    return lay


def add_image_file(flat, filepath, mode="FIT"):
    import os
    src = bpy.data.images.load(filepath, check_existing=False)
    try:
        src.pixels[0]               # force load
        return layer_from_image(flat, src, os.path.splitext(os.path.basename(filepath))[0], mode)
    finally:
        bpy.data.images.remove(src)
