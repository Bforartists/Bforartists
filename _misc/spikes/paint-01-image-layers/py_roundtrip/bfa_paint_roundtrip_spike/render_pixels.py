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


def srgb_decode(x):
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.04045, x / 12.92, np.power((x + 0.055) / 1.055, 2.4))


def view_description(scene):
    """What the scene's colour management does to a picture on its way to the screen, as one line (stored on the
    painting as ``bfa_baked_view`` so the way back to 3D can tell how the picture was made)."""
    vs, ds = scene.view_settings, scene.display_settings
    out = "%s | %s | %s" % (ds.display_device, vs.view_transform, vs.look)
    out += " | exposure %.3g gamma %.3g" % (vs.exposure, vs.gamma)
    if vs.use_curve_mapping:
        out += " | curves"
    return out


def view_is_neutral(scene):
    """True when the scene's view is Standard with no look, exposure, gamma or curves (an sRGB display): then the
    baked picture is exactly what a linear render becomes again on its way back through the same scene."""
    vs = scene.view_settings
    return (scene.display_settings.display_device == 'sRGB' and vs.view_transform == 'Standard' and
            vs.look in ('None', '') and abs(vs.exposure) < 1e-6 and abs(vs.gamma - 1.0) < 1e-6 and
            not vs.use_curve_mapping)


def bake_display(scene, linear, tmp_name="bfa_spike_bake"):
    """BFA - paint layers: the picture as the scene shows it (``Save As Render``): view transform, look, exposure,
    gamma and curves of the scene applied, through the 16-bit PNG that Image.save_render writes with the scene's
    colour management. Returned in the form the layer pipeline takes (float32 (h, w, 4), premultiplied, scene-linear
    values) but display-referred in meaning: the sRGB decode of the displayed picture, so a layer stored as 8-bit sRGB
    holds exactly the displayed bytes, and the Image Editor (display transform only, no view transform) shows what the
    3D View / Render Result showed. Lost if reverted: a pulled AgX render looks washed out or too contrasty, because the
    raw linear values got only the sRGB curve. The display device is assumed to be sRGB."""
    h, w = linear.shape[:2]
    tmp = bpy.data.images.new(tmp_name + "_src", w, h, alpha=True, float_buffer=True)
    path = os.path.join(tmp_dir(), tmp_name + ".png")
    rd = scene.render.image_settings
    keep = (rd.media_type, rd.file_format, rd.color_depth, rd.color_mode, rd.color_management)
    try:
        tmp.alpha_mode = 'PREMUL'
        tmp.pixels.foreach_set(np.ascontiguousarray(linear, np.float32).reshape(-1))
        rd.media_type = 'IMAGE'
        rd.file_format, rd.color_depth, rd.color_mode, rd.color_management = 'PNG', '16', 'RGBA', 'FOLLOW_SCENE'
        tmp.save_render(path, scene=scene)
    finally:
        rd.media_type = keep[0]
        rd.file_format, rd.color_depth, rd.color_mode, rd.color_management = keep[1:]
        bpy.data.images.remove(tmp)
    png = bpy.data.images.load(path)
    try:
        png.colorspace_settings.name = 'Non-Color'      # raw encoded values, no decode by Blender
        png.alpha_mode = 'STRAIGHT'
        enc = stack_min.get_pixels(png).copy()
    finally:
        bpy.data.images.remove(png)
        os.remove(path)
    out = srgb_decode(enc[..., :3]) * enc[..., 3:4]
    return np.concatenate([out, enc[..., 3:4]], axis=2).astype(np.float32)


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


def pick_view3d(context):
    """The 3D View a viewport pull copies: (window, area, region, space) or None.

    Rule: look in the window of the context first, then the other windows. In a window the 3D View that is in camera
    view wins (it is what the user compares with the render); with several, or none, in camera view the one with the
    largest area wins. A view that is not in camera view is still used, see ``viewport_pixels``: it is looked through
    the camera for the snapshot, so the picture has the render's framing."""
    wm = context.window_manager
    wins = ([context.window] if context.window else []) + [w for w in wm.windows if w != context.window]
    for win in wins:
        cands = []
        for area in win.screen.areas:
            if area.type != 'VIEW_3D':
                continue
            region = next((r for r in area.regions if r.type == 'WINDOW'), None)
            space = area.spaces.active
            if region is None or space is None or space.region_3d is None:
                continue
            in_cam = space.region_3d.view_perspective == 'CAMERA'
            cands.append((in_cam, area.width * area.height, win, area, region, space))
        if cands:
            best = max(cands, key=lambda c: (c[0], c[1]))
            return best[2:]
    return None


