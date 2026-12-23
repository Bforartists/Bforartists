# SPDX-License-Identifier: GPL-2.0-or-later

# <pep8 compliant>

# BFA - Tool Shelf panels of the Dope Sheet and the Timeline (#7189).
#
# This file mirrors the header menus of space_dopesheet.py: one tab per header menu (Marker, Channel,
# Key, Action), one panel per separator group or sub-menu, same operators in the same order, same
# icons. When a header menu changes (a new operator, a moved entry, a new icon, also through a weekly
# merge), update the matching panel here.
#
# Left out on purpose, to keep the Tool Shelf to the common operators:
#   - the Select menu: BFA Tool Shelves do not carry selection operators.
#   - Key > Insert Keyframes: the keyframe buttons in the footer of the animation editors do that.
#
# Sources of the menus:
#   Marker  - marker_menu_generic (space_time.py), NLA_MT_marker_select (space_nla.py), DOPESHEET_MT_marker
#   Channel - DOPESHEET_MT_channel, DOPESHEET_MT_channel_extrapolation, DOPESHEET_MT_gpencil_channel,
#             GRAPH_MT_channel_settings_toggle, GRAPH_MT_channel_move (space_graph.py)
#   Key     - DOPESHEET_MT_key, DOPESHEET_MT_key_transform, DOPESHEET_MT_key_snap
#   Action  - DOPESHEET_MT_action
#
# Which tab shows follows DOPESHEET_MT_editor_menus (mode, active action, show_markers).
#
# The panels poll the mode, but NOT space.show_toolshelf_tabs. The Sequencer, Node and Image
# editors fall back to a tool system list when the tabs are off. The Dope Sheet has no tool
# system, so without the panels the Tool Shelf would be empty. The tabs toggle only decides
# whether the categories are drawn as tabs or as one scrolling list. The list is made in
# ED_region_panels_layout_ex (editors/screen/area.cc, marked BFA #7189).
#
# Operator contexts: panels default to INVOKE_REGION_WIN (ED_region_panels_layout), so operators that
# work in the key area need nothing. Channel operators set INVOKE_REGION_CHANNELS, as the header menus
# do. The context is stored per panel and survives separators.

from bpy.types import Panel
from bpy.app.translations import contexts as i18n_contexts

from bl_ui.space_toolsystem_common import (
    Separator,
    OperatorEntry,
    SetOperatorContext,
    draw_entries,
    toolsystem_column_count,
)

# Operator context of the channel operators, see the file header.
CHANNELS = SetOperatorContext('INVOKE_REGION_CHANNELS')

# Labels that come from the item names of an operator enum are translated in the default context,
# button texts in the "Operator" context. Without this they would stay English.
ENUM_CTXT = i18n_contexts.default


# ------------------------------------------------------------------------------------------------
# Base classes, one per tab. The poll mirrors DOPESHEET_MT_editor_menus.

class DopesheetToolsystemPanel(Panel):
    bl_space_type = 'DOPESHEET_EDITOR'
    bl_region_type = 'TOOLS'
    bl_options = {'HIDE_BG'}

    @staticmethod
    def has_active_action(context):
        return context.active_action is not None


class DopesheetMarkerPanel(DopesheetToolsystemPanel):
    bl_category = "Marker"

    @classmethod
    def poll(cls, context):
        return context.space_data.show_markers


class DopesheetChannelPanel(DopesheetToolsystemPanel):
    """Channel tab of the Dope Sheet and Action Editor modes (DOPESHEET_MT_channel)."""
    bl_category = "Channel"

    @classmethod
    def poll(cls, context):
        st = context.space_data
        if st.mode == 'DOPESHEET_EDITOR':
            return True
        return st.mode == 'ACTION' and cls.has_active_action(context)


class DopesheetChannelCommonPanel(DopesheetChannelPanel):
    """Panels shared by DOPESHEET_MT_channel and DOPESHEET_MT_gpencil_channel."""

    @classmethod
    def poll(cls, context):
        return super().poll(context) or context.space_data.mode == 'GPENCIL'


class DopesheetKeyPanel(DopesheetToolsystemPanel):
    bl_category = "Key"

    @classmethod
    def poll(cls, context):
        return context.space_data.mode != 'TIMELINE'


class DopesheetActionPanel(DopesheetToolsystemPanel):
    bl_category = "Action"

    @classmethod
    def poll(cls, context):
        st = context.space_data
        return st.mode in {'ACTION', 'SHAPEKEY'} and cls.has_active_action(context)


# ------------------------------------------------------------------------------------------------
# Marker tab. Also the only tab of the Timeline (when markers are shown).


