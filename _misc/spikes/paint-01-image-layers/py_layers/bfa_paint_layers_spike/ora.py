# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""OpenRaster (.ora) export and import for a layered image. Spec: openraster.org (stack.xml 0.0.3).

Colour and alpha: PNG layers are straight alpha in sRGB. Float layers (premultiplied scene linear) are
un-premultiplied and converted linear -> sRGB on export; on import 8 bit PNGs are straight sRGB bytes and
16 bit PNGs are loaded by Blender as linear premultiplied float, both are converted to the new image's
convention (float_buffer=True gives a float flat).
Export: zip with `mimetype` stored first and uncompressed, stack.xml, data/layerN.png,
mergedimage.png, Thumbnails/thumbnail.png. Layer PNGs are written by saving an 8 bit RGBA image to a
temp file (Image.save), so float layers lose range above 1.0 (the format has no float).
Notes on what is stored:
  * stack.xml lists layers top first.
  * Blend: Mix = svg:src-over, Add = svg:plus, Multiply = svg:multiply. Others are written as src-over.
  * visibility="hidden" for hidden layers. Reference layers AND reference groups are written hidden with
    the extra attribute bfa-reference="1" (other programs ignore unknown attributes) so a round trip
    restores them, and so other programs do not show what our merged picture leaves out.
  * Groups are nested <stack> elements with composite-op="svg:src-over" and isolation="auto": the spec's
    pass-through group, which is what our groups are (opacity multiplies into the layers, no isolated
    blending). The active entry is written with selected="true".
  * locked layers get edit-locked="true" (Krita/GIMP style), bfa-locked="1" is also written.
Import: groups of other programs are isolated by default (isolation absent or "isolate"), ours are
pass-through: a group with opacity below 1 or a composite-op other than src-over is imported as a
pass-through group and listed in `warnings` ("Group 'X' is blended differently than in the file").
selected="true" restores the active layer. Creates a new flat image (canvas size from <image w h>), layers placed at x,y on the canvas
(layers are cropped or padded to the canvas, v1 stacks need the canvas size).
"""
import os
import shutil
import tempfile
import xml.etree.ElementTree as ET
import zipfile

import numpy as np
import bpy

from . import stack
from . import blend_np

OP_TO_BLEND = {"svg:src-over": stack.MIX, "svg:plus": stack.ADD, "svg:multiply": stack.MUL,
               "svg:lighten": 4, "svg:darken": 5, "svg:screen": 13, "svg:overlay": 8,
               "svg:hard-light": 9, "svg:difference": 18, "svg:exclusion": 19}
BLEND_TO_OP = {v: k for k, v in OP_TO_BLEND.items()}
TMP_ROOT = None   # tests set this to keep temp files on a known drive
warnings = []     # messages of the last import_ora call, read by the operators to report them


def _tmpdir():
    return tempfile.mkdtemp(prefix="bfa_ora_", dir=TMP_ROOT)


def _to_png_px(px, img):
    """Layer pixels in img's own convention -> straight sRGB (what a PNG holds)."""
    out = blend_np.unpremultiply(px) if img.is_float else px.copy()
    if stack.is_linear(img):
        out[..., :3] = blend_np.linear_to_srgb(np.clip(out[..., :3], 0, 1))
    return out


def _png_bytes(arr, tmpdir, name):
    """straight sRGB (h,w,4) -> PNG bytes via a temp byte image saved with Image.save."""
    h, w = arr.shape[:2]
    img = bpy.data.images.new("_ora_tmp_" + name, w, h, alpha=True, float_buffer=False)
    try:
        img.colorspace_settings.name = "sRGB"
        img.alpha_mode = 'STRAIGHT'
        img.pixels.foreach_set(np.clip(arr, 0, 1).astype(np.float32).ravel())
        img.file_format = 'PNG'
        p = os.path.join(tmpdir, name + ".png")
        img.save(filepath=p)
        with open(p, "rb") as f:
            return f.read()
    finally:
        bpy.data.images.remove(img)


def _load_png(data, tmpdir, name):
    """PNG bytes -> straight sRGB pixels. The temp image is removed."""
    p = os.path.join(tmpdir, name + ".png")
    with open(p, "wb") as f:
        f.write(data)
    img = bpy.data.images.load(p, check_existing=False)
    try:
        if not img.is_float:
            img.alpha_mode = 'STRAIGHT'
        w, h = img.size
        a = np.empty(w * h * 4, np.float32)
        img.pixels.foreach_get(a)
        a = a.reshape(h, w, 4)
        if img.is_float:                 # 16 bit PNG: linear premultiplied -> straight sRGB
            a = blend_np.unpremultiply(a)
            a[..., :3] = blend_np.linear_to_srgb(np.clip(a[..., :3], 0, 1))
        return a
    finally:
        bpy.data.images.remove(img)


