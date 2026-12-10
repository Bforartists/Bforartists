# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Image Editor sidebar tab "Layers", laid out like the Grease Pencil Layers panel
(properties_data_grease_pencil.py, DATA_PT_grease_pencil_layers):
    [ list (name left, toggles right) | column: add, remove / dropdown menu / up, down ]
    Blend Mode
    Opacity
The panel has no mode poll, so it is identical in View and Paint mode.
Panel title and labels are plain text. Operators and menu entries carry icons, the sub-menu entry none.
Every layer button is the wrapper bfa_pl.layer_action: it first commits an edit still queued by the panel (ops.py),
then calls the native image.bfa_* operator (image_bfa_layer_ops.cc), which pushes one undo step.

Other add-ons add rows under Opacity through ``extra_rows``: callables ``f(layout, context, flat, layer_image)``
called for the active layer (the Paint Over round trip adds the layer's depth this way).
"""
import bpy
from bpy.types import Menu, Panel, UIList

from . import stack, ops


extra_rows = []


def _action(layout, action, image_name, text="", icon='NONE'):
    op = layout.operator("bfa_pl.layer_action", text=text, icon=icon)
    op.action, op.image = action, image_name
    return op


class BFAPL_UL_layers(UIList):
    """Row like the Grease Pencil layer tree: name on the left, small icon toggles on the right."""

    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        row = layout.row(align=True)
        row.prop(item, "name", text="", emboss=False, icon='IMAGE_DATA')
        sub = row.row(align=True)
        sub.prop(item, "reference", text="", emboss=False, icon='IMAGE_REFERENCE')
        sub.prop(item, "visible", text="", emboss=False, icon='HIDE_OFF' if item.visible else 'HIDE_ON')
        sub.prop(item, "locked", text="", emboss=False, icon='LOCKED' if item.locked else 'UNLOCKED')


class BFAPL_MT_layer_specials(Menu):
    bl_label = "Layer Specials"

    def draw(self, context):
        layout = self.layout
        flat = ops.find_flat(context)
        name = flat.name if flat else ""
        _action(layout, "DUPLICATE", name, text="Duplicate Layer", icon='DUPLICATE')
        _action(layout, "MERGE_DOWN", name, text="Merge Down", icon='MERGE')
        layout.separator()
        layout.operator("bfa_pl.add_image", text="Add Image as Layer", icon='FILE_IMAGE')
        layout.separator()
        _action(layout, "REFRESH", name, text="Update Flat Picture", icon='FILE_REFRESH')
        layout.separator()
        layout.operator("bfa_pl.export_ora", text="Export OpenRaster", icon='EXPORT')
        layout.operator("bfa_pl.import_ora", text="Import OpenRaster", icon='IMPORT')


class IMAGE_PT_bfapl_layers(Panel):
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'UI'
    bl_category = "Layers"
    bl_label = "Layers"

    def draw(self, context):
        layout = self.layout
        wm = context.window_manager
        flat = ops.find_flat(context)
        if flat is None:
            img = getattr(context.space_data, "image", None)
            if img is not None and img.size[0] and img.source != 'TILED':
                layout.operator("image.bfa_make_layered", text="Make Layered", icon='RENDERLAYERS').image = img.name
            layout.operator("bfa_pl.import_ora", text="Import OpenRaster", icon='IMPORT')
            return
        reason = stack.linked_reason(flat)
        if reason:
            layout.label(text=reason)

        items = wm.bfa_pl_items
        row = layout.row()
        row.template_list("BFAPL_UL_layers", "", wm, "bfa_pl_items", wm, "bfa_pl_index", rows=5)

        col = row.column()
        sub = col.column(align=True)
        _action(sub, "NEW", flat.name, icon='ADD')
        _action(sub, "DELETE", flat.name, icon='REMOVE')
        col.menu("BFAPL_MT_layer_specials", icon='DOWNARROW_HLT', text="")
        sub = col.column(align=True)
        _action(sub, "MOVE_UP", flat.name, icon='TRIA_UP')
        _action(sub, "MOVE_DOWN", flat.name, icon='TRIA_DOWN')

        if 0 <= wm.bfa_pl_index < len(items):
            act = items[wm.bfa_pl_index]
            layout.use_property_split = True
            layout.use_property_decorate = False
            row = layout.row(align=True)
            row.prop(act, "blend", text="Blend Mode")
            row = layout.row(align=True)
            row.prop(act, "opacity", text="Opacity", slider=True)
            if extra_rows:
                try:
                    image = stack.layer(flat, act.stack_index).image
                except stack.StackError:
                    image = None
                for fn in extra_rows:
                    fn(layout, context, flat, image)


classes = (BFAPL_UL_layers, BFAPL_MT_layer_specials, IMAGE_PT_bfapl_layers)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
