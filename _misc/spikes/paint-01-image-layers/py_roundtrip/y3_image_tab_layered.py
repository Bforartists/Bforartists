# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Round 14, Part A (windowed): the Image tab of the sidebar for a LAYERED image shows the painting, not its flat.
#  - plain image: the upstream block (Source, ... the template_image buttons) is there, unchanged;
#  - layered image: NO upstream Source / generated Type / Float Buffer / size buttons; instead Color Space and View as Render of the
#    painting (found by button rectangles, `image.bfa_ui_rects`) and the operators Save Layered Image / Save Layered Image As;
#  - the readout lines (labels are no buttons, so they cannot be found by rectangle): the slot function is called with a recording
#    layout and the label texts are compared with the image (size, type, layer count with groups, saved .ora file or "Not saved ...");
#  - the other panels of the Image tab (Render Slots, UDIM Tiles) do not show for a layered image: listed from their polls;
#  - screenshot tmp_ui\shots\image_tab_layered.png at UI scale 1.0 (looked at by the author).
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui_common import *      # noqa: E402,F401,F403

T = Test("y3_image_tab_layered")


class Rec:
    """A layout that records what is drawn: label texts, props and operators, in order, through nested rows / columns / splits."""
    def __init__(self, log=None):
        self.log = log if log is not None else []

    def __setattr__(self, k, v):
        object.__setattr__(self, k, v)

    def _child(self, *a, **k):
        return Rec(self.log)

    row = column = split = box = _child

    def label(self, text="", **k):
        self.log.append(("label", text))

    def prop(self, data, name, text=None, **k):
        self.log.append(("prop", name, text))

    def operator(self, idname, text="", icon='NONE', **k):
        self.log.append(("operator", idname, text, icon))
        return type("P", (), {})()

    def separator(self, **k):
        self.log.append(("separator",))

    def template_image(self, *a, **k):
        self.log.append(("template_image",))