# BFA - paint layers (round 8): the painting remembers the .ora file it was opened from or saved to, so "Save Layered
# Image" writes there without a dialog. Optional ID property ``bfa_ora_path`` on the flat (a string, no pointer; relative
# to the .blend ("//...") when the .blend is saved and the file lies under it, else absolute). It is not part of the
# stack signature, so it never makes the flat stale. Lost if reverted: Save Layered Image would ask for a file each time.
ORA_PATH_KEY = "bfa_ora_path"


def remember_path(flat, filepath):
    import os
    path = os.path.normpath(bpy.path.abspath(filepath))
    if bpy.data.filepath:
        try:
            path = bpy.path.relpath(path)      # "//..." when on the same drive, the absolute path otherwise
        except ValueError:
            pass
    flat[ORA_PATH_KEY] = path


def remembered_path(flat):
    """Absolute path of the .ora file of the painting, "" when it has none."""
    p = flat.get(ORA_PATH_KEY, "")
    return bpy.path.abspath(p) if p else ""


def export_ora(flat, filepath):
    if not stack.is_layered(flat):
        raise stack.StackError("image is not layered")
    w, h = flat.size
    tmp = _tmpdir()
    try:
        ls = list(stack.layers(flat))
        active = stack.active_index(flat)
        root = ET.Element("image", {"version": "0.0.3", "w": str(w), "h": str(h)})
        st = ET.SubElement(root, "stack")
        datas = {}
        # Entries are stored bottom first with a group AFTER its children (FORMAT.md v1.3), so walking them
        # backwards meets a group before its children: each group becomes a nested <stack> element.
        open_groups = []                    # (level, element)
        for L in reversed(ls):              # top first
            while open_groups and open_groups[-1][0] >= L.level:
                open_groups.pop()
            parent = open_groups[-1][1] if open_groups else st
            if L.is_group:
                at = {"name": L.name, "opacity": "%g" % L.opacity,
                      "visibility": "visible" if (L.visible and not L.reference) else "hidden",
                      "composite-op": "svg:src-over",
                      "isolation": "auto",          # pass-through group, see FORMAT.md v1.3
                      "bfa-expanded": "1" if L.expanded else "0"}
                if L.locked:
                    at["bfa-locked"] = "1"
                if L.reference:
                    at["bfa-reference"] = "1"
                if L.index == active:
                    at["selected"] = "true"
                open_groups.append((L.level, ET.SubElement(parent, "stack", at)))
                continue
            src = "data/layer%d.png" % L.index
            # A layer that is moved, scaled, rotated or has another size than the canvas is written baked onto the
            # canvas (ORA only knows x / y): the file shows what the editor shows. The scene data is not changed.
            if stack.is_placed(flat, L):
                layer_px = stack.place_on_canvas(flat, L)
            else:
                layer_px = stack.get_pixels(L.image)
            datas[src] = _png_bytes(_to_png_px(layer_px, L.image), tmp, "layer%d" % L.index)
            at = {"name": L.name, "src": src, "x": "0", "y": "0", "opacity": "%g" % L.opacity,
                  "visibility": "visible" if (L.visible and not L.reference) else "hidden",
                  "composite-op": BLEND_TO_OP.get(L.blend, "svg:src-over")}
            if L.locked:
                at["edit-locked"] = "true"
                at["bfa-locked"] = "1"
            if L.reference:
                at["bfa-reference"] = "1"
            if L.index == active:
                at["selected"] = "true"
            ET.SubElement(parent, "layer", at)
        # BFA - paint layers spike: the merged image is the natively refreshed flat (same result as the
        # editor shows), not a second blend in numpy.
        bpy.ops.image.bfa_layers_refresh()
        merged = _to_png_px(stack.get_pixels(flat), flat)
        merged_png = _png_bytes(merged, tmp, "merged")
        # thumbnail <= 256 px
        s = min(1.0, 256 / max(w, h))
        tw, th = max(1, round(w * s)), max(1, round(h * s))
        thumb = stack.fit_pixels(merged, (tw, th), "FILL") if s < 1 else merged
        thumb_png = _png_bytes(thumb, tmp, "thumb")
        xml = ET.tostring(root, encoding="utf-8", xml_declaration=True)
        with zipfile.ZipFile(filepath, "w") as z:
            z.writestr(zipfile.ZipInfo("mimetype"), "image/openraster", compress_type=zipfile.ZIP_STORED)
            z.writestr("stack.xml", xml, compress_type=zipfile.ZIP_DEFLATED)
            for k, v in datas.items():
                z.writestr(k, v, compress_type=zipfile.ZIP_STORED)    # PNG is already compressed
            z.writestr("mergedimage.png", merged_png, compress_type=zipfile.ZIP_STORED)
            z.writestr("Thumbnails/thumbnail.png", thumb_png, compress_type=zipfile.ZIP_STORED)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    remember_path(flat, filepath)
    return filepath


