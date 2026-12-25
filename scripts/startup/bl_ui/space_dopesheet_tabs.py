# SPDX-License-Identifier: GPL-2.0-or-later

# <pep8 compliant>

import bpy
from bpy.types import Panel

from bl_ui.space_toolsystem_common import (
    Separator,
    OperatorEntry,
    draw_entries,
)


class DopesheetToolsystemPanel:
    bl_space_type = 'DOPESHEET_EDITOR'
    bl_region_type = 'TOOLS'

    # Just show when the toolshelf tabs toggle in the view menu is on.
    # The timeline has no Channel or Key menus, so it is excluded.
    @classmethod
    def poll(cls, context):
        view = context.space_data
        return view.show_toolshelf_tabs and view.mode != 'TIMELINE'


class DopesheetChannelsToolsystemPanel(DopesheetToolsystemPanel, Panel):
    bl_category = "Channels"

    # Same condition as the Channel menu in the header.
    @classmethod
    def poll(cls, context):
        if not super().poll(context):
            return False
        mode = context.space_data.mode
        return mode == 'DOPESHEET_EDITOR' or (mode == 'ACTION' and context.active_action is not None)


class DopesheetSharedChannelsToolsystemPanel(DopesheetToolsystemPanel, Panel):
    bl_category = "Channels"

    # Also available for the Grease Pencil channel menu.
    @classmethod
    def poll(cls, context):
        return (
            DopesheetChannelsToolsystemPanel.poll(context) or
            (super().poll(context) and context.space_data.mode == 'GPENCIL')
        )


class DopesheetKeyToolsystemPanel(DopesheetToolsystemPanel, Panel):
    bl_category = "Keys"


# -------------------------------------------------------------------- Channels

class DOPESHEET_PT_Group(DopesheetChannelsToolsystemPanel):
    bl_label = "Group"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_CHANNELS'

        entries = [
            OperatorEntry("anim.channels_group", text="Group Channels", icon="NEW_GROUP"),
            OperatorEntry("anim.channels_ungroup", icon="REMOVE_FROM_ALL_GROUPS"),
        ]

        draw_entries(layout, context, entries)


class DOPESHEET_PT_ChannelSettings(DopesheetSharedChannelsToolsystemPanel):
    bl_label = "Settings"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_CHANNELS'

        entries = [
            OperatorEntry("anim.channels_setting_toggle", text="Toggle Protect", icon="LOCKED", props={"type": 'PROTECT'}),
            OperatorEntry("anim.channels_setting_toggle", text="Toggle Mute", icon="MUTE_IPO_ON", props={"type": 'MUTE'}),
            Separator,
            OperatorEntry("anim.channels_setting_disable", text="Enable Protect", icon="LOCKED", props={"type": 'PROTECT'}),
            OperatorEntry("anim.channels_setting_disable", text="Disable Protect", icon="UNLOCKED", props={"type": 'PROTECT'}),
            OperatorEntry("anim.channels_setting_disable", text="Enable Mute", icon="MUTE_IPO_OFF", props={"type": 'MUTE'}),
            OperatorEntry("anim.channels_setting_disable", text="Disable Mute", icon="MUTE_IPO_ON", props={"type": 'MUTE'}),
        ]
        if context.space_data.mode != 'GPENCIL':
            entries += [
                Separator,
                OperatorEntry("anim.channels_fcurves_enable", icon="UNLOCKED"),
            ]

        draw_entries(layout, context, entries)


class DOPESHEET_PT_Extrapolation(DopesheetChannelsToolsystemPanel):
    bl_label = "Extrapolation"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_CHANNELS'

        entries = [
            OperatorEntry("action.extrapolation_type", text="Constant Extrapolation", icon="EXTRAPOLATION_CONSTANT", props={"type": 'CONSTANT'}),
            OperatorEntry("action.extrapolation_type", text="Linear Extrapolation", icon="EXTRAPOLATION_LINEAR", props={"type": 'LINEAR'}),
            OperatorEntry("action.extrapolation_type", text="Make Cyclic (F-Modifier)", icon="EXTRAPOLATION_CYCLIC", props={"type": 'MAKE_CYCLIC'}),
            OperatorEntry("action.extrapolation_type", text="Clear Cyclic (F-Modifier)", icon="EXTRAPOLATION_CYCLIC_CLEAR", props={"type": 'CLEAR_CYCLIC'}),
        ]

        draw_entries(layout, context, entries)


class DOPESHEET_PT_Visibility(DopesheetChannelsToolsystemPanel):
    bl_label = "Visibility"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_CHANNELS'

        entries = [
            OperatorEntry("anim.channels_expand", icon="EXPANDMENU"),
            OperatorEntry("anim.channels_collapse", icon="COLLAPSEMENU"),
            Separator,
            OperatorEntry("anim.channels_view_selected", icon="VIEW_SELECTED"),
        ]

        draw_entries(layout, context, entries)


class DOPESHEET_PT_Move(DopesheetSharedChannelsToolsystemPanel):
    bl_label = "Move"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_CHANNELS'

        entries = [
            OperatorEntry("anim.channels_move", text="To Top", icon="MOVE_TO_TOP", props={"direction": 'TOP'}),
            OperatorEntry("anim.channels_move", text="Up", icon="MOVE_UP", props={"direction": 'UP'}),
            OperatorEntry("anim.channels_move", text="Down", icon="MOVE_DOWN", props={"direction": 'DOWN'}),
            OperatorEntry("anim.channels_move", text="To Bottom", icon="MOVE_TO_BOTTOM", props={"direction": 'BOTTOM'}),
        ]

        draw_entries(layout, context, entries)


