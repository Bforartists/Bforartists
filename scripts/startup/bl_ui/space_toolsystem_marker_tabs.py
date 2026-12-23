# SPDX-License-Identifier: GPL-2.0-or-later

# <pep8 compliant>

# BFA - Marker tab of the Tool Shelves, shared by the editors that have the Marker menu (#7390).
#
# The classes here are mix-ins, not panels: label, options and buttons of one panel each. An editor
# makes its panels from them, with its own base class for space type, category and poll:
#
#     class DOPESHEET_PT_markertab_marker(MarkerTabMarker, DopesheetMarkerPanel):
#         pass
#
# Used by space_dopesheet_tabs.py (Dope Sheet, Timeline) and space_sequencer_tabs.py (Sequencer).
# This file registers nothing, so it is not in the module list of bl_ui/__init__.py.
#
# The panels mirror marker_menu_generic (space_time.py) and NLA_MT_marker_select (space_nla.py): same
# operators in the same order, same icons. When the Marker menu changes (also through a weekly merge),
# update the matching mix-in here and every editor follows.
#
# Operator context: panels default to INVOKE_REGION_WIN, which is what the marker operators need.

from bl_ui.space_toolsystem_common import (
    Separator,
    OperatorEntry,
    SetOperatorContext,
    draw_entries,
)


class MarkerTabMarker:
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


class MarkerTabCamera:
    bl_label = "Camera"

    def draw(self, context):
        entries = (
            OperatorEntry("marker.camera_bind", text="Bind Camera to Markers", icon="MARKER_BIND"),
        )
        draw_entries(self.layout, context, entries)


class MarkerTabEdit:
    bl_label = "Rename and Move"

    def draw(self, context):
        entries = (
            OperatorEntry("wm.call_panel", text="Rename Marker", icon="RENAME",
                          props={'name': "TOPBAR_PT_name_marker", 'keep_open': False}),
            OperatorEntry("marker.move", text="Move Marker", icon="TRANSFORM_MOVE"),
        )
        draw_entries(self.layout, context, entries)


class MarkerTabSelect:
    bl_label = "Select Markers"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    def draw(self, context):
        entries = (
            OperatorEntry("marker.select_all", text="All", icon="SELECT_ALL", props={'action': 'SELECT'}),
            OperatorEntry("marker.select_all", text="None", icon="SELECT_NONE", props={'action': 'DESELECT'}),
            OperatorEntry("marker.select_all", text="Invert", icon="INVERSE", props={'action': 'INVERT'}),
            Separator,
            # Executed directly: the invoke passes the click through when the mouse x is over a
            # marker, and from the shelf the mouse maps to frames outside the view, so it could do
            # nothing.
            SetOperatorContext('EXEC_REGION_WIN'),
            OperatorEntry("marker.select_leftright", text="Before Current Frame", icon="BEFORE_CURRENT_FRAME",
                          props={'mode': 'LEFT'}),
            OperatorEntry("marker.select_leftright", text="After Current Frame", icon="AFTER_CURRENT_FRAME",
                          props={'mode': 'RIGHT'}),
        )
        draw_entries(self.layout, context, entries)


class MarkerTabJump:
    bl_label = "Jump"

    def draw(self, context):
        entries = (
            OperatorEntry("screen.marker_jump", text="Jump to Next Marker", icon="NEXT_KEYFRAME",
                          props={'next': True}),
            OperatorEntry("screen.marker_jump", text="Jump to Previous Marker", icon="PREV_KEYFRAME",
                          props={'next': False}),
        )
        draw_entries(self.layout, context, entries)