def import_ora(filepath, name=None, float_buffer=False):
    tmp = _tmpdir()
    del warnings[:]
    try:
        with zipfile.ZipFile(filepath) as z:
            if z.read("mimetype").decode().strip() != "image/openraster":
                raise stack.StackError("not an OpenRaster file")
            root = ET.fromstring(z.read("stack.xml"))
            w, h = int(root.get("w")), int(root.get("h"))
            # Document order = top first. A nested <stack> is a group: its children come first in storage
            # (bottom first) and the group entry itself after them. Items: ("layer"|"group", element, png, level).
            items = []

            def walk(stack_el, level):
                for el in reversed(list(stack_el)):              # bottom first
                    if el.tag == "layer":
                        items.append(("layer", el, z.read(el.get("src")), level))
                    elif el.tag == "stack":
                        walk(el, level + 1)
                        items.append(("group", el, None, level))

            top = root.find("stack")
            if top is not None:
                walk(top, 0)
        name = name or os.path.splitext(os.path.basename(filepath))[0]
        flat = bpy.data.images.new(name, w, h, alpha=True, float_buffer=float_buffer)
        if float_buffer:
            flat.alpha_mode = 'PREMUL'
        flat.use_fake_user = True
        ents = []
        for i, (kind, el, data, level) in enumerate(items):          # bottom first
            if kind == "group":
                if el.get("isolation", "isolate") != "auto" and (
                        float(el.get("opacity", 1.0)) < 1.0 or el.get("composite-op", "svg:src-over") != "svg:src-over"):
                    warnings.append("Group '%s' is blended differently than in the file" % (el.get("name") or "Group"))
                ents.append({"image": None, "name": el.get("name") or "Group", "group": 1, "level": level,
                             "expanded": 0 if el.get("bfa-expanded") == "0" else 1,
                             "visible": 0 if (el.get("visibility", "visible") == "hidden" and
                                              el.get("bfa-reference") != "1") else 1,
                             "locked": 1 if el.get("bfa-locked") == "1" else 0,
                             "reference": 1 if el.get("bfa-reference") == "1" else 0,
                             "opacity": float(el.get("opacity", 1.0))})
                continue
            px = _load_png(data, tmp, "in%d" % i)
            if float_buffer:                 # straight sRGB -> premultiplied, linear when the new image's colour space is (item 6)
                px = px.copy()
                if stack.is_linear(flat):
                    px[..., :3] = blend_np.srgb_to_linear(px[..., :3])
                px = blend_np.premultiply(px)
            canvas = np.zeros((h, w, 4), np.float32)
            x, y = int(float(el.get("x", 0))), int(float(el.get("y", 0)))
            lh, lw = px.shape[:2]
            # ORA y grows downwards from the top, Image.pixels rows go bottom up.
            top = y
            bottom_row = h - (top + lh)
            sx0, sy0 = max(0, -x), max(0, -bottom_row)
            dx0, dy0 = max(0, x), max(0, bottom_row)
            cw = min(lw - sx0, w - dx0)
            chh = min(lh - sy0, h - dy0)
            if cw > 0 and chh > 0:
                canvas[dy0:dy0 + chh, dx0:dx0 + cw] = px[sy0:sy0 + chh, sx0:sx0 + cw]
            lname = el.get("name") or "Layer %d" % i
            ref = el.get("bfa-reference") == "1"
            hidden = el.get("visibility", "visible") == "hidden"
            ents.append({
                "image": stack._new_image(flat, lname, canvas), "name": lname,
                "visible": 0 if (hidden and not ref) else 1, "reference": 1 if ref else 0,
                "locked": 1 if (el.get("bfa-locked") == "1" or el.get("edit-locked") == "true") else 0,
                "opacity": float(el.get("opacity", 1.0)),
                "blend": OP_TO_BLEND.get(el.get("composite-op", "svg:src-over"), stack.MIX),
                "level": level,
            })
        selected = [i for i, (kind, el, _d, _l) in enumerate(items) if el.get("selected") == "true"]
        top_layer = max(i for i, e in enumerate(ents) if e.get("image") is not None)
        stack._write(flat, ents, selected[0] if selected else top_layer)
        stack.flatten(flat)      # native flatten; also records the stack so the picture counts as up to date
        remember_path(flat, filepath)
        return flat
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
