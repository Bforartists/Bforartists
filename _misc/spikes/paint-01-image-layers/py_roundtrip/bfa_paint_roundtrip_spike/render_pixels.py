# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike. Ways to get the render pixels out of Python.
"""Reliable ways found (Blender 5.4, headless and windowed):

- ``Image.pixels`` of 'Render Result' is empty (size 0x0), never use it.
- ``Image.save_render()`` to a single layer EXR gives the *composited* picture (what the
  compositor output was). With "Composite Over Render" active the paint is in it.
- ``Image.save_render()`` to a *multilayer* EXR (uncompressed) holds ``<ViewLayer>.Combined``, the
  Combined pass before the compositor, and ``Composite.Combined``. images.load() cannot read
  those passes into ``.pixels`` (size 0x0), so a small EXR reader is used here. That is the
  default route: it keeps paint composited over the render out of the Render layer.

Survives upstream PR 167202: save_render stays on Image, the name lookup "Render Result" stays,
and Scene.render_image is the new direct way (used first when present).
"""

import os
import struct
import tempfile

import bpy
import numpy as np

from . import stack_min

# BFA spike: the C: drive is nearly full on the dev machine, so temp files go to D:.
SPIKE_TMP = r"D:\bfa_wt\paint-spike\tmp_roundtrip"

# Name of the scene that rendered last (Render Result is global before PR 167202).
last_rendered_scene = None


def tmp_dir():
    d = os.environ.get("BFA_SPIKE_TMP")
    if not d:
        d = SPIKE_TMP if os.path.isdir(os.path.dirname(SPIKE_TMP)) else tempfile.gettempdir()
    os.makedirs(d, exist_ok=True)
    return d


def render_image(scene):
    """The image holding the render of this scene (Scene.render_image after PR 167202)."""
    ima = getattr(scene, "render_image", None)
    if ima is not None:
        return ima
    return bpy.data.images.get("Render Result")


# ------------------------------------------------------------ tiny uncompressed EXR reader

def _parse_header(data, pos):
    attrs = {}
    while data[pos] != 0:
        e = data.index(b"\x00", pos)
        name = data[pos:e].decode()
        e2 = data.index(b"\x00", e + 1)
        size = struct.unpack_from("<i", data, e2 + 1)[0]
        attrs[name] = data[e2 + 5:e2 + 5 + size]
        pos = e2 + 5 + size
    return attrs, pos + 1


def _channels(raw):
    chans = []
    p = 0
    while raw[p] != 0:
        e = raw.index(b"\x00", p)
        chans.append((raw[p:e].decode(), struct.unpack_from("<i", raw, e + 1)[0]))
        p = e + 1 + 16
    chans.sort(key=lambda c: c[0])                      # stored in alphabetical order
    return chans


def read_exr_layer(path, prefix):
    """Read channels prefix.R/G/B/A of an *uncompressed* scanline EXR into (h, w, 4) float32.

    Handles single part files and the multipart files Blender writes when a render has both a
    view layer and a compositor result.
    """
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != b"\x76\x2f\x31\x01":
        raise ValueError("not an EXR")
    multipart = bool(struct.unpack_from("<i", data, 4)[0] & 0x1000)
    pos = 8
    parts = []
    if multipart:
        while data[pos] != 0:
            attrs, pos = _parse_header(data, pos)
            parts.append(attrs)
        pos += 1
    else:
        attrs, pos = _parse_header(data, pos)
        parts.append(attrs)
    tables = []
    for attrs in parts:
        x0, y0, x1, y1 = struct.unpack("<4i", attrs["dataWindow"])
        n = struct.unpack("<i", attrs["chunkCount"])[0] if "chunkCount" in attrs else (y1 - y0 + 1)
        tables.append(np.frombuffer(data, "<u8", n, pos))
        pos += 8 * n
    want = {prefix + "." + c: i for i, c in enumerate("RGBA")}
    for pi, attrs in enumerate(parts):
        chans = _channels(attrs["channels"])
        if not any(n in want for n, _ in chans):
            continue
        if attrs["compression"][0] != 0:
            raise ValueError("EXR is compressed")
        x0, y0, x1, y1 = struct.unpack("<4i", attrs["dataWindow"])
        w, h = x1 - x0 + 1, y1 - y0 + 1
        sizes = [2 if t == 1 else 4 for _, t in chans]
        out = np.zeros((h, w, 4), np.float32)
        out[..., 3] = 1.0
        for off in tables[pi]:
            o = int(off) + (4 if multipart else 0)      # multipart chunks start with the part number
            y = struct.unpack_from("<i", data, o)[0] - y0
            o += 8                                       # y and size
            for (name, t), sz in zip(chans, sizes):
                if name in want:
                    dt = "<f2" if t == 1 else "<f4"
                    out[h - 1 - y, :, want[name]] = np.frombuffer(data, dt, w, o)   # EXR is top-down
                o += sz * w
        return out
    raise KeyError(prefix)


