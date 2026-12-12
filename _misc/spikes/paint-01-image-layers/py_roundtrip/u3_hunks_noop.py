# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike test (windowed): the BFA paint layers hunks of bl_ui/space_image.py are a NO-OP while the slots are empty.
"""The hunks of ``scripts/startup/bl_ui/space_image.py`` (the files this prototype touches in bl_ui; the tool list of
space_toolsystem_toolbar.py only adds two entries that `layer_tools(context)` leaves empty for a plain image) are proved
a no-op BY CONSTRUCTION, not by pixels: the reference is the very same file with every ``# BFA - paint layers`` block cut out
(and the two conditions it widens put back), loaded as a second module. Both copies draw the Image menu, the editor
menus, the header, the tool header's transform template and the 2D Cursor panel into a recording layout (every call and its
arguments are recorded) for: no image, a plain image in View / Paint mode, a plain image in UV edit and in Mask mode, and a
layered image with the add-ons OFF (slots empty). The recordings must be equal, except where the hunk is meant to act: a
LAYERED image shows the pivot menu and the 2D Cursor panel in View / Paint mode (native feature, no add-on needed).

WHAT THIS DOES NOT PROVE: the C++ hunks (transform, gizmo, overlay, undo, window manager), the tool list items of
space_toolsystem_toolbar.py (two entries that `layer_tools(context)` leaves empty for a plain image, not drawn here), and
`bl_ui/__init__.py` (registers the Scene properties: no drawing). Only the drawing of `bl_ui/space_image.py`.

    bforartists.exe --factory-startup --enable-event-simulate --python u3_hunks_noop.py"""
import importlib.util, os, re, sys, types
sys.path.insert(0, r"D:\bfa_wt\paint-spike\src\_misc\spikes\paint-01-image-layers\proto")
import pcommon
from pcommon import *

T = Test("u3_hunks_noop")
UI = None


def strip_hunks(text):
    """The file without its paint layers hunks (a hunk = the line with `BFA - paint layers` up to `BFA - end`)."""
    lines = text.split("\n")
    out, skip = [], False
    n_hunks = 0
    for ln in lines:
        if "BFA - paint layers" in ln and "# BFA - end" not in ln and not skip:
            skip = True
            n_hunks += 1
            continue
        if skip:
            if "# BFA - end" in ln:
                skip = False
            continue
        out.append(ln)
    s = "\n".join(out)
    # the two conditions a hunk widens are put back to the upstream text; each replacement must really happen once,
    # or the reference would silently still contain a hunk
    for a, b in (("if show_uvedit or show_layer_pivot:", "if show_uvedit:"),
                 ("sima.show_uvedit or sima.show_maskedit or show_layer_cursor", "sima.show_uvedit or sima.show_maskedit")):
        assert s.count(a) == 1, "strip_hunks: %r found %d times" % (a, s.count(a))
        s = s.replace(a, b)
    assert not skip and n_hunks >= 6, "strip_hunks: %d hunks found, an open hunk %s" % (n_hunks, skip)
    assert "show_layer_pivot" not in s and "show_layer_cursor" not in s and "_bfa_layer_hooks.draw" not in s, \
        "strip_hunks: the reference still contains a hunk"
    return s


def load_module(name, text):
    mod = types.ModuleType(name)
    mod.__file__ = name + ".py"
    mod.__package__ = "bl_ui"
    exec(compile(text, name, "exec"), mod.__dict__)
    return mod


class Rec:
    """Records every call made on a layout (name, args, keyword arguments) and returns another recorder."""

    def __init__(self, log=None, path=""):
        object.__setattr__(self, "_log", log if log is not None else [])
        object.__setattr__(self, "_path", path)

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return Rec(self._log, self._path + "." + name)

    def __setattr__(self, name, value):
        self._log.append(("set", self._path + "." + name, repr(value)))

    def __call__(self, *a, **k):
        self._log.append(("call", self._path, repr(a), repr(sorted(k.items()))))
        return Rec(self._log, self._path + "()")

    def __iter__(self):
        return iter(())

    def __bool__(self):
        return True


class Proxy:
    """Stands in for the panel / header instance: `self.layout` is the recorder, other attributes of the class (the
    static helpers and the methods the draw functions call on `self`) are the class's own."""

    def __init__(self, cls, layout):
        self._cls = cls
        self.layout = layout
        self.bl_label = getattr(cls, "bl_label", "")

    def __getattr__(self, name):
        v = getattr(self._cls, name)
        if isinstance(v, types.FunctionType):
            return types.MethodType(v, self)
        return v


