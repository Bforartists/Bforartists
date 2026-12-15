# SPDX-License-Identifier: GPL-2.0-or-later
"""ui.py - menu entries and a small sidebar section for Quick Rig from Mesh (#7301).

Purpose
    Object menu and Add > Armature menu get "Quick Rig from Mesh" (with an icon); the sidebar (Tool tab) has a section with the two
    buttons. Menu entries are appended at the end of the existing menus and removed again by unregister(), so nothing is left behind.
Rules: entries have icons, panel titles have none.
Limits: a real port puts the entries next to the other armature entries; the prototype does not reorder upstream menus.
"""
import bpy

RIG_ICON = 'ARMATURE_DATA'
REMOVE_ICON = 'REMOVE'


def _menu_object(self, context):
    self.layout.separator()
    self.layout.operator("object.bfa_quick_rig_from_mesh", text="Quick Rig from Mesh", icon=RIG_ICON)
    self.layout.operator("object.bfa_quick_rig_remove", text="Remove Quick Rig", icon=REMOVE_ICON)


def _menu_add(self, context):
    self.layout.operator("object.bfa_quick_rig_from_mesh", text="Quick Rig from Mesh", icon=RIG_ICON)


class VIEW3D_PT_bfa_quick_rig(bpy.types.Panel):
    bl_label = "Quick Rig from Mesh"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Tool"

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def draw(self, context):
        layout = self.layout
        layout.operator("object.bfa_quick_rig_from_mesh", text="Quick Rig from Mesh", icon=RIG_ICON)
        layout.operator("object.bfa_quick_rig_remove", text="Remove Quick Rig", icon=REMOVE_ICON)


classes = (VIEW3D_PT_bfa_quick_rig,)


def register():
    bpy.types.VIEW3D_MT_object.append(_menu_object)
    bpy.types.VIEW3D_MT_armature_add.append(_menu_add)


def unregister():
    bpy.types.VIEW3D_MT_armature_add.remove(_menu_add)
    bpy.types.VIEW3D_MT_object.remove(_menu_object)
