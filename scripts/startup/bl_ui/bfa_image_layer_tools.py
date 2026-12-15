# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later

# BFA - paint layers: the tools of the Image Editor for the active layer of a LAYERED image (View and Paint mode):
# Move, Rotate, Scale (the 2D gizmo groups and the transform operators of the UV Editor, working on the
# layer through transform_convert_bfa_image_layer.cc) and the layer cage tool "Transform" (one cage, the layer's own rectangle)
# (image_bfa_layer_gizmo.cc). This whole file is Bforartists code; space_toolsystem_toolbar.py imports `layer_tools`
# and lists it in the tool lists of 'VIEW' and 'PAINT'. The tools are offered only when the shown image is layered
# (a tool list item may be a function of the context), so a plain image, UV editing and mask editing see no change.
# Not offered with a paint curve brush either (that brush transforms its own curve with the same operators).

import bpy
from bl_ui.space_toolsystem_common import ToolDef


def register_props():
    """The two options of the layer transform tools, TOOL STATE and not content of the painting: Scene properties
    (ID system properties, no DNA, saved with the file like Blender's own tool settings), read by the native code
    (`auto_apply_get`, `orientation_global_get`). Changing them writes no image: no signature, version or stale
    change. One setting per scene, for every image. `Image.bfa_layers.auto_apply` / `.orientation` stay as aliases for
    scripts."""
    from bpy.props import BoolProperty, EnumProperty
    bpy.types.Scene.bfa_layer_auto_apply = BoolProperty(
        name="Auto Apply",
        description="Apply the transform to the layer's pixels as soon as a transform is finished, so the layer can "
        "be painted on at once. This resamples the pixels and crops what leaves the canvas, one Ctrl+Z undoes it",
    )
    bpy.types.Scene.bfa_layer_orientation = EnumProperty(
        name="Orientation",
        # BFA - paint layers (round 14): Global acts again on Scale and the cage (round 8 had limited it to Move because a
        # stretch along the canvas axes of a rotated layer is a shear; the result is applied to the pixels now, nothing is stored). Lost if
        # reverted: the tooltip promises a Global scale that does not exist.
        description="Axes of the layer transform tools: Move, Scale and the cage follow the layer's own axes (Local) or the canvas axes (Global)",
        items=[
            ('LOCAL', "Local", "Move along the axes of the layer: the arrows and the X / Y constraints follow its rotation",
             'ORIENTATION_LOCAL', 0),
            ('GLOBAL', "Global", "Move and scale along the axes of the canvas. A non-uniform scale of a rotated layer skews it and is applied to the pixels",
             'ORIENTATION_GLOBAL', 1),
        ],
    )


def _layer_auto_apply_row(context, layout):
    """The Auto Apply option of the layer transform tools: a checkbox left of its label (tool state, see
    #register_props)."""
    layers = getattr(getattr(context.space_data, "image", None), "bfa_layers", None)
    if layers is not None and layers.is_layered:
        layout.use_property_split = False
        layout.prop(context.scene, "bfa_layer_auto_apply", text="Auto Apply")


def _layer_orientation_row(context, layout):
    """The orientation of the layer transform tools in the tool header row, a dropdown with the orientation icons like the
    3D View and the UV tools show it: Local (the layer's axes, default) or Global (the canvas axes)."""
    layers = getattr(getattr(context.space_data, "image", None), "bfa_layers", None)
    if layers is not None and layers.is_layered:
        layout.prop(context.scene, "bfa_layer_orientation", text="")


def _layer_tool_settings(context, layout, _tool):
    """Tool settings of Move, Rotate, Scale and Transform on a layer: placement fields, Auto Apply, Apply / Clear."""
    image = getattr(context.space_data, "image", None)
    layers = getattr(image, "bfa_layers", None)
    act = layers.active if (layers is not None and layers.is_layered) else None
    if act is None:
        return
    if act.is_group:
        layout.label(text="Select a layer of a layered image")
        return
    _layer_orientation_row(context, layout)
    _layer_auto_apply_row(context, layout)