class DOPESHEET_PT_markertab_marker(DopesheetMarkerPanel):
    bl_label = "Marker"

    def draw(self, context):
        # marker.make_links_scene asks for the scene in a pop-up (WM_menu_invoke). The header menu
        # draws an enum sub-menu for up to 10 scenes and this single button above that, so the
        # single button is used for any number of scenes.
        entries = (
            OperatorEntry("marker.add", text="Add Marker", icon="MARKER"),
            OperatorEntry("marker.duplicate", text="Duplicate Marker", icon="DUPLICATE"),
            OperatorEntry("marker.make_links_scene", text="Duplicate Marker to Scene", icon="OUTLINER_OB_EMPTY"),
            OperatorEntry("marker.delete", text="Delete Marker", icon="DELETE"),
        )
        draw_entries(self.layout, context, entries)


class DOPESHEET_PT_markertab_camera(DopesheetMarkerPanel):
    bl_label = "Camera"

    def draw(self, context):
        entries = (
            OperatorEntry("marker.camera_bind", text="Bind Camera to Markers", icon="MARKER_BIND"),
        )
        draw_entries(self.layout, context, entries)


class DOPESHEET_PT_markertab_edit(DopesheetMarkerPanel):
    bl_label = "Rename and Move"

    def draw(self, context):
        entries = (
            OperatorEntry("wm.call_panel", text="Rename Marker", icon="RENAME",
                          props={'name': "TOPBAR_PT_name_marker", 'keep_open': False}),
            OperatorEntry("marker.move", text="Move Marker", icon="TRANSFORM_MOVE"),
        )
        draw_entries(self.layout, context, entries)


class DOPESHEET_PT_markertab_select(DopesheetMarkerPanel):
    bl_label = "Select Markers"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        entries = (
            OperatorEntry("marker.select_all", text="All", icon="SELECT_ALL", props={'action': 'SELECT'}),
            OperatorEntry("marker.select_all", text="None", icon="SELECT_NONE", props={'action': 'DESELECT'}),
            OperatorEntry("marker.select_all", text="Invert", icon="INVERSE", props={'action': 'INVERT'}),
            Separator,
            # BFA - Executed directly: the invoke passes the click through when the mouse x is over a
            # marker, and from the shelf the mouse maps to frames left of the view, so it could do
            # nothing.
            SetOperatorContext('EXEC_REGION_WIN'),
            OperatorEntry("marker.select_leftright", text="Before Current Frame", icon="BEFORE_CURRENT_FRAME",
                          props={'mode': 'LEFT'}),
            OperatorEntry("marker.select_leftright", text="After Current Frame", icon="AFTER_CURRENT_FRAME",
                          props={'mode': 'RIGHT'}),
        )
        draw_entries(self.layout, context, entries)


class DOPESHEET_PT_markertab_jump(DopesheetMarkerPanel):
    bl_label = "Jump"

    def draw(self, context):
        entries = (
            OperatorEntry("screen.marker_jump", text="Jump to Next Marker", icon="NEXT_KEYFRAME",
                          props={'next': True}),
            OperatorEntry("screen.marker_jump", text="Jump to Previous Marker", icon="PREV_KEYFRAME",
                          props={'next': False}),
        )
        draw_entries(self.layout, context, entries)


class DOPESHEET_PT_markertab_pose_markers(DopesheetMarkerPanel):
    bl_label = "Pose Markers"

    @classmethod
    def poll(cls, context):
        return (super().poll(context)
                and context.space_data.mode in {'ACTION', 'SHAPEKEY'}
                and cls.has_active_action(context))

    def draw(self, context):
        layout = self.layout
        st = context.space_data

        # The checkbox of the menu is a property, draw_entries only draws operators.
        if toolsystem_column_count(context.region, layout) == 4:
            layout.prop(st, "show_pose_markers")
        else:
            # Same size and alignment as the buttons of draw_icon_buttons.
            row = layout.row(align=True)
            row.scale_x = 2
            row.scale_y = 2
            row.alignment = 'LEFT'
            row.prop(st, "show_pose_markers", text="", icon='PMARKER_ACT', toggle=True)

        if not st.show_pose_markers:
            entries = (
                OperatorEntry("action.markers_make_local", icon="MAKE_LOCAL"),  # No icon in the menu, stand-in.
            )
            draw_entries(layout, context, entries)


# ------------------------------------------------------------------------------------------------
# Channel tab. DOPESHEET_MT_channel and DOPESHEET_MT_gpencil_channel both set INVOKE_REGION_CHANNELS.


