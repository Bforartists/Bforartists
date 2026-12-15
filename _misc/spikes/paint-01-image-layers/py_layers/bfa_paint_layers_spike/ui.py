# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""The layer controls of the Image Editor, laid out like the Grease Pencil ones.

Where things are (every operator is reachable from the header menu "Layer"; the tool shelf tab "Layer" and the
sidebar mirror it):
- Sidebar tab "Layers": the Layers panel, laid out like the Grease Pencil Layers panel
  (properties_data_grease_pencil.py, DATA_PT_grease_pencil_layers):
      [ layer tree (native template, name left, toggles right) | column: new, delete / group / specials menu / up, down /
        duplicate, merge down ]
      Blend Mode, Opacity (+ rows of other add-ons: ``extra_rows``)
  and the sub-panel "Transform". The panel has no mode poll, so it is identical in View and Paint mode. An image that is
  not layered shows one button, "Convert to Layered Image".
- Header centre: the active layer dropdown (the same panel as a popover), placed like the 3D View's Grease Pencil
  layer dropdown, through the hook slot ``header_centre`` (bl_ui/bfa_image_layers_hooks.py). View and Paint mode.
- Header menu "Layer" (slot ``editor_menus``): New Layer / New Group / Duplicate / Delete / Merge Down, Transform,
  Snap, Add Image as Layer, then what other add-ons add (``layer_menu_extra``: the Paint Over groups).
- Tool shelf tab "Layer": panels Layer, Transform, Snap (+ the Paint Over panels), in the order of the menu. The
  Transform panel is also in the Tools tab, next to the transform tools. Shelf buttons are icon grids of 1, 2, 3
  per row, or text buttons when the shelf is wide (bl_ui/bfa_image_layers_shelf.py).
- Image menu (slots ``image_new``, ``image_open_end``, ``image_save_end``, ``image_edit``): New
  Layered above New, Open (also for .ora), Import / Export OpenRaster, Convert to Layered Image, Flatten to Image.

Panel titles and labels are plain text. Operators and menu entries carry icons, sub-menu entries none.

The layer tree is the native template_bfa_image_layer_tree (interface_template_bfa_image_layer_tree.cc). The buttons
are the native image.bfa_* operators and the values are properties of image.bfa_layers (rna_image_bfa_layers.inc), so
nothing here keeps state. The hook slots are filled in register() and emptied in unregister().

