# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Whether the kit's own lines and shapes are anti-aliased: Preferences > Viewport > Quality, Viewport Anti-Aliasing and
Smooth Wires Overlay. Off means off. Button gizmos and text are Blender's and follow Blender.
"""
import bpy


def smooth():
    system = bpy.context.preferences.system
    return system.viewport_aa != 'OFF' and system.use_overlay_smooth_wire
