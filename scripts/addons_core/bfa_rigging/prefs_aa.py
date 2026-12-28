# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7405: whether the tools' own lines and shapes are anti-aliased: Preferences > Viewport > Quality, Viewport Anti-Aliasing and Smooth Wires Overlay. Off means off.
The guide's buttons are Blender's button gizmos and its words are Blender's text: those follow Blender."""
import bpy


def smooth():
    system = bpy.context.preferences.system
    return system.viewport_aa != 'OFF' and system.use_overlay_smooth_wire
