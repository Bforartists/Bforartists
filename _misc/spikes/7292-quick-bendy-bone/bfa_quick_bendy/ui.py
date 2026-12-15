# SPDX-License-Identifier: GPL-2.0-or-later
"""Quick Bendy Bone (#7292), menu entries and the sidebar section.

Purpose
    Adds the operators to the Armature menu (Edit Mode) and the Pose menu, and a small sidebar section
    (3D View > Item) that shows Segments, Ease In and Ease Out of the active bendy bone and copies them to all
    selected bendy bones.

How it connects
    Calls the operators of ops.py. `register()` appends the menu functions and `unregister()` removes exactly
    those, so nothing is left behind.

Undo
    The sliders are the active bone's OWN properties (Bone in Pose Mode, EditBone in Edit Mode): the interface pushes
    an undo step for them, as for any bone setting. Round 1 used window-manager properties whose update wrote into the
    bones: the interface pushes no undo step for window-manager properties (they are not ID data), so the change was
    outside the undo history (Ctrl+Z then also took back the conversion), and moving Ease In also wrote the slider's stale
    Segments value into every selected bone. "Copy to Selected" runs armature.bfa_quick_bendy_edit, which is one undo
    step with a redo panel.

Limits
    The entries are appended at the end of the existing menus (a prototype does not rearrange upstream menus).
    A real port puts them next to Fill / Subdivide. Menu entries have icons, panel titles do not.
"""
import bpy

from . import rig

GROW_ICON = 'EXTRUDE_REGION'      # one icon for Grow in every place


def _selected_bendy(context):
    ob = context.object
    if ob is None or ob.type != 'ARMATURE' or ob.mode not in {'EDIT', 'POSE'}:
        return []
    bones = ob.data.edit_bones if ob.mode == 'EDIT' else ob.data.bones
    return [bones[n] for n in rig.get_selected_bones(context) if n in bones and rig.is_bendy(bones[n])]


class VIEW3D_PT_bfa_quick_bendy(bpy.types.Panel):
    bl_label = "Quick Bendy Bone"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Item"

    @classmethod
    def poll(cls, context):
        ob = context.object
        return ob is not None and ob.type == 'ARMATURE' and ob.mode in {'EDIT', 'POSE'}

    def draw(self, context):
        layout = self.layout
        # the button says what it does in this mode: Edit Mode converts the selected chain (or grows from the active bone),
        # Pose Mode offers both, because Convert in Pose Mode uses the pose selection
        if context.object.mode == 'EDIT':
            layout.operator("armature.bfa_quick_bendy_bone", text="Quick Bendy Bone", icon='BEND')
        else:
            op = layout.operator("armature.bfa_quick_bendy_bone", text="Quick Bendy Bone", icon='BEND')
            op.action = 'CONVERT'
            op = layout.operator("armature.bfa_quick_bendy_bone", text="Grow Bendy Bone", icon=GROW_ICON)
            op.action = 'GROW'
        layout.operator("armature.bfa_quick_bendy_remove", text="Remove", icon='REMOVE')
        sel = _selected_bendy(context)
        a = context.active_bone          # EditBone in Edit Mode, Bone in Pose Mode
        if sel and a is not None and rig.is_bendy(a):
            # review patch: the bone's own properties, so the interface records an undo step (see the header)
            col = layout.column(align=True)
            col.label(text=("%s" % a.name) if len(sel) == 1 else ("%s, %d bendy bones selected" % (a.name, len(sel))))
            col.prop(a, "bbone_segments", text="Segments")
            col.prop(a, "bbone_easein", text="Ease In")
            col.prop(a, "bbone_easeout", text="Ease Out")
            if len(sel) > 1:
                op = layout.operator("armature.bfa_quick_bendy_edit", text="Copy to Selected", icon='COPYDOWN')
                op.segments = a.bbone_segments
                op.ease_in = a.bbone_easein
                op.ease_out = a.bbone_easeout
        elif sel:
            layout.label(text="Make a bendy bone active")


def _draw_edit_menu(self, context):
    layout = self.layout
    layout.separator()
    layout.operator("armature.bfa_quick_bendy_bone", text="Quick Bendy Bone", icon='BEND')
    op = layout.operator("armature.bfa_quick_bendy_bone", text="Grow Bendy Bone", icon=GROW_ICON)
    op.action = 'GROW'
    layout.operator("armature.bfa_quick_bendy_remove", text="Remove Quick Bendy Bone", icon='REMOVE')


def _draw_pose_menu(self, context):
    layout = self.layout
    layout.separator()
    op = layout.operator("armature.bfa_quick_bendy_bone", text="Quick Bendy Bone", icon='BEND')
    op.action = 'CONVERT'           # Convert in Pose Mode takes the pose selection
    op = layout.operator("armature.bfa_quick_bendy_bone", text="Grow Bendy Bone", icon=GROW_ICON)
    op.action = 'GROW'
    layout.operator("armature.bfa_quick_bendy_remove", text="Remove Quick Bendy Bone", icon='REMOVE')


classes = (VIEW3D_PT_bfa_quick_bendy,)


def register():
    bpy.types.VIEW3D_MT_edit_armature.append(_draw_edit_menu)
    bpy.types.VIEW3D_MT_pose.append(_draw_pose_menu)


def unregister():
    bpy.types.VIEW3D_MT_pose.remove(_draw_pose_menu)
    bpy.types.VIEW3D_MT_edit_armature.remove(_draw_edit_menu)
