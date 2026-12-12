# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
bl_info = {
    "name": "Paint Layers (spike)",
    "author": "Bforartists research spike",
    "version": (0, 1, 0),
    "blender": (5, 0, 0),
    "location": "Image Editor > Sidebar > Layers",
    "description": "Layers panel of the paint layers prototype: a thin UI on the native image.bfa_* operators (see FORMAT.md)",
    "category": "Image",
}

import importlib

from . import blend_np, stack, ora, ops, ui

if "bpy" in locals():
    for m in (blend_np, stack, ora, ops, ui):
        importlib.reload(m)


def register():
    ops.register()
    ui.register()


def unregister():
    ui.unregister()
    ops.unregister()