def gen():
    win, ie, v3 = yield from setup_ui_window()
    sd = S["space"]
    bpy.context.preferences.view.ui_scale = 1.0
    plain = bpy.data.images.new("plain_img", 160, 120, alpha=True)
    lay = bpy.data.images.new("lay_img", 128, 96, alpha=True)
    with ctx():
        bpy.ops.image.bfa_make_layered(image=lay.name)
        bpy.ops.image.bfa_layer_new(image=lay.name)
        bpy.ops.image.bfa_layer_group_new(image=lay.name)
    sd.image = plain
    sd.mode = 'VIEW'
    sd.show_region_ui = True
    ie.tag_redraw()
    yield 0.6
    ui_r = next(r for r in ie.regions if r.type == 'UI')
    ui_r.active_panel_category = "Image"
    ie.tag_redraw()
    yield 0.8
    rects = button_rects(ie, 'UI')
    T.log("INFO plain image buttons: %s" % [(r.label, r.prop) for r in rects])
    T.check("plain image: the upstream Source button is there (template_image, unchanged)", find_rect(rects, prop="source") is not None)
    T.check("plain image: no Save Layered button, no painting Color Space", find_rect(rects, label="Save Layered Image") is None and find_rect(rects, prop="colorspace") is None)
    shot("image_tab_plain.png", box=(ui_r.x - 10, ie.y, ie.x + ie.width, ie.y + ie.height))

    # ---- the layered image, no saved file
    sd.image = lay
    ie.tag_redraw()
    yield 0.8
    rects = button_rects(ie, 'UI')
    T.log("INFO layered image buttons: %s" % [(r.label, r.prop) for r in rects])
    upstream = [p for p in ("source", "generated_type", "use_generated_float", "generated_width", "generated_height", "filepath", "alpha_mode", "use_half_precision")
                if find_rect(rects, prop=p) is not None]
    T.check("layered image: none of the flat's own settings is drawn (%s)" % (upstream or "none of source, generated type, size, Float Buffer, alpha"), not upstream)
    cs = find_rect(rects, prop="colorspace")
    vr = find_rect(rects, prop="view_as_render")
    T.check("layered image: Color Space and View as Render of the painting are there, checkbox left of its label", cs is not None and vr is not None and vr.x0 <= cs.x0 + 4, "%s %s" % (cs, vr))
    sv = find_rect(rects, label="Save Layered Image")
    sva = find_rect(rects, label="Save Layered Image As...")
    T.check("layered image: Save Layered Image and Save Layered Image As... are buttons", sv is not None and sva is not None, "%s %s" % (sv, sva))
    T.check("layered image: no Save / Discard row of the flat", find_rect(rects, label="Save") is None and find_rect(rects, label="Discard") is None)
    shot("image_tab_layered.png", box=(ui_r.x - 10, ie.y, ie.x + ie.width, ie.y + ie.height))
    # the colour settings really edit the painting (one step, flat and layers)
    n0 = len([i for i in bpy.data.images if i.use_view_as_render])
    yield from click(vr.x0 + 8, vr.cy)
    yield 0.6
    T.check("View as Render ticked in the Image tab: the flat and every layer image have it (%d images)" % len([i for i in bpy.data.images if i.use_view_as_render]),
            lay.use_view_as_render and all(l.image.use_view_as_render for l in lay.bfa_layers.layers if l.image))
    undo()
    yield 0.4

    # ---- the readout lines, through the slot function with a recording layout (called in the context of the Image Editor)
    from bfa_paint_layers_spike import ui as layers_ui

    def readout(image):
        sd.image = bpy.data.images[image]
        rec = Rec()
        with ctx():
            claimed = layers_ui._slot_image_properties(rec, bpy.context)
        return claimed, rec

    claimed, rec = readout("lay_img")
    labels = [e[1] for e in rec.log if e[0] == "label"]
    T.log("INFO readout labels: %s" % labels)
    T.check("slot claims a layered image (returns True)", claimed is True)
    want = ["Size", "128 x 96 px", "Type", "8-bit", "Layers", "2 (1 group)", "Saved as", "Not saved as layered image"]
    T.check("readout (no saved file): %s" % labels, labels == want, "want %s" % want)
    bpy.data.images["lay_img"]["bfa_ora_path"] = "//paintings/a.ora"
    claimed, rec = readout("lay_img")
    labels = [e[1] for e in rec.log if e[0] == "label"]
    T.check("readout with a saved layered file shows its path: %s" % labels[-1:], labels[-1] == "//paintings/a.ora")
    fl = bpy.data.images.new("fl_img", 64, 64, alpha=True, float_buffer=True)
    with ctx():
        bpy.ops.image.bfa_make_layered(image=fl.name)
    claimed, rec = readout("fl_img")
    labels = [e[1] for e in rec.log if e[0] == "label"]
    T.check("readout of a float painting: %s" % labels, labels[1] == "64 x 64 px" and labels[3] == "32-bit float" and labels[5] == "1", labels)
    ops_ = [e for e in rec.log if e[0] == "operator"]
    T.check("the two Save operators carry their icons: %s" % ops_, [(o[1], o[3]) for o in ops_] == [("bfa_pl.save_layered", 'FILE_TICK'), ("bfa_pl.save_layered_as", 'SAVE_AS')])
    claimed, rec = readout("plain_img")
    T.check("slot returns nothing for a plain image (the upstream block is drawn)", not claimed and rec.log == [])
    sd.image = bpy.data.images["lay_img"]
    ie.tag_redraw()
    yield 0.5
    # ---- the other panels of the tab
    import bl_ui.space_image as si
    ctxd = bpy.context
    with ctx():
        polls = {n: bool(getattr(si, n).poll(bpy.context)) for n in ("IMAGE_PT_image_properties", "IMAGE_PT_render_slots", "IMAGE_PT_udim_tiles")}
    T.log("INFO polls of the Image tab panels for the layered image: %s" % polls)
    T.check("Image tab of a layered image: the Image panel only (Render Slots and UDIM Tiles do not poll: %s)" % polls,
            polls["IMAGE_PT_image_properties"] and not polls["IMAGE_PT_render_slots"] and not polls["IMAGE_PT_udim_tiles"])


run_gen(T, gen)
