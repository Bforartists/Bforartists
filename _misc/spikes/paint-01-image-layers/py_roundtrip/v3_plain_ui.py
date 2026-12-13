# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Round 8 point 6 (windowed): layer-only interface is hidden by poll on a plain image or no image.
# For each Image Editor mode (VIEW, PAINT, UV, MASK) and each image (none, plain, layered): which panels of the tabs
# "Layers" (sidebar) and "Layer" (tool shelf) poll true, whether a tab would be empty, and screenshots of the same editor
# going layered -> plain -> layered, with a second Image Editor.
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui_common import *      # noqa: E402,F401,F403

T = Test("v3_plain_ui")


def layer_panels():
    out = []
    for c in bpy.types.Panel.__subclasses__():
        if getattr(c, "bl_space_type", "") == 'IMAGE_EDITOR' and getattr(c, "bl_category", "") in ("Layers", "Layer") \
                and getattr(c, "bl_region_type", "") in ('UI', 'TOOLS') and not getattr(c, "bl_parent_id", ""):
            out.append(c)
    return out


def polled(sd_mode, ui_mode):
    res = {}
    with ctx():
        for c in layer_panels():
            try:
                res[c.__name__] = bool(c.poll(bpy.context)) if hasattr(c, "poll") else True
            except Exception as e:
                res[c.__name__] = "ERR %s" % e
    return res


def header_menu_present(img_kind):
    """Draw the editor menus into a fake layout is not possible: ask the slot functions instead."""
    from bl_ui import bfa_image_layers_hooks as hooks
    from bfa_paint_layers_spike import ui as lui
    with ctx():
        return {"Layer menu": lui._slot_editor_menus_would_draw(bpy.context) if hasattr(lui, "_slot_editor_menus_would_draw") else None}


def gen():
    win, ie, v3 = yield from setup_ui_window()
    sd = S["space"]
    plain = bpy.data.images.new("plain_pic", 256, 256)
    layered = bpy.data.images.new("lay_src", 256, 256)
    with ctx():
        sd.image = layered
        bpy.ops.image.bfa_make_layered(image=layered.name)
    flat = layered
    yield 0.5
    kinds = {"none": None, "plain": plain, "layered": flat}
    for mode in ('VIEW', 'PAINT', 'UV', 'MASK'):
        ui_mode = mode
        # Fix round 8 (item 16): the real way to reach the UV editor mode is `SpaceImageEditor.mode` (the enum of the editor
        # itself: VIEW, PAINT, MASK, UV), not `ui_mode` (which has no 'UV' item and raised a TypeError that was swallowed, so the
        # UV row of the matrix was never tested). The mode is asserted, an error is not hidden.
        sd.mode = mode
        T.check("the editor is in mode %s" % mode, sd.mode == mode, sd.mode)
        for kind, img in kinds.items():
            sd.image = img
            yield 0.2
            res = polled(mode, ui_mode)
            on = sorted(k for k, v in res.items() if v is True)
            errs = [k for k, v in res.items() if isinstance(v, str)]
            by_cat = {}
            for c in layer_panels():
                by_cat.setdefault((c.bl_region_type, c.bl_category), []).append(res.get(c.__name__))
            empties = [k for k, v in by_cat.items() if not any(x is True for x in v)]
            print("MATRIX mode=%-5s image=%-8s tabs_with_panels=%s panels_true=%d" % (mode, kind, sorted(k for k in by_cat if k not in empties), len(on)))
            T.check("mode %s / %s: no poll error" % (mode, kind), not errs, str(errs))
            if kind != "layered" and mode in ('VIEW', 'PAINT'):
                # the paint over settings panel and the layers tab: nothing but the popover-related stays
                T.check("mode %s / %s: no Layers or Layer tab panel polls true (%s)" % (mode, kind, on), not on)
            if kind == "layered" and mode in ('VIEW', 'PAINT'):
                T.check("mode %s / layered: Layers and Layer tab panels show (%s)" % (mode, on), len(on) >= 3)
    # screenshots: same editor layered -> plain -> layered; the sidebar active tab falls back
    sd.mode = 'PAINT'
    sd.show_region_ui = True
    sd.image = flat
    yield 0.6
    shot("v3_a_layered.png", box=(0, 0, ie.width + ie.x, ie.height + ie.y))
    sd.image = plain
    yield 0.6
    shot("v3_b_plain.png", box=(0, 0, ie.width + ie.x, ie.height + ie.y))
    sd.image = None
    yield 0.6
    shot("v3_c_none.png", box=(0, 0, ie.width + ie.x, ie.height + ie.y))
    sd.image = flat
    yield 0.6
    shot("v3_d_layered_again.png", box=(0, 0, ie.width + ie.x, ie.height + ie.y))


run_gen(T, gen)
