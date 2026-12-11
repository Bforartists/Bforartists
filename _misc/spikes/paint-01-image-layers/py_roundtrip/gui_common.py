# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike test helpers for the windowed tests r6 / r7 / r8
"""Shared harness of the windowed Paint Over tests. Run a test with

    bforartists.exe --factory-startup --enable-event-simulate --python <test>.py     (windowed, quits itself)

It builds on proto/pcommon.py (the harness of the layer undo tests: generator steps run from a timer, real
``ed.undo`` / ``ed.redo`` through a context override of an Image Editor area, real brush strokes through
``paint.image_paint``, undo stack dump) and adds: a window with a 3D View and an Image Editor, the demo scene, the
Paint Over add-ons, and ``snapshot`` / ``diff_snapshots`` that capture everything a Paint Over button can touch
(objects, data blocks, camera backgrounds, compositor, layer stacks and every layer's pixels).
"""
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PL = os.path.dirname(HERE)
# BFA_LAYERS_DIR: another copy of the Layers add-on folder (e.g. a git archive of HEAD while it is being rewritten)
for p in (HERE, os.environ.get("BFA_LAYERS_DIR", os.path.join(PL, "py_layers")), os.path.join(PL, "proto")):
    if p not in sys.path:
        sys.path.insert(0, p)

import bpy                      # noqa: E402
import numpy as np              # noqa: E402

import pcommon                  # noqa: E402
from pcommon import S, ctx, run_gen, stroke, setup_paint_brush, undo_step_count, pix   # noqa: E402,F401
if os.environ.get("BFA_LAYERS_DIR"):      # pcommon put the working copy of the Layers add-on first: take the override back to the front
    sys.path.insert(0, os.environ["BFA_LAYERS_DIR"])

import bfa_paint_layers_spike as layers_addon                    # noqa: E402
import bfa_paint_roundtrip_spike as spike                        # noqa: E402
from bfa_paint_roundtrip_spike import stack_min, sync, ui, planes_gn   # noqa: E402,F401
import layer_test_util as tl                                     # noqa: E402,F401

TMP = r"D:\bfa_wt\paint-spike\tmp_join"
os.makedirs(TMP, exist_ok=True)


class Test(pcommon.Test):
    def __init__(self, name):
        super().__init__(name)
        self.out = os.path.join(TMP, "%s.txt" % name)
        open(self.out, "w").close()


def register_addons():
    for addon in (layers_addon, spike):
        try:
            addon.unregister()
        except Exception:
            pass
        addon.register()


def setup_window():
    """A workspace with a 3D View; the Outliner area becomes the Image Editor (sidebar open, paint mode)."""
    win = bpy.context.window_manager.windows[0]
    ws = next(w for w in bpy.data.workspaces if w.name == "Layout")
    win.workspace = ws
    return win