# The 3D View looked through the camera for a snapshot: everything the switch changes in the user's view is saved and
# put back in a `finally`. Going to camera view drops the axis view (Top / Front ... orthographic) and keeps the rest
# only partly, so the axis is re-entered through `view3d.view_axis` and the rest is written back. Lost: Pull Viewport
# leaves the user's 3D View in camera view or a free view instead of the Top / Front view they were in.
_AXIS_QUATS = {'TOP': (1, 0, 0, 0), 'BOTTOM': (0, 1, 0, 0), 'FRONT': (0.7071068, 0.7071068, 0, 0),
               'BACK': (0, 0, 0.7071068, 0.7071068), 'RIGHT': (0.5, 0.5, 0.5, 0.5), 'LEFT': (0.5, 0.5, -0.5, -0.5)}


def _view_axis_of(rv3d):
    if not rv3d.is_orthographic_side_view:
        return None
    q = rv3d.view_rotation
    best, name = 0.0, None
    for n, v in _AXIS_QUATS.items():
        d = abs(q[0] * v[0] + q[1] * v[1] + q[2] * v[2] + q[3] * v[3])
        if d > best:
            best, name = d, n
    return name


def _view_state_save(space):
    rv3d = space.region_3d
    return {"persp": rv3d.view_perspective, "loc": rv3d.view_location.copy(), "rot": rv3d.view_rotation.copy(),
            "dist": rv3d.view_distance, "zoom": rv3d.view_camera_zoom, "offset": tuple(rv3d.view_camera_offset),
            "axis": _view_axis_of(rv3d), "lock_camera": space.lock_camera, "lock_object": space.lock_object,
            "lock_cursor": space.lock_cursor}


def _view_state_restore(context, win, area, region, space, st):
    rv3d = space.region_3d
    try:
        if st["axis"] is not None:
            with context.temp_override(window=win, area=area, region=region, space_data=space):
                bpy.ops.view3d.view_axis(type=st["axis"])
        rv3d.view_perspective = st["persp"]
        rv3d.view_location = st["loc"]
        if st["axis"] is None:     # an axis view has its exact rotation from view_axis, writing it back normalises the last bits
            rv3d.view_rotation = st["rot"]
        rv3d.view_distance = st["dist"]
        rv3d.view_camera_zoom = st["zoom"]
        rv3d.view_camera_offset = st["offset"]
        space.lock_camera = st["lock_camera"]
        space.lock_object = st["lock_object"]
        space.lock_cursor = st["lock_cursor"]
    except Exception as e:   # the view is restored as far as it goes, the pull itself is not failed by it
        print("viewport restore:", e)


# What the last viewport_pixels() call used: "VIEW3D" (a 3D View's own shading) or "SCENE" (no 3D View: the scene's
# own viewport shading). Tests and the report text read it.
last_view_source = None


def viewport_pixels(context, tmp_name="bfa_spike_view"):
    """Viewport snapshot through the camera, the way the user sees the 3D View: its shading mode (Solid, Material
    Preview, Rendered) and shading settings, overlays off (what Render > Viewport Render does).

    BFA - paint layers: the first version called ``render.opengl(view_context=False)`` whenever the button was
    pressed outside a 3D View, which is always the case from the Image Editor. That draws with the scene's default
    solid shading, so the snapshot ignored the shading mode of the viewport (pixel test: Material Preview and Rendered
    gave the same grey picture as Solid). Now the 3D View is looked up (``pick_view3d``) and the operator runs in its
    context. If the view is not in camera view it is switched to the camera for the snapshot and put back; the
    view's own camera lock settings stay as they are. Without any 3D View the old scene-settings path is used."""
    global last_view_source
    scene = context.scene
    picked = pick_view3d(context)
    try:
        if picked is None:
            last_view_source = "SCENE"
            bpy.ops.render.opengl(write_still=False, view_context=False)
        else:
            win, area, region, space = picked
            rv3d = space.region_3d
            saved = _view_state_save(space)
            last_view_source = "VIEW3D"
            try:
                if rv3d.view_perspective != 'CAMERA':
                    rv3d.view_perspective = 'CAMERA'
                with context.temp_override(window=win, area=area, region=region, space_data=space):
                    bpy.ops.render.opengl(write_still=False, view_context=True)
            finally:
                # Always, also when the render fails: the user's 3D View is exactly as it was.
                _view_state_restore(context, win, area, region, space, saved)
    except RuntimeError as e:        # background mode: "no opengl context"
        print("viewport snapshot failed:", e)
        return None
    return composited_pixels(scene, tmp_name)
