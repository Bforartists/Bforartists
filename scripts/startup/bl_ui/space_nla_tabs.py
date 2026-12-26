# SPDX-License-Identifier: GPL-2.0-or-later

# <pep8 compliant>

import bpy
from bpy.types import Panel

from bl_ui.space_toolsystem_common import (
    Separator,
    OperatorEntry,
    draw_entries,
)


class NLAToolsystemPanel:
    bl_space_type = 'NLA_EDITOR'
    bl_region_type = 'TOOLS'

    # just show when the toolshelf tabs toggle in the view menu is on.
    @classmethod
    def poll(cls, context):
        view = context.space_data
        return view.show_toolshelf_tabs == True


class NLAAddToolsystemPanel(NLAToolsystemPanel, Panel):
    bl_category = "Add"


class NLATrackToolsystemPanel(NLAToolsystemPanel, Panel):
    bl_category = "Track"


class NLAStripToolsystemPanel(NLAToolsystemPanel, Panel):
    bl_category = "Strip"


class NLA_PT_AddStrip(NLAAddToolsystemPanel):
    bl_label = "Strips"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'

        entries = [
            OperatorEntry("nla.actionclip_add", icon="ADD_STRIP"),
            OperatorEntry("nla.transition_add", icon="TRANSITION"),
            OperatorEntry("nla.soundclip_add", icon="SOUND"),
            Separator,
            OperatorEntry("nla.selected_objects_add", text="Selected Objects", icon="ADD_SELECTED"),
        ]

        draw_entries(layout, context, entries)


class NLA_PT_AddMeta(NLAAddToolsystemPanel):
    bl_label = "Meta Strips"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'

        entries = [
            OperatorEntry("nla.meta_add", icon="ADD_METASTRIP"),
            OperatorEntry("nla.meta_remove", icon="REMOVE_METASTRIP"),
        ]

        draw_entries(layout, context, entries)


class NLA_PT_AddTrack(NLAAddToolsystemPanel):
    bl_label = "Tracks"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'

        entries = [
            OperatorEntry("nla.tracks_add", icon="ADD_TRACK", props={"above_selected": False}),
            OperatorEntry("nla.tracks_add", text="Add Tracks Above Selected", icon="ADD_TRACK_ABOVE", props={"above_selected": True}),
        ]

        draw_entries(layout, context, entries)


class NLA_PT_TrackOrder(NLATrackToolsystemPanel):
    bl_label = "Ordering"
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


class NLA_PT_TrackCleanup(NLATrackToolsystemPanel):
    bl_label = "Cleanup"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_CHANNELS'

        entries = [
            OperatorEntry("anim.channels_clean_empty", icon="CLEAN_CHANNELS"),
            Separator,
            OperatorEntry("nla.tracks_delete", text="Delete", icon="DELETE"),
        ]

        draw_entries(layout, context, entries)


class NLA_PT_Transform(NLAStripToolsystemPanel):
    bl_label = "Transform"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'

        entries = [
            OperatorEntry("transform.translate", icon="TRANSFORM_MOVE", props={"release_confirm": True}),
            OperatorEntry("transform.transform", text="Extend", icon="SHRINK_FATTEN", props={"mode": 'TIME_EXTEND'}),
            OperatorEntry("transform.resize", icon="TRANSFORM_SCALE"),
        ]

        draw_entries(layout, context, entries)


class NLA_PT_Snap(NLAStripToolsystemPanel):
    bl_label = "Snap"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'

        entries = [
            OperatorEntry("nla.snap", text="Current Frame", icon="SNAP_CURRENTFRAME", props={"type": 'CFRA'}),
            OperatorEntry("nla.snap", text="Nearest Frame", icon="SNAP_NEARESTFRAME", props={"type": 'NEAREST_FRAME'}),
            OperatorEntry("nla.snap", text="Nearest Second", icon="SNAP_NEARESTSECOND", props={"type": 'NEAREST_SECOND'}),
            OperatorEntry("nla.snap", text="Nearest Marker", icon="SNAP_NEARESTMARKER", props={"type": 'NEAREST_MARKER'}),
        ]

        draw_entries(layout, context, entries)


class NLA_PT_Edit(NLAStripToolsystemPanel):
    bl_label = "Edit"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'

        entries = [
            OperatorEntry("nla.duplicate", text="Duplicate", icon="DUPLICATE", props={"linked": False}),
            OperatorEntry("nla.duplicate", text="Duplicate Linked", icon="DUPLICATE", props={"linked": True}),
            OperatorEntry("nla.split", icon="SPLIT"),
            OperatorEntry("wm.call_panel", text="Rename", icon="RENAME", props={"name": 'TOPBAR_PT_name', "keep_open": False}),
            Separator,
            OperatorEntry("nla.mute_toggle", icon="MUTE_IPO_ON"),
            OperatorEntry("nla.make_single_user", icon="MAKE_SINGLE_USER"),
            Separator,
            OperatorEntry("nla.delete", icon="DELETE"),
        ]

        draw_entries(layout, context, entries)


class NLA_PT_Arrange(NLAStripToolsystemPanel):
    bl_label = "Arrange"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'

        entries = [
            OperatorEntry("nla.swap", icon="SWAP"),
            OperatorEntry("nla.move_up", icon="MOVE_UP"),
            OperatorEntry("nla.move_down", icon="MOVE_DOWN"),
        ]

        draw_entries(layout, context, entries)


class NLA_PT_ScaleSync(NLAStripToolsystemPanel):
    bl_label = "Scale and Sync"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'

        entries = [
            OperatorEntry("nla.apply_scale", icon="APPLYSCALE"),
            OperatorEntry("nla.clear_scale", icon="CLEARSCALE"),
            OperatorEntry("nla.action_sync_length", icon="SYNC", props={"active": False}),
        ]

        draw_entries(layout, context, entries)


class NLA_PT_BakeTweak(NLAStripToolsystemPanel):
    bl_label = "Bake and Tweak"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'

        entries = [
            OperatorEntry("nla.bake", text="Bake Action", icon="BAKE_ACTION"),
            Separator,
            OperatorEntry("anim.channels_clean_empty", icon="CLEAN_CHANNELS"),
        ]
        if not context.scene.is_nla_tweakmode:
            entries += [
                Separator,
                OperatorEntry("nla.tweakmode_enter", text="Tweak Action (Lower Stack)", icon="ACTION_TWEAK", props={"use_upper_stack_evaluation": False}),
            ]

        draw_entries(layout, context, entries)


classes = (
    NLA_PT_AddStrip,
    NLA_PT_AddMeta,
    NLA_PT_AddTrack,
    NLA_PT_TrackOrder,
    NLA_PT_TrackCleanup,
    NLA_PT_Transform,
    NLA_PT_Snap,
    NLA_PT_Edit,
    NLA_PT_Arrange,
    NLA_PT_ScaleSync,
    NLA_PT_BakeTweak,
)


if __name__ == "__main__":  # only for live edit.
    from bpy.utils import register_class
    for cls in classes:
        register_class(cls)