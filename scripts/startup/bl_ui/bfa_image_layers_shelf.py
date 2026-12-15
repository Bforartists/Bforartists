# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - paint layers: tool shelf button helpers shared by the two prototype add-ons (layers and Paint Over). BFA-only file.
"""Tool shelf button helpers: entries drawn as text buttons (shelf wide) or an icon grid of 1, 2 or 3 per row.

A copy of bl_ui.space_toolsystem_common (toolsystem_column_count / OperatorEntry / draw_entries) with two additions the
prototype needs: ``depress`` (a toggle that is on is drawn pressed, so an icon-only button still shows its state) and
``FORCE_COLUMNS`` (tests draw a fixed column count). Kept as a copy so the layer code does not depend on the exact shape of
the built-in helper while it changes; merging the additions into the built-in helper is part of moving the code
into the built-in modules.
Invariant: panels using it are 'TOOLS' region panels with HIDE_BG; titles plain text, every button has an icon.
"""
import dataclasses

import bpy

# BFA - prototype: set by tests to draw a fixed column count (1..4) instead of measuring the region width.
FORCE_COLUMNS = None


def toolsystem_column_count(region, layout=None):
    """Copy of bl_ui.space_toolsystem_common.toolsystem_column_count (BFA)."""
    if FORCE_COLUMNS is not None:
        return FORCE_COLUMNS
    tear_off_width = getattr(layout, "tear_off_width", 0.0) if layout is not None else 0.0
    if tear_off_width > 0.0:
        width_scale = tear_off_width
        tabs_offset = 0.0
    else:
        system = bpy.context.preferences.system
        view2d = region.view2d
        view2d_scale = (view2d.region_to_view(1.0, 0.0)[0] - view2d.region_to_view(0.0, 0.0)[0])
        width_scale = region.width * view2d_scale / system.ui_scale
        show_tabs = getattr(bpy.context.space_data, 'show_toolshelf_tabs', True)
        tabs_offset = 0.0 if show_tabs else 20.0
    if width_scale > (200.0 - tabs_offset):
        return 4
    if width_scale > (160.0 - tabs_offset):
        return 3
    if width_scale > (120.0 - tabs_offset):
        return 2
    return 1


Separator = object()


@dataclasses.dataclass(slots=True)
class OperatorEntry:
    operator: str
    text: str = None
    icon: str = 'NONE'
    props: dict = None
    depress: bool = False

    def draw(self, layout, *, as_icon):
        if as_icon:
            op = layout.operator(self.operator, text="", icon=self.icon, depress=self.depress)
        else:
            op = layout.operator(self.operator, text=self.text, icon=self.icon, depress=self.depress)
        for key, value in (self.props or {}).items():
            setattr(op, key, value)


def draw_entries(layout, context, entries):
    column_count = toolsystem_column_count(context.region, layout)
    if column_count == 4:
        col = layout.column(align=True)
        col.scale_y = 2
        for entry in entries:
            if entry is Separator:
                col.separator(factor=0.5)
            else:
                entry.draw(col, as_icon=False)
        return
    index = 0
    col = layout.column(align=True)
    row = None
    for entry in entries:
        if entry is Separator:
            col = layout.column(align=True)
            row = col.row(align=True)
            row.scale_x = 2
            row.scale_y = 2
            row.alignment = 'LEFT'
            index = 0
            continue
        if index == 0:
            row = col.row(align=True)
            row.scale_x = 2
            row.scale_y = 2
            row.alignment = 'LEFT'
        entry.draw(row, as_icon=True)
        index = (index + 1) % column_count


def tab_poll(context):
    """The shelf tab panels show for Image Editor View and Paint mode while the shelf tabs are on."""
    sd = context.space_data
    if sd is None or sd.type != 'IMAGE_EDITOR':
        return False
    return (getattr(sd, "show_toolshelf_tabs", True) and sd.mode != 'UV'
            and getattr(sd, "ui_mode", 'VIEW') != 'MASK')


def tab_category_fix(classes):
    """Vanilla Blender has no HIDE_BG panel option (the Bforartists tool shelf tabs): fall back to the sidebar."""
    if 'HIDE_BG' not in bpy.types.Panel.bl_rna.properties['bl_options'].enum_items.keys():
        for c in classes:
            c.bl_region_type = 'UI'
            c.bl_options = set()
