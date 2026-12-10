"""Image Editor sidebar tab "Layers", laid out like the Grease Pencil Layers panel
(properties_data_grease_pencil.py, DATA_PT_grease_pencil_layers):
    [ list (name left, toggles right) | column: add, remove / dropdown menu / up, down ]
    Blend Mode
    Opacity
The panel has no mode poll, so it is identical in View and Paint mode.
Panel title and labels are plain text. Operators and menu entries carry icons, the sub-menu entry none.
"""
import bpy
from bpy.types import Menu, Panel, UIList

from . import stack, ops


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
        layout.operator("bfa_pl.duplicate", text="Duplicate Layer", icon='DUPLICATE')
        layout.operator("bfa_pl.merge_down", text="Merge Down", icon='MERGE')
        layout.separator()
        layout.operator("bfa_pl.add_image", text="Add Image as Layer", icon='FILE_IMAGE')
        layout.operator("bfa_pl.paste", text="Paste as Layer", icon='PASTEDOWN')
        layout.separator()
        layout.operator("bfa_pl.flatten", text="Flatten", icon='FILE_REFRESH')
        layout.separator()
        layout.operator("bfa_pl.export_ora", text="Export OpenRaster", icon='EXPORT')
        layout.operator("bfa_pl.import_ora", text="Import OpenRaster", icon='IMPORT')
        layout.separator()
        layout.operator("bfa_pl.make_plain", text="Make Plain", icon='X')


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
            layout.operator("bfa_pl.make_layered", text="Make Layered", icon='RENDERLAYERS')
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
        sub.operator("bfa_pl.new", icon='ADD', text="")
        sub.operator("bfa_pl.delete", icon='REMOVE', text="")
        col.menu("BFAPL_MT_layer_specials", icon='DOWNARROW_HLT', text="")
        sub = col.column(align=True)
        sub.operator("bfa_pl.move", icon='TRIA_UP', text="").direction = 'UP'
        sub.operator("bfa_pl.move", icon='TRIA_DOWN', text="").direction = 'DOWN'

        if 0 <= wm.bfa_pl_index < len(items):
            act = items[wm.bfa_pl_index]
            layout.use_property_split = True
            layout.use_property_decorate = False
            row = layout.row(align=True)
            row.prop(act, "blend", text="Blend Mode")
            row = layout.row(align=True)
            row.prop(act, "opacity", text="Opacity", slider=True)


class IMAGE_PT_bfapl_spike(Panel):
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'UI'
    bl_category = "Layers"
    bl_label = "Spike only"
    bl_parent_id = "IMAGE_PT_bfapl_layers"
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        return ops.find_flat(context) is not None

    def draw(self, context):
        layout = self.layout
        painting = bool(context.window_manager.bfa_pl_paint)
        layout.label(text="Workaround without the C++ stroke redirect.")
        layout.label(text="The editor shows only the active layer.")
        layout.operator("bfa_pl.paint_toggle", text="Stop Painting Layer" if painting else "Paint Active Layer",
                        icon='BRUSH_DATA', depress=painting)


classes = (BFAPL_UL_layers, BFAPL_MT_layer_specials, IMAGE_PT_bfapl_layers, IMAGE_PT_bfapl_spike)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