class _defs_image_layer_transform:

    @ToolDef.from_fn
    def translate_layer():
        return dict(
            idname="builtin.move",
            label="Move",
            icon="ops.transform.translate",
            widget="IMAGE_GGT_gizmo2d_translate",
            operator="transform.translate",
            keymap="Image Editor Tool: Uv, Move",
            draw_settings=_layer_tool_settings,
        )

    @ToolDef.from_fn
    def rotate_layer():
        return dict(
            idname="builtin.rotate",
            label="Rotate",
            icon="ops.transform.rotate",
            widget="IMAGE_GGT_gizmo2d_rotate",
            operator="transform.rotate",
            keymap="Image Editor Tool: Uv, Rotate",
            draw_settings=_layer_tool_settings,
        )

    @ToolDef.from_fn
    def scale_layer():
        return dict(
            idname="builtin.scale",
            label="Scale",
            icon="ops.transform.resize",
            widget="IMAGE_GGT_gizmo2d_resize",
            operator="transform.resize",
            keymap="Image Editor Tool: Uv, Scale",
            draw_settings=_layer_tool_settings,
        )

    @ToolDef.from_fn
    def transform_layer():
        def draw_settings(context, layout, _tool):
            image = getattr(context.space_data, "image", None)
            layers = getattr(image, "bfa_layers", None)
            act = layers.active if (layers is not None and layers.is_layered) else None
            if act is None or act.is_group:
                layout.label(text="Select a layer of a layered image")
                return
            _layer_orientation_row(context, layout)
            if context.scene.bfa_layer_orientation == 'GLOBAL':
                # BFA - paint layers (round 14): a plain label, no icon. The destructive case is named where Global is chosen.
                layout.label(text="Global scale of a rotated layer is applied to the pixels")
            layout.prop(act, "offset", index=0, text="Offset X")
            layout.prop(act, "offset", index=1, text="Offset Y")
            layout.prop(act, "scale", text="Scale")
            layout.prop(act, "rotation", text="Rotation")
            _layer_auto_apply_row(context, layout)
            # Operators carry icons; the same operators are in the Layers panel, the layer menu and the tool shelf.
            # BFA - Apply: the existing "Apply All" transform icon, Clear: the "Clear User Transforms" icon, both fit
            # a layer transform better than the stand-ins CHECKMARK / CLEAR, so no new icon is drawn.
            layout.separator()
            layout.operator("image.bfa_layer_transform_apply", icon='APPLYALL')
            layout.operator("image.bfa_layer_transform_clear", icon='NODE_TRANSFORM_CLEAR')

        return dict(
            idname="builtin.layer_transform",
            label="Transform",
            description=(
                "Move, rotate and scale the active layer of a layered image with a cage. "
                "Local: the cage follows the layer and scales along its own axes; Global: the box around the layer, "
                "scaling along the canvas axes (a non-uniform scale of a rotated layer skews it and is applied to the pixels). Apply Transform makes the layer paintable again"
            ),
            icon="ops.transform.transform",  # stand-in, needs its own icon
            widget="IMAGE_GGT_bfa_layer_transform",
            # No keymap default action, only for the gizmo!
            draw_settings=draw_settings,
        )


def poll_layered(context):
    """True when the tools are offered: the shown image is layered, not a paint curve brush. `None` (keymap and
    tool registration) offers everything."""
    if context is None:
        return True
    sima = context.space_data
    layers = getattr(getattr(sima, "image", None), "bfa_layers", None)
    if layers is None or not layers.is_layered:
        return False
    if sima.mode == 'PAINT':
        brush = context.tool_settings.image_paint.brush
        if brush is not None and brush.stroke_method == 'CURVE':
            return False
    return True


def layer_tools(context):
    """Tool list item: the layer tools when #poll_layered."""
    if poll_layered(context):
        yield from (
            _defs_image_layer_transform.translate_layer,
            _defs_image_layer_transform.rotate_layer,
            _defs_image_layer_transform.scale_layer,
            _defs_image_layer_transform.transform_layer,
        )
