# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Fix round 8 helpers (from the reviewer's r8.py): pcommon with the output in BFA_TEST_OUT (default tmp_fix8\out next to the
# worktree), plus the selection / transform helpers and the `layer_info` reader of the targets the transform works on.
import os, sys, math
OUT = os.environ.get("BFA_TEST_OUT", r"D:\bfa_wt\paint-spike\tmp_fix8\out")
os.makedirs(OUT, exist_ok=True)
os.environ["BFA_LAYERS_LOG"] = os.path.join(OUT, "oplog_%d.txt" % os.getpid())
P = os.path.dirname(os.path.abspath(__file__))
if P not in sys.path:
    sys.path.insert(0, P)
import pcommon
pcommon.TMP = OUT
from pcommon import *  # noqa
import bpy

W, H = 64, 48
NAMES = "ABCDEFG"


def fl(name="flat"):
    return bpy.data.images[name]


def LS(name="flat"):
    return fl(name).bfa_layers.layers


def vals(i, name="flat"):
    l = LS(name)[i]
    return dict(ox=round(l.offset[0], 4), oy=round(l.offset[1], 4), s=round(l.scale[0], 5), sy=round(l.scale[1], 5),
                r=round(l.rotation, 5), size=tuple(l.image.size) if l.image else None,
                img=l.image.name if l.image else None)


def fresh(n=4, name="flat", w=W, h=H, clear=True):
    """flat + n layers (A bottom ...), every layer canvas-sized with random content."""
    if clear:
        for im in list(bpy.data.images):
            bpy.data.images.remove(im)
    flat = make_img(name, w, h)
    set_pix(flat, gradient(w, h))
    op("bfa_make_layered", name)
    for i in range(n - 1):
        op("bfa_layer_new", name)
    for i, l in enumerate(LS(name)):
        l.name = NAMES[i]
        if l.image:
            set_pix(l.image, random_layer(w, h, 100 + i))
    refresh()
    S["space"].image = fl(name)
    return flat


def sel(idx, active=None, name="flat"):
    for i, l in enumerate(LS(name)):
        l.select = i in idx
    fl(name).bfa_layers.active_index = idx[-1] if active is None else active


def setl(i, name="flat", **kw):
    return op("bfa_layer_set", name, index=i, **kw)


def names():
    path = os.environ["BFA_LAYERS_LOG"]
    with ctx():
        bpy.ops.image.bfa_undo_dump(tag="names", filepath=path)
    lines = open(path).read().splitlines()
    start = max(i for i, l in enumerate(lines) if l.startswith("UNDODUMP"))
    return [l.split(" name=")[-1] + ("*" if " active=1 " in l else "") for l in lines[start + 1:]
            if l.startswith("UNDOSTEP") and " skip=0 " in l]


def dump_lines():
    path = os.environ["BFA_LAYERS_LOG"]
    with ctx():
        bpy.ops.image.bfa_undo_dump(tag="d", filepath=path)
    lines = open(path).read().splitlines()
    start = max(i for i, l in enumerate(lines) if l.startswith("UNDODUMP"))
    return lines[start:]


def xf(fn, **kw):
    try:
        with ctx():
            return str(fn('EXEC_DEFAULT', True, **kw)), ""
    except RuntimeError as e:
        return "ERR", str(e)


def call(fn, **kw):
    try:
        with ctx():
            return str(fn(**kw)), ""
    except RuntimeError as e:
        return "ERR", str(e)


def hsh(img):
    import hashlib
    return hashlib.md5(pix(img).tobytes()).hexdigest()[:10] if img else None


def colstate(name="flat"):
    out = {}
    f = fl(name)
    ims = [f] + [l.image for l in LS(name) if l.image]
    for im in ims:
        out[im.name] = (im.colorspace_settings.name, im.alpha_mode, im.use_view_as_render)
    return out


def layer_info(tag="info"):
    """The targets / box / pivot / cage the layer tools work on (operator image.bfa_layer_info), parsed. Needs the editor's
    context (ctx()) and a drawn region for the cage."""
    path = os.path.join(OUT, "layer_info_%d_%s.txt" % (os.getpid(), tag))
    with ctx():
        bpy.ops.image.bfa_layer_info(filepath=path)
    d = {}
    lines = open(path).read().splitlines()
    d["targets"] = [int(x) for x in lines[0].split("targets=")[1].split(",") if x]
    d["targets_ok"] = lines[0].split()[0] == "targets_ok=1"
    b = lines[1].split("=")[1].split()
    d["has_bounds"] = b[0] == "1"
    d["bounds"] = tuple(float(x) for x in b[1:5])
    p = lines[2].split("=")[1].split()
    d["has_pivot"] = p[0] == "1"
    d["pivot"] = tuple(float(x) for x in p[1:3])
    c = dict(kv.split("=") for kv in lines[3].split())
    d["cage"] = c["cage"] == "1"
    d["cage_index"] = int(c["index"])
    d["cage_multi"] = c["multi"] == "1"
    d["cage_hidden"] = c["hidden"] == "1"
    return d