Other add-ons add rows under Opacity through ``extra_rows``: callables ``f(layout, context, flat, layer_image)``
called for the active layer (the Paint Over round trip adds the layer's depth this way), and menu entries through
``layer_menu_extra`` (``f(layout, context)``). Use ``flat.bfa_layers.active`` for the properties of the active layer.
"""
import bpy
from bpy.types import Menu, Operator, Panel

from bl_ui import bfa_image_layers_hooks as hooks
from bl_ui.bfa_image_layers_shelf import OperatorEntry, Separator, draw_entries, tab_category_fix, tab_poll

from . import stack, ops, ora


extra_rows = []
layer_menu_extra = []

# BFA - prototype: stand-in icons (an icons round follows). Wanted: layered image = a double image stack, Paint Over =
# that plus a brush, "to planes" and "remove planes" also carry the layer symbol.
LAYERED_ICON = 'IMAGE_LAYERED'      # BFA - paint layers icon set: the double image stack
CONVERT_ICON = 'IMAGE_LAYER_CONVERT'  # BFA - single image with an arrow to the stack (Convert to Layered Image)


def _op(layout, idname, image, text="", icon='NONE'):
    op = layout.operator(idname, text=text, icon=icon)
    op.image = image.name
    return op


def _shown_image(context):
    return getattr(getattr(context, "space_data", None), "image", None)


def convertible_image(context):
    """The shown image that Convert to Layered Image works on: not layered, has pixels, not a render result or movie."""
    img = _shown_image(context)
    if img is not None and not stack.is_layered(img) and img.size[0] and \
            img.source not in {'TILED', 'VIEWER', 'SEQUENCE', 'MOVIE'} and \
            img.type not in {'RENDER_RESULT', 'COMPOSITING'}:
        return img
    return None


def _layered_shown(context):
    """BFA - paint layers (round 8): True when the Image Editor shows a layered image. Every layer-only control (Layers
    tab and panels, shelf tab "Layer", header menu "Layer", layer dropdown, Flatten, Save Layered) polls on this, so a plain
    image or no image shows none of them: no empty tab, no empty header, no greyed leftovers. What starts layering
    (New Layered, Convert, Import OpenRaster, the Paint Over popover, Image > From 3D) does not poll on it."""
    img = _shown_image(context)
    return img is not None and stack.is_layered(img)


def _is_paint_mode(context):
    sd = context.space_data
    return sd is not None and sd.type == 'IMAGE_EDITOR' and sd.mode != 'UV' and getattr(sd, "ui_mode", 'VIEW') != 'MASK'


# ---------------------------------------------------------------- the operators, as data
# One list per group, used by the Layer menu, the tool shelf panels and the sidebar, so the three always agree
# (same wording, same icons, same order). Icons are stand-ins from the existing set (FINDINGS.md).

def layer_entries():
    return [
        OperatorEntry("image.bfa_layer_new", text="New Layer", icon='ADD'),
        OperatorEntry("image.bfa_layer_group_new", text="New Group", icon='COLLECTION_NEW'),
        OperatorEntry("image.bfa_layer_duplicate", text="Duplicate Layer", icon='DUPLICATE'),
        OperatorEntry("image.bfa_layer_delete", text="Delete Layer", icon='DELETE'),
        OperatorEntry("image.bfa_layer_merge_down", text="Merge Down", icon='MERGE'),
        # BFA - paint layers (round 10): merges the selected layers into the lowest of them (greyed below two selected).
        OperatorEntry("image.bfa_layer_merge_selected", text="Merge Selected", icon='MERGE_AT_FIRST'),
    ]


def transform_entries():
    return [
        OperatorEntry("image.bfa_layer_transform_apply", text="Apply Transform", icon='APPLYALL'),
        OperatorEntry("image.bfa_layer_transform_clear", text="Clear Transform", icon='NODE_TRANSFORM_CLEAR'),
        Separator,
        OperatorEntry("image.bfa_layer_fit", text="Fit to Canvas", icon='IMAGE_LAYER_FIT', props={"mode": 'FIT'}),
        OperatorEntry("image.bfa_layer_fit", text="Fill Canvas", icon='IMAGE_LAYER_FILL', props={"mode": 'FILL'}),
        OperatorEntry("image.bfa_layer_fit", text="Stretch to Canvas", icon='IMAGE_LAYER_STRETCH', props={"mode": 'STRETCH'}),
        OperatorEntry("image.bfa_layer_fit", text="Center on Canvas", icon='IMAGE_LAYER_CENTER', props={"mode": 'CENTER'}),
        Separator,
        OperatorEntry("image.bfa_layer_flip", text="Flip Horizontal", icon='FLIP_X', props={"direction": 'HORIZONTAL'}),
        OperatorEntry("image.bfa_layer_flip", text="Flip Vertical", icon='FLIP_Y', props={"direction": 'VERTICAL'}),
    ]


def snap_entries():
    return [
        OperatorEntry("image.bfa_layer_to_cursor", text="Layer to Cursor", icon='PIVOT_CURSOR'),
        OperatorEntry("image.bfa_layer_cursor_to_layer", text="Cursor to Layer", icon='CURSOR'),
        OperatorEntry("image.bfa_cursor_to_canvas", text="Cursor to Canvas Center", icon='CURSORTOCENTER',
                      props={"target": 'CENTER'}),
        OperatorEntry("image.bfa_cursor_to_canvas", text="Cursor to Origin", icon='ORIGIN_TO_CURSOR',
                      props={"target": 'ORIGIN'}),
    ]


def add_image_entry():
    return OperatorEntry("bfa_pl.add_image", text="Add Image as Layer", icon='FILE_IMAGE')


def draw_menu_entries(layout, entries):
    """Entries as menu items (text + icon); a Separator becomes a line."""
    for e in entries:
        if e is Separator:
            layout.separator()
        else:
            e.draw(layout, as_icon=False)


# ---------------------------------------------------------------- menus

class IMAGE_MT_bfa_layer_transform(Menu):
    bl_label = "Transform"
    bl_idname = "IMAGE_MT_bfa_layer_transform"

    def draw(self, context):
        draw_menu_entries(self.layout, transform_entries())


class IMAGE_MT_bfa_layer_snap(Menu):
    bl_label = "Snap"
    bl_idname = "IMAGE_MT_bfa_layer_snap"

    def draw(self, context):
        draw_menu_entries(self.layout, snap_entries())


class IMAGE_MT_bfa_layer(Menu):
    """Header menu "Layer": every layer operation, in groups, then the entries other add-ons add (the Paint Over
    groups). Sub-menu entries have no icon, operator entries have one."""
    bl_label = "Layer"
    bl_idname = "IMAGE_MT_bfa_layer"

    def draw(self, context):
        layout = self.layout
        flat = ops.find_flat(context)
        if flat is None:
            img = convertible_image(context)
            if img is not None:
                op = layout.operator("image.bfa_make_layered", text="Convert to Layered Image", icon=CONVERT_ICON)
                op.image = img.name
            else:
                layout.label(text="Open or create a layered image to use layers")
        else:
            draw_menu_entries(layout, layer_entries())
            layout.separator()
            layout.menu("IMAGE_MT_bfa_layer_transform")
            layout.menu("IMAGE_MT_bfa_layer_snap")
            layout.separator()
            add_image_entry().draw(layout, as_icon=False)
        for fn in list(layer_menu_extra):
            layout.separator()
            fn(layout, context)


class BFAPL_MT_layer_specials(Menu):
    """The small dropdown next to the layer list: what the Grease Pencil layer dropdown keeps that this stack has
    (Move to Top / Bottom, Duplicate, Merge Down). Everything else is in the header menu "Layer"."""
    bl_label = "Layer Specials"

    def draw(self, context):
        layout = self.layout
        flat = ops.find_flat(context)
        if flat is None:
            return
        layout.operator("bfa_pl.layer_move_extreme", text="Move to Top", icon='TRIA_UP_BAR').where = 'TOP'
        layout.operator("bfa_pl.layer_move_extreme", text="Move to Bottom", icon='TRIA_DOWN_BAR').where = 'BOTTOM'
        layout.separator()
        _op(layout, "image.bfa_layer_duplicate", flat, text="Duplicate Layer", icon='DUPLICATE')
        _op(layout, "image.bfa_layer_merge_down", flat, text="Merge Down", icon='MERGE')
        _op(layout, "image.bfa_layer_merge_selected", flat, text="Merge Selected", icon='MERGE_AT_FIRST')  # BFA - round 10


class BFAPL_MT_layer_context_menu(Menu):
    """Right click menu of a row of the layer tree: acts on the active layer or group."""
    bl_label = "Paint Layer"

    def draw(self, context):
        layout = self.layout
        layout.operator("image.bfa_layer_duplicate", text="Duplicate Layer", icon='DUPLICATE')
        layout.operator("image.bfa_layer_merge_down", text="Merge Down", icon='MERGE')
        layout.operator("image.bfa_layer_merge_selected", text="Merge Selected", icon='MERGE_AT_FIRST')  # BFA - round 10
        layout.operator("image.bfa_layer_delete", text="Delete Layer", icon='DELETE')


# ---------------------------------------------------------------- the Layers panel (sidebar, header popover)

def draw_layers(layout, context, flat):
    """The whole panel: used by the sidebar panel and the header popover."""
    if flat is None or not stack.is_layered(flat):
        img = convertible_image(context)
        shown = _shown_image(context)
        if img is not None:
            _op(layout, "image.bfa_make_layered", img, text="Convert to Layered Image", icon=CONVERT_ICON)
        elif shown is not None:
            layout.label(text="This image cannot get layers")
        return
    reason = stack.linked_reason(flat)
    if reason:
        layout.label(text=reason)
    layers = flat.bfa_layers

    row = layout.row()
    row.template_bfa_image_layer_tree(flat)

    # The button column, like the Grease Pencil one: add / remove, group, specials, up / down, then Duplicate and
    # Merge Down on the top level too (the user asked for them next to the list).
    col = row.column()
    sub = col.column(align=True)
    _op(sub, "image.bfa_layer_new", flat, icon='ADD')
    _op(sub, "image.bfa_layer_delete", flat, icon='REMOVE')
    sub.separator()
    _op(sub, "image.bfa_layer_group_new", flat, icon='COLLECTION_NEW')
    col.menu("BFAPL_MT_layer_specials", icon='DOWNARROW_HLT', text="")
    sub = col.column(align=True)
    _op(sub, "image.bfa_layer_move", flat, icon='TRIA_UP').direction = 1
    _op(sub, "image.bfa_layer_move", flat, icon='TRIA_DOWN').direction = -1
    col.separator()
    sub = col.column(align=True)
    _op(sub, "image.bfa_layer_duplicate", flat, icon='DUPLICATE')
    _op(sub, "image.bfa_layer_merge_down", flat, icon='MERGE')
    _op(sub, "image.bfa_layer_merge_selected", flat, icon='MERGE_AT_FIRST')  # BFA - round 10 (see FINDINGS: fits at 8 rows)

    act = layers.active
    if act is None:
        return
    layout.use_property_split = True
    layout.use_property_decorate = False
    if not act.is_group:
        layout.prop(act, "blend_mode", text="Blend Mode")
    layout.prop(act, "opacity", text="Opacity", slider=True)
    if extra_rows and not act.is_group:
        for fn in extra_rows:
            fn(layout, context, flat, act.image)


class IMAGE_PT_bfapl_layers(Panel):
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'UI'
    bl_category = "Layers"
    bl_label = "Layers"

    @classmethod
    def poll(cls, context):
        # BFA - paint layers (round 8): layered images only, so the tab "Layers" is gone for a plain image or none.
        return _layered_shown(context)

    def draw(self, context):
        draw_layers(self.layout, context, ops.find_flat(context))


class IMAGE_PT_bfapl_layers_transform(Panel):
    """Sub-section "Transform" of the sidebar Layers panel: the placement of the active layer (the same values as the
    Transform Layer tool settings). The operators are in the header menu and the tool shelf."""
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'UI'
    bl_category = "Layers"
    bl_label = "Transform"
    bl_parent_id = "IMAGE_PT_bfapl_layers"
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        flat = ops.find_flat(context)
        if flat is None or not stack.is_layered(flat):
            return False
        act = flat.bfa_layers.active
        return act is not None and not act.is_group

    def draw(self, context):
        layout = self.layout
        flat = ops.find_flat(context)
        act = flat.bfa_layers.active
        layout.use_property_split = True
        layout.use_property_decorate = False
        col = layout.column(align=True)
        col.prop(act, "offset", index=0, text="Offset X")
        col.prop(act, "offset", index=1, text="Y")
        layout.prop(act, "scale", text="Scale")
        layout.prop(act, "rotation", text="Rotation")


class IMAGE_PT_bfapl_layers_color(Panel):
    """Sub-section "Color" of the sidebar Layers panel (round 12): Color Space and View as Render of the PAINTING,
    applied to the flat and to every layer image together, one undo step. The Image tab shows them for the
    flat only and greys them out (Blender disables that block while the image is dirty, and the flat of a layered image
    always is), so this is where a layered image is set. Only the interpretation of the pixels changes, not their values.
    Fix round 8 (item 8): no Alpha row. The alpha mode did nothing in the layered picture (the flatten and the GPU drawing do
    not read it), so the control was removed rather than left as one that does nothing."""
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'UI'
    bl_category = "Layers"
    bl_label = "Color"
    bl_parent_id = "IMAGE_PT_bfapl_layers"
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        flat = ops.find_flat(context)
        return flat is not None and stack.is_layered(flat)

    def draw(self, context):
        layout = self.layout
        layers = ops.find_flat(context).bfa_layers
        layout.use_property_split = True
        layout.use_property_decorate = False
        layout.prop(layers, "colorspace", text="Color Space")
        layout.use_property_split = False
        layout.prop(layers, "view_as_render", text="View as Render")  # BFA - checkbox floats left of its label


class IMAGE_PT_bfapl_layers_popover(Panel):
    """Same content as the sidebar panel, opened from the header."""
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'HEADER'
    bl_label = "Layers"
    bl_ui_units_x = 14

    def draw(self, context):
        draw_layers(self.layout, context, ops.find_flat(context))


# ---------------------------------------------------------------- tool shelf tab "Layer"

def _active_is_layer(context):
    if not _layered_shown(context):      # BFA - paint layers (round 8): find_flat falls back to another painting, the shown image decides
        return False
    flat = ops.find_flat(context)
    if flat is None or not stack.is_layered(flat):
        return False
    act = flat.bfa_layers.active
    return act is not None and not act.is_group


class IMAGE_PT_bfa_layer_shelf(Panel):
    bl_label = "Layer"
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'TOOLS'
    bl_category = "Layer"
    bl_options = {'HIDE_BG'}

    @classmethod
    def poll(cls, context):
        return tab_poll(context) and _layered_shown(context)     # BFA - paint layers (round 8): no tab on a plain image

    def draw(self, context):
        flat = ops.find_flat(context)
        if flat is None or not stack.is_layered(flat):
            return
        draw_entries(self.layout, context, layer_entries() + [Separator, add_image_entry()])


class IMAGE_PT_bfa_layer_shelf_transform(Panel):
    bl_label = "Transform"
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'TOOLS'
    bl_category = "Layer"
    bl_options = {'HIDE_BG'}

    @classmethod
    def poll(cls, context):
        return tab_poll(context) and _active_is_layer(context)

    def draw(self, context):
        draw_entries(self.layout, context, transform_entries())


class IMAGE_PT_bfa_layer_shelf_snap(Panel):
    bl_label = "Snap"
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'TOOLS'
    bl_category = "Layer"
    bl_options = {'HIDE_BG'}

    @classmethod
    def poll(cls, context):
        return tab_poll(context) and _active_is_layer(context)

    def draw(self, context):
        draw_entries(self.layout, context, snap_entries())


class IMAGE_PT_bfa_layer_tools_transform(Panel):
    """The Transform buttons also sit in the Tools tab, below the Move / Rotate / Scale / Transform tools they go with
    (the user wanted them on the tab where the transform tools live)."""
    bl_label = "Transform"
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'TOOLS'
    bl_category = "Tools"
    bl_options = {'HIDE_BG'}

    @classmethod
    def poll(cls, context):
        return tab_poll(context) and _active_is_layer(context)

    def draw(self, context):
        draw_entries(self.layout, context, transform_entries())


# ---------------------------------------------------------------- hook slot functions

def _slot_editor_menus(layout, context):
    if _is_paint_mode(context) and _layered_shown(context):     # BFA - paint layers (round 8): no "Layer" menu on a plain image
        layout.menu("IMAGE_MT_bfa_layer")


def _slot_header_centre(layout, context):
    """The active layer dropdown, in the middle of the header like the Grease Pencil layer dropdown of the 3D View
    (draw_topbar_grease_pencil_layer_panel): a popover whose button shows the active layer's name, long names clamped."""
    if not _is_paint_mode(context):
        return
    img = _shown_image(context)
    if img is None or not stack.is_layered(img):
        return
    act = img.bfa_layers.active
    name = act.name if act else None
    if name and len(name) > 25:
        name = name[:20] + ".." + name[-3:]
    layout.separator_spacer()
    layout.row().popover(panel="IMAGE_PT_bfapl_layers_popover", text=name or "Layers", icon=LAYERED_ICON)


def _slot_image_new(layout, context):
    op = layout.operator("image.new", text="New Layered", icon=LAYERED_ICON, text_ctxt=bpy.app.translations.contexts.id_image)
    op.bfa_layered = True


def _slot_image_open_end(layout, context):
    layout.operator("bfa_pl.import_ora", text="Import OpenRaster", icon='IMPORT')


def _slot_image_save_end(layout, context):
    # BFA - paint layers (round 8): Save Layered Image / Save Layered Image As... directly under Save / Save As, for a
    # layered image only. They replace the entry "Export OpenRaster" (the operator stays for scripts). The ordinary
    # Save / Save As keep saving the flat picture.
    if _layered_shown(context):
        layout.operator("bfa_pl.save_layered", text="Save Layered Image", icon='FILE_TICK')
        layout.operator("bfa_pl.save_layered_as", text="Save Layered Image As...", icon='SAVE_AS')


def _slot_image_edit(layout, context):
    flat = ops.find_flat(context)
    img = _shown_image(context)
    if flat is not None and img is not None and stack.is_layered(img):
        _op(layout, "image.bfa_layers_bake", flat, text="Flatten to Image", icon='IMAGE_LAYER_FLATTEN')
    else:
        conv = convertible_image(context)
        if conv is not None:
            _op(layout, "image.bfa_make_layered", conv, text="Convert to Layered Image", icon=CONVERT_ICON)


def _readout_row(layout, label, value):
    """One readout line: label right-aligned in the left 30 %, value left-aligned (the look of the property-split rows
    of the Layers panel, without a property behind it)."""
    split = layout.split(factor=0.3)
    left = split.row()
    left.alignment = 'RIGHT'
    left.label(text=label)
    split.label(text=value)


def _slot_image_properties(layout, context):
    """BFA - paint layers (round 14): the Image tab of a LAYERED image shows the painting, not its flat. The flat's own
    Source / Size / Float Buffer / Type / Color block (template_image) is not drawn, since changing any of it would
    resize or blank the flat under its layers. Readout: size, type, layer count, the saved .ora file. Options: Color Space and
    View as Render of the painting (applied to the flat and every layer image, one undo step) and the two Save Layered
    operators. Returns True (a claim: IMAGE_PT_image_properties skips template_image); a plain image returns nothing."""
    img = _shown_image(context)
    if img is None or not stack.is_layered(img):
        return False
    layers = img.bfa_layers
    entries = list(layers.layers)
    groups = sum(1 for e in entries if e.is_group)
    count = len(entries) - groups
    text = "%d" % count if not groups else "%d (%d %s)" % (count, groups, "group" if groups == 1 else "groups")
    path = img.get(ora.ORA_PATH_KEY, "")
    if path and len(path) > 28:
        path = ".." + path[-26:]

    layout.use_property_split = False
    col = layout.column(align=True)
    _readout_row(col, "Size", "%d x %d px" % tuple(img.size))
    _readout_row(col, "Type", "32-bit float" if img.is_float else "8-bit")
    _readout_row(col, "Layers", text)
    _readout_row(col, "Saved as", path or "Not saved as layered image")

    layout.separator()
    col = layout.column()
    col.use_property_split = True
    col.use_property_decorate = False
    col.prop(layers, "colorspace", text="Color Space")
    col.use_property_split = False
    col.prop(layers, "view_as_render", text="View as Render")  # BFA - checkbox floats left of its label

    layout.separator()
    col = layout.column(align=True)
    col.operator("bfa_pl.save_layered", text="Save Layered Image", icon='FILE_TICK')
    col.operator("bfa_pl.save_layered_as", text="Save Layered Image As...", icon='SAVE_AS')
    return True


SLOT_FUNCTIONS = (("editor_menus", _slot_editor_menus), ("header_centre", _slot_header_centre),
                  ("image_new", _slot_image_new),
                  ("image_open_end", _slot_image_open_end), ("image_save_end", _slot_image_save_end),
                  ("image_edit", _slot_image_edit),
                  ("image_properties", _slot_image_properties))

SHELF_PANELS = (IMAGE_PT_bfa_layer_shelf, IMAGE_PT_bfa_layer_shelf_transform, IMAGE_PT_bfa_layer_shelf_snap,
                IMAGE_PT_bfa_layer_tools_transform)
tab_category_fix(SHELF_PANELS)

classes = (IMAGE_MT_bfa_layer_transform, IMAGE_MT_bfa_layer_snap, IMAGE_MT_bfa_layer, BFAPL_MT_layer_specials,
           BFAPL_MT_layer_context_menu, IMAGE_PT_bfapl_layers, IMAGE_PT_bfapl_layers_transform, IMAGE_PT_bfapl_layers_color,
           IMAGE_PT_bfapl_layers_popover) + SHELF_PANELS


def register():
    for c in classes:
        bpy.utils.register_class(c)
    for slot, fn in SLOT_FUNCTIONS:
        hooks.add(slot, fn)


def unregister():
    for slot, fn in reversed(SLOT_FUNCTIONS):
        hooks.remove(slot, fn)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
