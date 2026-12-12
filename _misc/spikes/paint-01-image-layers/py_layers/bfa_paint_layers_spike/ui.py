# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Image Editor sidebar tab "Layers" and the layers popover of the header, laid out like the Grease Pencil
Layers panel (properties_data_grease_pencil.py, DATA_PT_grease_pencil_layers):
    [ layer tree (native template, name left, toggles right) | column: add, remove, add group / menu / up, down ]
    Blend Mode
    Opacity
The panel has no mode poll, so it is identical in View and Paint mode. An image that is not layered shows one button, "Convert to Layered Image".
Panel title and labels are plain text. Operators and menu entries carry icons, sub-menu entries none.

The layer tree is the native template_bfa_image_layer_tree (interface_template_bfa_image_layer_tree.cc). The buttons
are the native image.bfa_* operators and the values are properties of image.bfa_layers (rna_image_bfa_layers.inc), so
nothing here keeps state.

Other add-ons add rows under Opacity through ``extra_rows``: callables ``f(layout, context, flat, layer_image)``
called for the active layer (the Paint Over round trip adds the layer's depth this way). Use
``flat.bfa_layers.active`` for the properties of the active layer.
"""
import bpy
from bpy.types import Menu, Panel

from . import stack, ops


extra_rows = []


def _op(layout, idname, image, text="", icon='NONE'):
    op = layout.operator(idname, text=text, icon=icon)
    op.image = image.name
    return op


def transform_entries(layout, flat):
    """The layer transform operators (native, image_bfa_layer_ops.cc), used by the layer menu, the sidebar
    sub-panel and the tool shelf. Icons are stand-ins from the existing set, see FINDINGS.md."""
    _op(layout, "image.bfa_layer_transform_apply", flat, text="Apply Transform", icon='CHECKMARK')
    _op(layout, "image.bfa_layer_transform_clear", flat, text="Clear Transform", icon='CLEAR')
    layout.separator()
    _op(layout, "image.bfa_layer_fit", flat, text="Fit to Canvas", icon='ZOOM_ALL').mode = 'FIT'
    _op(layout, "image.bfa_layer_fit", flat, text="Fill Canvas", icon='FULLSCREEN_ENTER').mode = 'FILL'
    _op(layout, "image.bfa_layer_fit", flat, text="Center on Canvas", icon='ALIGN_CENTER').mode = 'CENTER'
    _op(layout, "image.bfa_layer_fit", flat, text="Stretch to Canvas", icon='FULLSCREEN_EXIT').mode = 'STRETCH'
    layout.separator()
    _op(layout, "image.bfa_layer_to_cursor", flat, text="Layer to Cursor", icon='PIVOT_CURSOR')
    _op(layout, "image.bfa_layer_cursor_to_layer", flat, text="Cursor to Layer", icon='CURSOR')
    layout.operator("image.bfa_cursor_to_canvas", text="Cursor to Canvas Center", icon='CURSORTOCENTER').target = 'CENTER'
    layout.operator("image.bfa_cursor_to_canvas", text="Cursor to Origin", icon='ORIGIN_TO_CURSOR').target = 'ORIGIN'
    layout.separator()
    _op(layout, "image.bfa_layer_flip", flat, text="Flip Horizontal", icon='FLIP_X').direction = 'HORIZONTAL'
    _op(layout, "image.bfa_layer_flip", flat, text="Flip Vertical", icon='FLIP_Y').direction = 'VERTICAL'


class BFAPL_MT_layer_specials(Menu):
    bl_label = "Layer Specials"

    def draw(self, context):
        layout = self.layout
        flat = ops.find_flat(context)
        if flat is None:
            return
        _op(layout, "image.bfa_layer_duplicate", flat, text="Duplicate Layer", icon='DUPLICATE')
        _op(layout, "image.bfa_layer_merge_down", flat, text="Merge Down", icon='MERGE')
        layout.separator()
        transform_entries(layout, flat)
        layout.separator()
        layout.operator("bfa_pl.add_image", text="Add Image as Layer", icon='FILE_IMAGE')
        layout.separator()
        # The picture of a layered image refreshes itself (before saving, rendering, packing), so
        # there is no entry to refresh it by hand.
        _op(layout, "image.bfa_layers_bake", flat, text="Flatten to Image", icon='IMAGE_RGB_ALPHA')
        layout.separator()
        layout.operator("bfa_pl.export_ora", text="Export OpenRaster", icon='EXPORT')
        layout.operator("bfa_pl.import_ora", text="Import OpenRaster", icon='IMPORT')


class BFAPL_MT_layer_context_menu(Menu):
    """Right click menu of a row of the layer tree: acts on the active layer or group."""
    bl_label = "Paint Layer"

    def draw(self, context):
        layout = self.layout
        layout.operator("image.bfa_layer_duplicate", text="Duplicate", icon='DUPLICATE')
        layout.operator("image.bfa_layer_merge_down", text="Merge Down", icon='MERGE')
        layout.operator("image.bfa_layer_delete", text="Delete", icon='DELETE')


def draw_layers(layout, context, flat):
    """The whole panel: used by the sidebar panel and the header popover."""
    if flat is None or not stack.is_layered(flat):
        img = getattr(context.space_data, "image", None)
        if img is not None and img.size[0] and img.source not in {'TILED', 'VIEWER', 'SEQUENCE', 'MOVIE'} and \
                img.type not in {'RENDER_RESULT', 'COMPOSITING'}:
            _op(layout, "image.bfa_make_layered", img, text="Convert to Layered Image", icon='RENDERLAYERS')
        elif img is not None:
            layout.label(text="This image cannot get layers")
        return
    reason = stack.linked_reason(flat)
    if reason:
        layout.label(text=reason)
    layers = flat.bfa_layers

    row = layout.row()
    row.template_bfa_image_layer_tree(flat)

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
        # Nothing to show without an image: an empty panel would only be noise.
        return getattr(context.space_data, "image", None) is not None

    def draw(self, context):
        draw_layers(self.layout, context, ops.find_flat(context))


class IMAGE_PT_bfapl_layers_transform(Panel):
    """Sub-section "Transform" of the sidebar Layers panel: the placement of the active layer (the same four
    values as the Transform Layer tool settings) and the transform operators. Title plain, operators with icons."""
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
        col = layout.column(align=True)
        transform_entries(col, flat)


class IMAGE_PT_bfapl_layers_popover(Panel):
    """Same content as the sidebar panel, opened from the header."""
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'HEADER'
    bl_label = "Layers"
    bl_ui_units_x = 14

    def draw(self, context):
        draw_layers(self.layout, context, ops.find_flat(context))


# BFA - prototype: becomes header code in space_image.py (IMAGE_HT_header). The Grease Pencil draw mode has its
# layer selector in the middle of the header; this one is appended at the end of the header for now.
def _header_layers(self, context):
    sima = context.space_data
    img = getattr(sima, "image", None)
    if sima is None or sima.type != 'IMAGE_EDITOR' or img is None or not stack.is_layered(img):
        return
    act = img.bfa_layers.active
    self.layout.popover(panel="IMAGE_PT_bfapl_layers_popover", text=act.name if act else "Layers",
                        icon='RENDERLAYERS')


def _image_menu_import(self, context):
    self.layout.operator("bfa_pl.import_ora", text="Import OpenRaster", icon='IMPORT')


classes = (BFAPL_MT_layer_specials, BFAPL_MT_layer_context_menu, IMAGE_PT_bfapl_layers,
           IMAGE_PT_bfapl_layers_transform, IMAGE_PT_bfapl_layers_popover)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.IMAGE_HT_header.append(_header_layers)
    bpy.types.IMAGE_MT_image.append(_image_menu_import)


def unregister():
    bpy.types.IMAGE_MT_image.remove(_image_menu_import)
    bpy.types.IMAGE_HT_header.remove(_header_layers)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