class DOPESHEET_PT_channeltab_group(DopesheetChannelPanel):
    bl_label = "Group Channels"

    def draw(self, context):
        entries = (
            CHANNELS,
            OperatorEntry("anim.channels_group", text="Group Channels", icon="NEW_GROUP"),
            OperatorEntry("anim.channels_ungroup", icon="REMOVE_FROM_ALL_GROUPS"),
        )
        draw_entries(self.layout, context, entries)


class DOPESHEET_PT_channeltab_settings(DopesheetChannelCommonPanel):
    bl_label = "Channel Settings"

    def draw(self, context):
        # GRAPH_MT_channel_settings_toggle calls anim.channels_setting_disable for the two "Enable"
        # entries too. Here they enable, the Graph Editor menu is fixed separately.
        entries = (
            CHANNELS,
            OperatorEntry("anim.channels_setting_toggle", text="Toggle Protect", icon="LOCKED",
                          props={'type': 'PROTECT'}),
            OperatorEntry("anim.channels_setting_toggle", text="Toggle Mute", icon="MUTE_IPO_ON",
                          props={'type': 'MUTE'}),
            Separator,
            OperatorEntry("anim.channels_setting_enable", text="Enable Protect", icon="LOCKED",
                          props={'type': 'PROTECT'}),
            OperatorEntry("anim.channels_setting_disable", text="Disable Protect", icon="UNLOCKED",
                          props={'type': 'PROTECT'}),
            OperatorEntry("anim.channels_setting_enable", text="Enable Mute", icon="MUTE_IPO_OFF",
                          props={'type': 'MUTE'}),
            OperatorEntry("anim.channels_setting_disable", text="Disable Mute", icon="MUTE_IPO_ON",
                          props={'type': 'MUTE'}),
        )
        draw_entries(self.layout, context, entries)


class DOPESHEET_PT_channeltab_extrapolation(DopesheetChannelPanel):
    bl_label = "Extrapolation Mode"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        # The "Frame Selected Channels" entry at the end of DOPESHEET_MT_channel_extrapolation is
        # the same operator as the Frame Channels panel below, so it is not repeated here.
        entries = (
            CHANNELS,
            OperatorEntry("action.extrapolation_type", text="Constant Extrapolation", text_ctxt=ENUM_CTXT,
                          icon="EXTRAPOLATION_CONSTANT", props={'type': 'CONSTANT'}),
            OperatorEntry("action.extrapolation_type", text="Linear Extrapolation", text_ctxt=ENUM_CTXT,
                          icon="EXTRAPOLATION_LINEAR", props={'type': 'LINEAR'}),
            OperatorEntry("action.extrapolation_type", text="Make Cyclic (F-Modifier)", text_ctxt=ENUM_CTXT,
                          icon="EXTRAPOLATION_CYCLIC", props={'type': 'MAKE_CYCLIC'}),
            OperatorEntry("action.extrapolation_type", text="Clear Cyclic (F-Modifier)", text_ctxt=ENUM_CTXT,
                          icon="EXTRAPOLATION_CYCLIC_CLEAR", props={'type': 'CLEAR_CYCLIC'}),
        )
        draw_entries(self.layout, context, entries)


class DOPESHEET_PT_channeltab_expand(DopesheetChannelPanel):
    bl_label = "Expand/Collapse"

    def draw(self, context):
        entries = (
            CHANNELS,
            OperatorEntry("anim.channels_expand", icon="EXPANDMENU"),
            OperatorEntry("anim.channels_collapse", icon="COLLAPSEMENU"),
        )
        draw_entries(self.layout, context, entries)


class DOPESHEET_PT_channeltab_move(DopesheetChannelCommonPanel):
    bl_label = "Move Channels"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        # GRAPH_MT_channel_move in the Dope Sheet mode, the "Move Channels" enum sub-menu
        # (anim.channels_move direction) in the Grease Pencil mode. Same operator and values.
        entries = (
            CHANNELS,
            OperatorEntry("anim.channels_move", text="To Top", text_ctxt=ENUM_CTXT, icon="MOVE_TO_TOP",
                          props={'direction': 'TOP'}),
            OperatorEntry("anim.channels_move", text="Up", text_ctxt=ENUM_CTXT, icon="MOVE_UP",
                          props={'direction': 'UP'}),
            OperatorEntry("anim.channels_move", text="Down", text_ctxt=ENUM_CTXT, icon="MOVE_DOWN",
                          props={'direction': 'DOWN'}),
            OperatorEntry("anim.channels_move", text="To Bottom", text_ctxt=ENUM_CTXT, icon="MOVE_TO_BOTTOM",
                          props={'direction': 'BOTTOM'}),
        )
        draw_entries(self.layout, context, entries)