class DOPESHEET_PT_ChannelCleanup(DopesheetSharedChannelsToolsystemPanel):
    bl_label = "Cleanup"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_CHANNELS'

        entries = []
        if context.space_data.mode == 'GPENCIL':
            entries.append(OperatorEntry("anim.channels_view_selected", icon="VIEW_SELECTED"))
        else:
            entries.append(OperatorEntry("graph.euler_filter", text="Discontinuity (Euler) Filter", icon="DISCONTINUE_EULER"))
        entries += [
            Separator,
            OperatorEntry("anim.channels_delete", icon="DELETE"),
        ]

        draw_entries(layout, context, entries)


# -------------------------------------------------------------------- Keys

class DOPESHEET_PT_Transform(DopesheetKeyToolsystemPanel):
    bl_label = "Transform"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'

        entries = [
            OperatorEntry("transform.translate", icon="TRANSFORM_MOVE", props={"release_confirm": True}),
            OperatorEntry("transform.transform", text="Extend", icon='SHRINK_FATTEN', props={"mode": 'TIME_EXTEND'}),
            OperatorEntry("transform.transform", text="Slide", icon='PUSH_PULL', props={"mode": 'TIME_SLIDE'}),
            OperatorEntry("transform.resize", icon="TRANSFORM_SCALE"),
        ]

        draw_entries(layout, context, entries)

        layout.operator_menu_enum("action.mirror", "type", text="Mirror")


class DOPESHEET_PT_Snap(DopesheetKeyToolsystemPanel):
    bl_label = "Snap"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'

        entries = [
            OperatorEntry("action.snap", text="Current Frame", icon="SNAP_CURRENTFRAME", props={"type": 'CFRA'}),
            OperatorEntry("action.snap", text="Nearest Frame", icon="SNAP_NEARESTFRAME", props={"type": 'NEAREST_FRAME'}),
            OperatorEntry("action.snap", text="Nearest Second", icon="SNAP_NEARESTSECOND", props={"type": 'NEAREST_SECOND'}),
            OperatorEntry("action.snap", text="Nearest Marker", icon="SNAP_NEARESTMARKER", props={"type": 'NEAREST_MARKER'}),
            Separator,
            OperatorEntry("action.frame_jump", text="Jump to Selected", icon="JUMP_TO_KEYFRAMES"),
        ]

        draw_entries(layout, context, entries)


class DOPESHEET_PT_Keyframes(DopesheetKeyToolsystemPanel):
    bl_label = "Keyframes"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'

        layout.operator_menu_enum("action.keyframe_insert", "type")

        entries = [
            OperatorEntry("action.copy", icon="COPYDOWN"),
            OperatorEntry("action.paste", icon="PASTEDOWN"),
            OperatorEntry("action.paste", text="Paste Flipped", icon="PASTEFLIPDOWN", props={"flipped": True}),
            OperatorEntry("action.duplicate_move", icon="DUPLICATE"),
            Separator,
            OperatorEntry("action.delete", icon="DELETE"),
        ]
        ob = context.active_object
        if ob and ob.type == 'GREASEPENCIL':
            entries.append(OperatorEntry("grease_pencil.delete_breakdown", icon="DELETE"))

        draw_entries(layout, context, entries)


class DOPESHEET_PT_Cleanup(DopesheetKeyToolsystemPanel):
    bl_label = "Clean and Bake"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'

        draw_entries(layout, context, [
            OperatorEntry("action.clean", icon="CLEAN_KEYS", props={"channels": False}),
        ])

        layout.operator_context = 'INVOKE_REGION_CHANNELS'
        draw_entries(layout, context, [
            OperatorEntry("action.clean", text="Clean Channels", icon="CLEAN_CHANNELS", props={"channels": True}),
            Separator,
            OperatorEntry("anim.channels_bake", icon="BAKE_ACTION"),
        ])

        layout.operator_context = 'INVOKE_REGION_WIN'
        draw_entries(layout, context, [
            OperatorEntry("action.bake_keys", icon="BAKE_ACTION"),
        ])


class DOPESHEET_PT_ActionTools(DopesheetKeyToolsystemPanel):
    bl_label = "Action"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    # Same condition as the Action menu in the header.
    @classmethod
    def poll(cls, context):
        return (
            super().poll(context) and
            context.space_data.mode in {'ACTION', 'SHAPEKEY'} and
            context.active_action is not None
        )

    def draw(self, context):
        layout = self.layout

        entries = [
            OperatorEntry("anim.merge_animation", icon="MERGE"),
            OperatorEntry("anim.separate_slots", icon="SEPARATE"),
            OperatorEntry("anim.replace_action", icon="ACTION_REPLACE"),
            OperatorEntry("anim.replace_action_new", icon="ACTION_REPLACE_NEW"),
            OperatorEntry("anim.replace_action_duplicate", icon="ACTION_REPLACE_DUPLICATE"),
            Separator,
            OperatorEntry("anim.slot_channels_move_to_new_action", icon="ACTION_SLOT"),
        ]

        draw_entries(layout, context, entries)


classes = (
    # Channels
    DOPESHEET_PT_Group,
    DOPESHEET_PT_ChannelSettings,
    DOPESHEET_PT_Extrapolation,
    DOPESHEET_PT_Visibility,
    DOPESHEET_PT_Move,
    DOPESHEET_PT_ChannelCleanup,
    # Keys
    DOPESHEET_PT_Transform,
    DOPESHEET_PT_Snap,
    DOPESHEET_PT_Keyframes,
    DOPESHEET_PT_Cleanup,
    DOPESHEET_PT_ActionTools,
)


if __name__ == "__main__":  # only for live edit.
    from bpy.utils import register_class
    for cls in classes:
        register_class(cls)