def record(cls, context, method="draw"):
    log = []
    try:
        with ctx():
            getattr(Proxy(cls, Rec(log, "layout")), method)(bpy.context)
    except Exception as e:
        log.append(("exception", type(e).__name__, str(e)[:80]))
    return log


def gen():
    global UI
    import bl_ui.space_image as cur
    path = cur.__file__
    ref = load_module("bl_ui.space_image_noop_ref", strip_hunks(open(path, encoding="utf-8").read()))
    from bl_ui import bfa_image_layers_hooks as hooks
    T.check("every hook slot is empty (no add-on loaded)", hooks.is_empty())
    sp = setup_editor('VIEW', ui=False)
    yield 0.5
    plain = bpy.data.images.new("plain_noop", 64, 64)
    layered = make_img("layered_noop", 64, 64)
    set_pix(layered, gradient(64, 64))
    op("bfa_make_layered", "layered_noop")        # native operator, no add-on
    T.check("the layered image is layered (native)", layered.bfa_layers.is_layered)
    with ctx():
        bpy.ops.mesh.primitive_cube_add()
    classes = ("IMAGE_MT_image", "IMAGE_MT_editor_menus", "IMAGE_HT_header", "IMAGE_PT_uv_cursor")
    cases = [("no image", None, 'VIEW', False), ("plain View", plain, 'VIEW', False), ("plain Paint", plain, 'PAINT', False),
             ("plain UV (edit mode)", plain, 'UV', True), ("plain Mask", plain, 'MASK', False)]
    same_all = True
    for label, img, mode, edit in cases:
        if edit:
            with ctx():
                bpy.ops.object.mode_set(mode='EDIT')
        sp.image = img
        sp.mode = mode if mode != 'MASK' else 'MASK'
        yield 0.5
        for cn in classes + ("tool_header",):
            if cn == "tool_header":
                a = record_tool(cur, bpy.context)
                b = record_tool(ref, bpy.context)
            else:
                a = record(getattr(cur, cn), bpy.context)
                b = record(getattr(ref, cn), bpy.context)
            same = a == b and not any(c[0] == "exception" for c in a)
            same_all &= same
            T.check("%s, %s: the drawn layout is the same with the hunks and without them (%d calls)" % (label, cn, len(a)), same,
                    "" if same else "first difference: %s" % str(next(((x, y) for x, y in zip(a, b) if x != y), (len(a), len(b)))))
        if edit:
            with ctx():
                bpy.ops.object.mode_set(mode='OBJECT')
    # a layered image, add-ons off: the Image menu / editor menus / header are the same; the pivot menu and the 2D cursor
    # panel are the native additions
    for mode in ('VIEW', 'PAINT'):
        sp.image = layered
        sp.mode = mode
        yield 0.5
        for cn in ("IMAGE_MT_image", "IMAGE_MT_editor_menus", "IMAGE_HT_header"):
            a = record(getattr(cur, cn), bpy.context)
            b = record(getattr(ref, cn), bpy.context)
            # the one meant difference: the pivot menu of the transform tools (native, no add-on needed)
            a0 = [c for c in a if not (c[0] == "call" and c[1].endswith(".prop") and "pivot_point" in c[2])]
            T.check("layered image %s, add-ons off, %s: the drawn layout is the same, apart from the pivot menu (%d call(s) more)" % (mode, cn, len(a) - len(a0)),
                    a0 == b and len(a) - len(a0) <= 1 and not any(c[0] == "exception" for c in a),
                    "" if a0 == b else str(next(((x, y) for x, y in zip(a0, b) if x != y), (len(a0), len(b)))))
        a = record_tool(cur, bpy.context)
        b = record_tool(ref, bpy.context)
        T.check("layered image %s: the tool header shows the pivot menu (native), a plain image does not" % mode,
                any(c[1].endswith(".prop") and "pivot_point" in c[2] for c in a if c[0] == "call") and
                not any(c[1].endswith(".prop") and "pivot_point" in c[2] for c in b if c[0] == "call"))
    T.done()


def record_tool(mod, context):
    log = []

    class Fake:
        layout = Rec(log, "layout")
    try:
        with ctx():
            mod.IMAGE_HT_header.draw_xform_template(Rec(log, "layout"), bpy.context)
    except Exception as e:
        log.append(("exception", type(e).__name__, str(e)[:80]))
    return log


run_gen(T, gen)