class DOPESHEET_PT_channeltab_fcurves(DopesheetChannelPanel):
    bl_label = "F-Curves"

    def draw(self, context):
        entries = (
            CHANNELS,
            OperatorEntry("anim.channels_fcurves_enable", icon="UNLOCKED"),
        )
        draw_entries(self.layout, context, entries)


class DOPESHEET_PT_channeltab_bake(DopesheetChannelPanel):
    bl_label = "Bake Channels"

    def draw(self, context):
        entries = (
            CHANNELS,
            OperatorEntry("anim.channels_bake", icon="BAKE_ACTION"),
        )
        draw_entries(self.layout, context, entries)


class DOPESHEET_PT_channeltab_view(DopesheetChannelCommonPanel):
    bl_label = "Frame Channels"

    def draw(self, context):
        entries = (
            CHANNELS,
            OperatorEntry("anim.channels_view_selected", icon="VIEW_SELECTED"),
        )
        draw_entries(self.layout, context, entries)


class DOPESHEET_PT_channeltab_filter(DopesheetChannelPanel):
    bl_label = "Filter"

    def draw(self, context):
        entries = (
            CHANNELS,
            OperatorEntry("graph.euler_filter", text="Discontinuity (Euler) Filter", icon="DISCONTINUE_EULER"),
        )
        draw_entries(self.layout, context, entries)


class DOPESHEET_PT_channeltab_delete(DopesheetChannelCommonPanel):
    bl_label = "Delete Channels"

    def draw(self, context):
        entries = (
            CHANNELS,
            OperatorEntry("anim.channels_delete", icon="DELETE"),
        )
        draw_entries(self.layout, context, entries)


# ------------------------------------------------------------------------------------------------
# Key tab


class DOPESHEET_PT_keytab_transform(DopesheetKeyPanel):
    bl_label = "Transform"

    def draw(self, context):
        entries = (
            OperatorEntry("transform.transform", text="Grab/Move", icon="TRANSFORM_MOVE",
                          props={'mode': 'TIME_TRANSLATE'}),
            OperatorEntry("transform.transform", text="Extend", icon="SHRINK_FATTEN", props={'mode': 'TIME_EXTEND'}),
            OperatorEntry("transform.transform", text="Slide", icon="PUSH_PULL", props={'mode': 'TIME_SLIDE'}),
            OperatorEntry("transform.transform", text="Scale", icon="TRANSFORM_SCALE", props={'mode': 'TIME_SCALE'}),
        )
        draw_entries(self.layout, context, entries)


class DOPESHEET_PT_keytab_snap(DopesheetKeyPanel):
    bl_label = "Snap"

    def draw(self, context):
        entries = (
            OperatorEntry("action.snap", text="Current Frame", text_ctxt=ENUM_CTXT, icon="SNAP_CURRENTFRAME",
                          props={'type': 'CFRA'}),
            OperatorEntry("action.snap", text="Nearest Frame", icon="SNAP_NEARESTFRAME",
                          props={'type': 'NEAREST_FRAME'}),
            OperatorEntry("action.snap", text="Nearest Second", icon="SNAP_NEARESTSECOND",
                          props={'type': 'NEAREST_SECOND'}),
            OperatorEntry("action.snap", text="Nearest Marker", icon="SNAP_NEARESTMARKER",
                          props={'type': 'NEAREST_MARKER'}),
        )
        draw_entries(self.layout, context, entries)


class DOPESHEET_PT_keytab_mirror(DopesheetKeyPanel):
    bl_label = "Mirror"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        # Icons and labels of the enum of action.mirror (the header menu draws it without icons).
        entries = (
            OperatorEntry("action.mirror", text="By Times Over Current Frame", text_ctxt=ENUM_CTXT, icon="MIRROR_TIME",
                          props={'type': 'CFRA'}),
            OperatorEntry("action.mirror", text="By Times Over First Selected Marker", text_ctxt=ENUM_CTXT,
                          icon="MIRROR_MARKER",
                          props={'type': 'MARKER'}),
            Separator,
            OperatorEntry("action.mirror", text="By Values Over Value=0", text_ctxt=ENUM_CTXT,
                          icon="MIRROR_CURSORVALUE",
                          props={'type': 'XAXIS'}),
        )
        draw_entries(self.layout, context, entries)


