# SPDX-License-Identifier: GPL-2.0-or-later

# <pep8 compliant>

import bpy
from bpy.types import Panel

from bl_ui.space_toolsystem_common import (
    Separator,
    OperatorEntry,
    draw_entries,
)


class GraphChannelsToolsystemPanel(Panel):
    bl_space_type = 'GRAPH_EDITOR'
    bl_region_type = 'TOOLS'
    bl_category = "Channels"

    # just show when the toolshelf tabs toggle in the view menu is on.
    @classmethod
    def poll(cls, context):
        view = context.space_data
        return view.show_toolshelf_tabs == True


class GraphKeyToolsystemPanel(Panel):
    bl_space_type = 'GRAPH_EDITOR'
    bl_region_type = 'TOOLS'
    bl_category = "Keys"

    # just show when the toolshelf tabs toggle in the view menu is on.
    @classmethod
    def poll(cls, context):
        view = context.space_data
        return view.show_toolshelf_tabs == True


# -------------------------------------------------------------------- Channels

class GRAPH_PT_Group(GraphChannelsToolsystemPanel):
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


class GRAPH_PT_ChannelSettings(GraphChannelsToolsystemPanel):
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
            Separator,
            OperatorEntry("anim.channels_fcurves_enable", icon="UNLOCKED"),
        ]

        draw_entries(layout, context, entries)


class GRAPH_PT_Extrapolation(GraphChannelsToolsystemPanel):
    bl_label = "Extrapolation"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_CHANNELS'

        entries = [
            OperatorEntry("graph.extrapolation_type", text="Constant Extrapolation", icon="EXTRAPOLATION_CONSTANT", props={"type": 'CONSTANT'}),
            OperatorEntry("graph.extrapolation_type", text="Linear Extrapolation", icon="EXTRAPOLATION_LINEAR", props={"type": 'LINEAR'}),
            OperatorEntry("graph.extrapolation_type", text="Make Cyclic (F-Modifier)", icon="EXTRAPOLATION_CYCLIC", props={"type": 'MAKE_CYCLIC'}),
            OperatorEntry("graph.extrapolation_type", text="Clear Cyclic (F-Modifier)", icon="EXTRAPOLATION_CYCLIC_CLEAR", props={"type": 'CLEAR_CYCLIC'}),
        ]

        draw_entries(layout, context, entries)


class GRAPH_PT_FModifiers(GraphChannelsToolsystemPanel):
    bl_label = "F-Modifiers"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout

        # Default context here so the hotkey is displayed, same as the Channel menu.
        layout.operator_menu_enum("graph.fmodifier_add", "type", text="Add F-Curve Modifier").only_active = False

        layout.operator_context = 'INVOKE_REGION_CHANNELS'
        entries = [
            OperatorEntry("graph.fmodifier_delete", text="Delete F-Curve Modifiers", icon="DELETE"),
        ]

        draw_entries(layout, context, entries)


class GRAPH_PT_Visibility(GraphChannelsToolsystemPanel):
    bl_label = "Visibility"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_CHANNELS'

        entries = [
            OperatorEntry("graph.reveal", icon="HIDE_OFF"),
            OperatorEntry("graph.hide", text="Hide Selected Curves", icon="HIDE_ON", props={"unselected": False}),
            OperatorEntry("graph.hide", text="Hide Unselected Curves", icon="HIDE_UNSELECTED", props={"unselected": True}),
            Separator,
            OperatorEntry("anim.channels_expand", icon="EXPANDMENU"),
            OperatorEntry("anim.channels_collapse", icon="COLLAPSEMENU"),
        ]

        draw_entries(layout, context, entries)


class GRAPH_PT_Move(GraphChannelsToolsystemPanel):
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


class GRAPH_PT_ChannelCleanup(GraphChannelsToolsystemPanel):
    bl_label = "Cleanup"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_CHANNELS'

        entries = [
            OperatorEntry("graph.euler_filter", text="Discontinuity (Euler) Filter", icon="DISCONTINUE_EULER"),
            Separator,
        ]
        if context.space_data.mode == 'DRIVERS':
            entries.append(OperatorEntry("graph.driver_delete_invalid", icon="DELETE"))
        entries.append(OperatorEntry("anim.channels_delete", icon="DELETE"))

        draw_entries(layout, context, entries)


# -------------------------------------------------------------------- Keys

class GRAPH_PT_Transform(GraphKeyToolsystemPanel):
    bl_label = "Transform"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'

        entries = [
            OperatorEntry("transform.translate", icon="TRANSFORM_MOVE", props={"release_confirm": True}),
            OperatorEntry("transform.transform", text="Extend", icon='SHRINK_FATTEN', props={"mode": 'TIME_EXTEND'}),
            OperatorEntry("transform.rotate", icon="TRANSFORM_ROTATE"),
            OperatorEntry("transform.resize", icon="TRANSFORM_SCALE"),
        ]

        draw_entries(layout, context, entries)

        layout.operator_menu_enum("graph.mirror", "type", text="Mirror")


