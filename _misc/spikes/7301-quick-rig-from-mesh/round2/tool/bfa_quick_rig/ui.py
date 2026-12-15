# SPDX-License-Identifier: GPL-2.0-or-later
"""ui.py - menu entries and a small sidebar section for Quick Rig from Mesh (#7301).

Purpose
    Object > Parent sub-menu and Add > Armature menu get "Quick Rig from Mesh" (with an icon); the sidebar (Tool tab) has a section with the two
    buttons. Menu entries are appended at the end of the existing menus (Object > Parent, Add > Armature) and removed again by unregister(), so nothing is left behind.
Rules: entries have icons, panel titles have none.
Limits: a real port puts the entries next to the other armature entries; the prototype does not reorder upstream menus.
"""
import bpy

RIG_ICON = 'ARMATURE_DATA'
REMOVE_ICON = 'REMOVE'


def _menu_parent(self, context):
    # Round 2, point 6: the entries sit in the Parent sub-menu of the Object menu (visible without scrolling, next to the other ways to attach a mesh to an armature),
    # no longer as the last entry of the long Object menu (it was below the window edge in a 1300 x 800 window).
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
    bpy.types.VIEW3D_MT_object_parent.append(_menu_parent)
    bpy.types.VIEW3D_MT_armature_add.append(_menu_add)


def unregister():
    bpy.types.VIEW3D_MT_armature_add.remove(_menu_add)
    bpy.types.VIEW3D_MT_object_parent.remove(_menu_parent)