class DOPESHEET_PT_keytab_copy_paste(DopesheetKeyPanel):
    bl_label = "Jump, Copy and Paste"

    def draw(self, context):
        entries = (
            OperatorEntry("action.frame_jump", text="Jump to Selected", icon="JUMP_TO_KEYFRAMES"),
            OperatorEntry("action.copy", icon="COPYDOWN"),
            OperatorEntry("action.paste", icon="PASTEDOWN"),
            OperatorEntry("action.paste", text="Paste Flipped", icon="PASTEFLIPDOWN", props={'flipped': True}),
        )
        draw_entries(self.layout, context, entries)


class DOPESHEET_PT_keytab_duplicate(DopesheetKeyPanel):
    bl_label = "Duplicate"

    def draw(self, context):
        entries = (
            OperatorEntry("action.duplicate_move", icon="DUPLICATE"),
        )
        draw_entries(self.layout, context, entries)


class DOPESHEET_PT_keytab_clean(DopesheetKeyPanel):
    bl_label = "Clean"

    def draw(self, context):
        entries = (
            OperatorEntry("action.clean", icon="CLEAN_KEYS", props={'channels': False}),
            Separator,
            CHANNELS,
            OperatorEntry("action.clean", text="Clean Channels", icon="CLEAN_CHANNELS", props={'channels': True}),
        )
        draw_entries(self.layout, context, entries)


class DOPESHEET_PT_keytab_bake(DopesheetKeyPanel):
    bl_label = "Bake Keys"

    def draw(self, context):
        entries = (
            OperatorEntry("action.bake_keys", icon="BAKE_ACTION"),
        )
        draw_entries(self.layout, context, entries)


class DOPESHEET_PT_keytab_breakdown(DopesheetKeyPanel):
    bl_label = "Breakdown"

    @classmethod
    def poll(cls, context):
        # Only for a Grease Pencil object, as in the header menu.
        ob = context.active_object
        return super().poll(context) and ob is not None and ob.type == 'GREASEPENCIL'

    def draw(self, context):
        entries = (
            OperatorEntry("grease_pencil.delete_breakdown", icon="DELETE"),  # No icon in the menu, stand-in.
        )
        draw_entries(self.layout, context, entries)


# ------------------------------------------------------------------------------------------------
# Action tab. Operators of the menu are not region dependent, the default context is fine.


class DOPESHEET_PT_actiontab_action(DopesheetActionPanel):
    bl_label = "Action"

    def draw(self, context):
        entries = (
            OperatorEntry("anim.merge_animation", icon="MERGE"),
            OperatorEntry("anim.separate_slots", icon="SEPARATE"),
            OperatorEntry("anim.replace_action", icon="ACTION_REPLACE"),
            OperatorEntry("anim.replace_action_new", icon="ACTION_REPLACE_NEW"),
            OperatorEntry("anim.replace_action_duplicate", icon="ACTION_REPLACE_DUPLICATE"),
        )
        draw_entries(self.layout, context, entries)


class DOPESHEET_PT_actiontab_slot(DopesheetActionPanel):
    bl_label = "Slot"

    def draw(self, context):
        entries = (
            OperatorEntry("anim.slot_channels_move_to_new_action", icon="ACTION_SLOT"),
        )
        draw_entries(self.layout, context, entries)


classes = (
    DOPESHEET_PT_markertab_marker,
    DOPESHEET_PT_markertab_camera,
    DOPESHEET_PT_markertab_edit,
    DOPESHEET_PT_markertab_select,
    DOPESHEET_PT_markertab_jump,
    DOPESHEET_PT_markertab_pose_markers,
    DOPESHEET_PT_channeltab_group,
    DOPESHEET_PT_channeltab_settings,
    DOPESHEET_PT_channeltab_extrapolation,
    DOPESHEET_PT_channeltab_expand,
    DOPESHEET_PT_channeltab_move,
    DOPESHEET_PT_channeltab_fcurves,
    DOPESHEET_PT_channeltab_bake,
    DOPESHEET_PT_channeltab_view,
    DOPESHEET_PT_channeltab_filter,
    DOPESHEET_PT_channeltab_delete,
    DOPESHEET_PT_keytab_transform,
    DOPESHEET_PT_keytab_snap,
    DOPESHEET_PT_keytab_mirror,
    DOPESHEET_PT_keytab_copy_paste,
    DOPESHEET_PT_keytab_duplicate,
    DOPESHEET_PT_keytab_clean,
    DOPESHEET_PT_keytab_bake,
    DOPESHEET_PT_keytab_breakdown,
    DOPESHEET_PT_actiontab_action,
    DOPESHEET_PT_actiontab_slot,
)


if __name__ == "__main__":  # only for live edit.
    from bpy.utils import register_class
    for cls in classes:
        register_class(cls)