# ------------------------------------------------------------ the getters

def _save(scene, path, multilayer):
    ima = render_image(scene)
    rd = scene.render.image_settings
    keep = (rd.media_type, rd.file_format, rd.color_depth, rd.color_mode, rd.exr_codec,
            rd.color_management)
    try:
        if multilayer:
            rd.media_type = 'MULTI_LAYER_IMAGE'
            rd.file_format = 'OPEN_EXR_MULTILAYER'
            rd.exr_codec = 'NONE'
        else:
            rd.media_type = 'IMAGE'
            rd.file_format = 'OPEN_EXR'
            rd.exr_codec = 'ZIP'
        rd.color_depth = '32'
        rd.color_mode = 'RGBA'
        ima.save_render(path, scene=scene)
    finally:
        rd.media_type = keep[0]
        rd.file_format, rd.color_depth, rd.color_mode, rd.exr_codec, rd.color_management = keep[1:]


def composited_pixels(scene, tmp_name="bfa_spike_render"):
    """The final (composited) picture, float32 (h, w, 4), scene-linear, no view transform."""
    if render_image(scene) is None:
        return None
    path = os.path.join(tmp_dir(), tmp_name + ".exr")
    _save(scene, path, multilayer=False)
    if not os.path.exists(path):
        return None
    tmp = bpy.data.images.load(path)
    try:
        arr = stack_min.get_pixels(tmp).copy()
    finally:
        bpy.data.images.remove(tmp)
        os.remove(path)
    return arr


def combined_pixels(scene, tmp_name="bfa_spike_combined", view_layer=None):
    """The Combined pass of the view layer, before the compositor. None if unreadable."""
    if render_image(scene) is None:
        return None
    path = os.path.join(tmp_dir(), tmp_name + ".exr")
    _save(scene, path, multilayer=True)
    if not os.path.exists(path):
        return None
    try:
        vl = view_layer or scene.view_layers[0].name
        return read_exr_layer(path, vl + ".Combined")
    except (ValueError, KeyError) as e:
        print("combined pass read failed:", e)
        problem["combined"] = str(e)
        return None
    finally:
        os.remove(path)


# What the last render_pixels() call returned: "COMBINED" or "COMPOSITE", and why the Combined pass was not used.
last_source = None
problem = {}


def render_pixels(scene, tmp_name="bfa_spike_render", raw=True, strict=False):
    """Pixels to copy into the Render layer: the Combined pass (raw) or the composited picture.
    The source that was really read is in ``last_source``. When the Combined pass is asked for and cannot be
    read, the composited picture is used and ``problem["combined"]`` says why (callers report it), unless
    ``strict``: then None is returned, so a test fails instead of comparing the wrong picture."""
    global last_source
    problem.clear()
    if raw:
        a = combined_pixels(scene)
        if a is not None:
            last_source = "COMBINED"
            return a
        if strict:
            last_source = None
            return None
    last_source = "COMPOSITE"
    return composited_pixels(scene, tmp_name)


def viewport_pixels(context, tmp_name="bfa_spike_view"):
    """Viewport snapshot through the camera: bpy.ops.render.opengl, then the same path."""
    scene = context.scene
    in_view3d = context.area is not None and context.area.type == 'VIEW_3D'
    try:
        # view_context=True draws what the 3D view shows (needs a VIEW_3D area and a GPU context);
        # False draws the scene camera with the scene's own viewport shading settings.
        bpy.ops.render.opengl(write_still=False, view_context=in_view3d)
    except RuntimeError as e:        # background mode: "no opengl context"
        print("viewport snapshot failed:", e)
        return None
    return composited_pixels(scene, tmp_name)