def find_areas():
    win = bpy.context.window_manager.windows[0]
    v3 = max((a for a in win.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)
    other = max((a for a in win.screen.areas if a.type in {'OUTLINER', 'PROPERTIES', 'TIMELINE', 'IMAGE_EDITOR'}),
                key=lambda a: a.width * a.height)
    other.type = 'IMAGE_EDITOR'
    S.update(win=win, area=other, space=other.spaces.active, v3=v3,
             region=next(r for r in other.regions if r.type == 'WINDOW'),
             v3region=next(r for r in v3.regions if r.type == 'WINDOW'))
    other.spaces.active.mode = 'PAINT'
    other.spaces.active.show_region_ui = True
    return win, other, v3


def ctx3d():
    return bpy.context.temp_override(window=S["win"], area=S["v3"], region=S["v3region"])


def build_scene():
    """Demo scene (rcommon.make_scene) in the window's own scene: objects, camera, EEVEE. 480x270."""
    from common import make_scene
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    with ctx3d():
        return make_scene()


# ------------------------------------------------------------------ snapshots

SKIP_IMAGES = {"Render Result", "Viewer Node"}


def _md5(a):
    return hashlib.md5(np.ascontiguousarray(a).tobytes()).hexdigest()[:10]


def snapshot(scene=None, pixels=True):
    """Everything a Paint Over button can touch, as plain comparable values. Refreshes the flat pictures
    first (native, no undo step), so the comparison is not about the lazy refresh."""
    stack_min.refresh()
    s = scene or bpy.context.scene
    st = {}
    st["objects"] = sorted((o.name, o.type, tuple(m.type for m in o.modifiers), o.parent.name if o.parent else "",
                            o.hide_render, o.hide_viewport) for o in bpy.data.objects)
    for coll in ("meshes", "materials", "node_groups", "cameras", "curves", "lights", "worlds"):
        st[coll] = sorted(x.name for x in getattr(bpy.data, coll))
    st["images"] = sorted(i.name for i in bpy.data.images if i.name not in SKIP_IMAGES)
    cam = s.camera
    st["camera"] = cam.name if cam else ""
    st["backgrounds"] = [(b.image.name if b.image else "", round(b.alpha, 4), b.display_depth)
                         for b in cam.data.background_images] if cam else []
    st["camera_data"] = sorted((c.name, bool(c.show_background_images), tuple(sorted(k for k in c.keys())),
                                tuple((b.image.name if b.image else "", bool(b.show_background_image)) for b in c.background_images))
                               for c in bpy.data.cameras)
    st["effects"] = sorted((e.name, bool(e.enable_for_render), bool(e.enable_for_preview)) for e in s.compositor_effects)
    ng = s.compositing_node_group
    st["compositor"] = (sorted(n.name for n in ng.nodes), len(ng.links)) if ng else None
    st["use_compositing"] = bool(s.render.use_compositing)
    stacks = {}
    for flat in stack_min.all_stacks():
        layers = []
        for i in range(stack_min.layer_count(flat)):
            L = stack_min.layer(flat, i)
            img = L["image"]
            layers.append((img.name if img else "", L["name"], int(L["visible"]), int(L["locked"]),
                           round(float(L["opacity"]), 5), int(L["blend"]), int(L["reference"]),
                           _md5(pix(img)) if (pixels and img) else "",
                           round(float(sync.layer_override(L)), 5)))
        stacks[flat.name] = {"active": int(flat["bfa_paint"]["active"]), "layers": layers,
                             "options": (bool(flat.bfa_paint_over.visible_in_3d), bool(flat.bfa_paint_over.follow_camera),
                                         flat.bfa_paint_over.shading, flat.get(sync.HIDDEN_COMP)),
                             "flat": _md5(pix(flat)) if pixels else "",
                             "depth_settings": tuple(round(float(flat.get(k, -1)), 5) for k in (sync.NEAR, sync.FAR, sync.BIAS))}
    st["stacks"] = stacks
    planes = {}
    for ob in bpy.data.objects:
        if ob.get(spike.PLANE_PROP) and ob.type == 'MESH' and ob.get(spike.planes_drivers.PLANE_METHOD) == 'NODES':
            a = ob.data.attributes.get("bfa_depth")
            planes[ob.name] = [round(d.value, 4) for d in a.data] if a is not None else None
    st["plane_depths"] = planes
    return st


def diff_snapshots(got, exp):
    """List of readable differences between two snapshots (empty = identical)."""
    out = []
    for k in exp:
        if got.get(k) == exp[k]:
            continue
        a, b = got.get(k), exp[k]
        if isinstance(a, list) and isinstance(b, list):
            out.append("%s: only now %s, only before %s" % (k, [x for x in a if x not in b][:4], [x for x in b if x not in a][:4]))
        elif isinstance(a, dict) and isinstance(b, dict):
            for kk in sorted(set(a) | set(b)):
                if a.get(kk) != b.get(kk):
                    out.append("%s[%s]: now %s, before %s" % (k, kk, str(a.get(kk))[:200], str(b.get(kk))[:200]))
        else:
            out.append("%s: now %s, before %s" % (k, str(a)[:200], str(b)[:200]))
    return out


def lazy_flat_errors(timeout=3.0):
    """Generator (`errs = yield from lazy_flat_errors()`): the check that does NOT call refresh. Waits for the
    native lazy refresh (poll `check_only`), then compares the stored picture of every layered image with the
    independent numpy blend of its layers (pcommon.reference_flat; layers placed by whole pixel offsets only,
    other stacks are skipped). Returns a list of problems, empty = the flat caught up by itself and is right."""
    ok = yield from pcommon.wait_not_stale(timeout)
    errs = [] if ok else ["a flat was still out of date after %.0f s: the lazy refresh did not run" % timeout]
    for flat in stack_min.all_stacks():
        d = pcommon.describe(flat)
        if any(t[9] != 1.0 or t[10] != 0 or t[7] != int(t[7]) or t[8] != int(t[8]) or bpy.data.images.get(t[0]) is None
               for t in d["layers"]):
            continue
        ref = pcommon.reference_flat(flat, is_float=flat.is_float)
        tol = 2e-4 if flat.is_float else 1.5 / 255
        diff = np.abs(pix(flat).astype(np.float64) - ref).max(axis=2)
        n = int((diff > tol).sum())
        if n:
            errs.append("%s: stored flat differs from the numpy blend of its layers in %d px (max %.5f)" % (flat.name, n, float(diff.max())))
    return errs


def undo():
    with ctx():
        return bpy.ops.ed.undo()


def redo():
    with ctx():
        return bpy.ops.ed.redo()


def undo_push(msg):
    with ctx():
        return bpy.ops.ed.undo_push(message=msg)


def over(fn, **kw):
    """Call an operator the way a button does: with the Image Editor area as context and, like the UI, with
    the undo push (a script call of bpy.ops without ``undo=True`` pushes NO step for a Python operator with the
    UNDO flag; changes made that way sit outside the undo stack and undo can crash or lose them)."""
    with ctx():
        return fn('EXEC_DEFAULT', True, **kw)


def sleep_until(pred, timeout=3.0, step=0.05):
    """Generator helper: yield from sleep_until(...) waits until pred() or the timeout, returns the time waited."""
    t = 0.0
    while t < timeout and not pred():
        yield step
        t += step
    return t


def ctx_region(area, region_type):
    """Context override with a given region of an area (HEADER, TOOLS, UI, WINDOW): the context a button of that
    region gives its operator."""
    return bpy.context.temp_override(window=S["win"], area=area, region=next(r for r in area.regions if r.type == region_type))


def undo_case(T, label, action, prep=None, max_steps=1, changes=True, settle=0.45, expect_steps=None):
    """Generator (``yield from undo_case(...)``): prep (not measured), action, then undo until the snapshot equals the
    one from before, redo the same number of times, undo again. Returns the number of undo steps the action took.
    Checks: the stored flat is current without a refresh call, undo restores everything, at most ``max_steps`` steps
    (or exactly ``expect_steps``), redo restores everything."""
    import time
    if prep is not None:
        prep()
        yield 0.3
    undo_push("before " + label)
    yield 0.1
    s0 = snapshot()
    try:
        action()
    except RuntimeError as e:
        T.check(label + ": runs", False, str(e).strip().splitlines()[-1][:200])
        return -1
    yield settle
    errs = yield from lazy_flat_errors()
    T.check(label + ": stored flat is current without a refresh call", not errs, "; ".join(errs[:2]))
    s1 = snapshot()
    d = diff_snapshots(s1, s0)
    if changes:
        T.check(label + ": button changes something", bool(d), "%d differences, e.g. %s" % (len(d), d[:1]))
    k = 0
    leftovers = None
    while k < 12:
        undo()
        k += 1
        yield 0.15
        leftovers = diff_snapshots(snapshot(), s0)
        if not leftovers:
            break
    T.check(label + ": undo restores everything (%d Ctrl+Z)" % k, not leftovers, "; ".join(leftovers[:3]))
    if expect_steps is not None:
        T.check(label + ": takes exactly %d undo step(s)" % expect_steps, k == expect_steps, "needed %d" % k)
    else:
        T.check(label + ": needs at most %d undo step(s)" % max_steps, k <= max_steps, "needed %d" % k)
    for _ in range(k):
        redo()
        yield 0.15
    d2 = diff_snapshots(snapshot(), s1)
    T.check(label + ": redo restores everything (%d Ctrl+Shift+Z)" % k, not d2, "; ".join(d2[:3]))
    for _ in range(k):
        undo()
        yield 0.1
    d3 = diff_snapshots(snapshot(), s0)
    T.check(label + ": back at the start for the next case", not d3, "; ".join(d3[:2]))
    return k