class GRAPH_PT_Snap(GraphKeyToolsystemPanel):
    bl_label = "Snap"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'

        entries = [
            OperatorEntry("graph.snap", text="Current Frame", icon="SNAP_CURRENTFRAME", props={"type": 'CFRA'}),
            OperatorEntry("graph.snap", text="Cursor Value", icon="SNAP_CURSORVALUE", props={"type": 'VALUE'}),
            OperatorEntry("graph.snap", text="Nearest Frame", icon="SNAP_NEARESTFRAME", props={"type": 'NEAREST_FRAME'}),
            OperatorEntry("graph.snap", text="Nearest Second", icon="SNAP_NEARESTSECOND", props={"type": 'NEAREST_SECOND'}),
            OperatorEntry("graph.snap", text="Nearest Marker", icon="SNAP_NEARESTMARKER", props={"type": 'NEAREST_MARKER'}),
            Separator,
            OperatorEntry("graph.snap", text="Flatten Handles", icon="FLATTEN_HANDLER", props={"type": 'HORIZONTAL'}),
            OperatorEntry("graph.equalize_handles", text="Equalize Handles", icon="EQUALIZE_HANDLER", props={"side": 'BOTH'}),
            Separator,
            OperatorEntry("graph.frame_jump", text="Cursor to Selection", icon="JUMP_TO_KEYFRAMES"),
            OperatorEntry("graph.snap_cursor_value", text="Cursor Value to Selection", icon="VALUE_TO_SELECTION"),
        ]

        draw_entries(layout, context, entries)


class GRAPH_PT_Keyframes(GraphKeyToolsystemPanel):
    bl_label = "Keyframes"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'

        layout.operator_menu_enum("graph.keyframe_insert", "type", text="Insert Keyframes")

        entries = [
            OperatorEntry("graph.copy", text="Copy Keyframes", icon="COPYDOWN"),
            OperatorEntry("graph.paste", text="Paste Keyframes", icon="PASTEDOWN"),
            OperatorEntry("graph.paste", text="Paste Flipped", icon="PASTEFLIPDOWN", props={"flipped": True}),
            OperatorEntry("graph.duplicate_move", icon="DUPLICATE"),
            Separator,
            OperatorEntry("graph.delete", text="Delete", icon="DELETE"),
        ]

        draw_entries(layout, context, entries)


class GRAPH_PT_Bake(GraphKeyToolsystemPanel):
    bl_label = "Bake"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'

        entries = [
            OperatorEntry("graph.keys_to_samples", icon="BAKE_CURVE"),
            OperatorEntry("graph.samples_to_keys", icon="SAMPLE_KEYFRAMES"),
            OperatorEntry("graph.sound_to_samples", icon="BAKE_SOUND"),
            OperatorEntry("anim.channels_bake", icon="BAKE_ACTION"),
            OperatorEntry("graph.bake_keys", icon="BAKE_ACTION"),
        ]

        draw_entries(layout, context, entries)


class GRAPH_PT_Density(GraphKeyToolsystemPanel):
    bl_label = "Density"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'

        draw_entries(layout, context, [
            OperatorEntry("graph.decimate", text="Decimate (Ratio)", icon="DECIMATE", props={"mode": 'RATIO'}),
        ])

        # No modal mode for this variant, so just execute it.
        layout.operator_context = 'EXEC_REGION_WIN'
        draw_entries(layout, context, [
            OperatorEntry("graph.decimate", text="Decimate (Allowed Change)", icon="DECIMATE", props={"mode": 'ERROR'}),
        ])

        layout.operator_context = 'INVOKE_REGION_WIN'
        draw_entries(layout, context, [
            OperatorEntry("graph.clean", icon="CLEAN_KEYS", props={"channels": False}),
        ])


class GRAPH_PT_Blend(GraphKeyToolsystemPanel):
    bl_label = "Blend"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'

        entries = [
            OperatorEntry("graph.breakdown", text="Breakdown", icon="BREAKDOWNER_POSE"),
            OperatorEntry("graph.blend_to_neighbor", text="Blend to Neighbor", icon="BLEND_TO_NEIGHBOUR"),
            OperatorEntry("graph.blend_to_default", text="Blend to Default Value", icon="BLEND_TO_DEFAULT"),
            OperatorEntry("graph.ease", text="Ease", icon="IPO_EASE_IN_OUT"),
            OperatorEntry("graph.blend_to_ease", text="Blend to Ease", icon="BLEND_TO_EASE"),
            OperatorEntry("graph.blend_offset", text="Blend Offset", icon="BLEND_OFFSET"),
            OperatorEntry("graph.match_slope", text="Match Slope", icon="SET_CURVE_TILT"),
            OperatorEntry("graph.push_pull", text="Push Pull", icon="PUSH_PULL"),
            OperatorEntry("graph.shear", text="Shear Keys", icon="SHEAR"),
            OperatorEntry("graph.scale_average", text="Scale Average", icon="SCALE_AVERAGE"),
            OperatorEntry("graph.scale_from_neighbor", text="Scale from Neighbor", icon="MAN_SCALE"),
            OperatorEntry("graph.time_offset", text="Time Offset", icon="MOD_TIME"),
        ]

        draw_entries(layout, context, entries)


class GRAPH_PT_Smooth(GraphKeyToolsystemPanel):
    bl_label = "Smooth"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'

        entries = [
            OperatorEntry("graph.gaussian_smooth", text="Smooth (Gaussian)", icon="PARTICLEBRUSH_SMOOTH"),
            OperatorEntry("graph.smooth", text="Smooth (Legacy)", icon="PARTICLEBRUSH_SMOOTH"),
            OperatorEntry("graph.butterworth_smooth", icon="PARTICLEBRUSH_SMOOTH"),
        ]

        draw_entries(layout, context, entries)


classes = (
    # Channels
    GRAPH_PT_Group,
    GRAPH_PT_ChannelSettings,
    GRAPH_PT_Extrapolation,
    GRAPH_PT_FModifiers,
    GRAPH_PT_Visibility,
    GRAPH_PT_Move,
    GRAPH_PT_ChannelCleanup,
    # Keys
    GRAPH_PT_Transform,
    GRAPH_PT_Snap,
    GRAPH_PT_Keyframes,
    GRAPH_PT_Bake,
    GRAPH_PT_Density,
    GRAPH_PT_Blend,
    GRAPH_PT_Smooth,
)


if __name__ == "__main__":  # only for live edit.
    from bpy.utils import register_class
    for cls in classes:
        register_class(cls)