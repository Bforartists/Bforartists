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
    import bpy
    # Auto Apply of the layer transform tools (cage, Move, Rotate, Scale, Transform): read by the native code as the ID
    # property "bfa_layer_auto_apply" of the scene, so it needs no DNA and survives save and load. A real implementation would
    # register it in bl_ui or as native RNA.
    bpy.types.Scene.bfa_layer_auto_apply = bpy.props.BoolProperty(
        name="Auto Apply", default=False,
        description="Apply the transform to the layer's pixels as soon as a transform is finished, so the layer can be painted "
                    "on at once. This resamples the pixels and crops what leaves the canvas; one Ctrl+Z undoes it")
    ops.register()
    ui.register()


def unregister():
    import bpy
    ui.unregister()
    ops.unregister()
    if hasattr(bpy.types.Scene, "bfa_layer_auto_apply"):
        del bpy.types.Scene.bfa_layer_auto_apply
