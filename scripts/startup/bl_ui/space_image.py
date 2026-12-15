# SPDX-FileCopyrightText: 2009-2023 Blender Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

import bpy
import math

# BFA - paint layers: named draw slots for the layered image controls (header centre, Image menu, Layer menu). Empty
# unless the paint layers code is loaded, so with it off every slot call below draws nothing.
from bl_ui import bfa_image_layers_hooks as _bfa_layer_hooks
# BFA - end

# BFA - Added icons and floated properties left

from bpy.types import (
    AssetShelf,
    Header,
    Menu,
    Panel,
    UIList,
)
from bl_ui.properties_paint_common import (
    UnifiedPaintPanel,
    draw_brush_radial_controls,  # BFA - brush control entries shared with the 3D view (#5931)
    draw_stencil_texture_controls,  # BFA - stencil menu entries shared with the 3D view (#5931)
    brush_texture_settings,
    brush_basic_texpaint_settings,
    brush_settings,
    brush_settings_advanced,
    draw_color_settings,
    ClonePanel,
    BrushSelectPanel,
    TextureMaskPanel,
    ColorPalettePanel,
    StrokePanel,
    SmoothStrokePanel,
    ShapePanel,
    DisplayPanel,
    BrushAssetShelf,
)
from bl_ui.properties_grease_pencil_common import (
    AnnotationDataPanel,
)
from bl_ui.space_toolsystem_common import (
    ToolActivePanelHelper,
)

from bpy.app.translations import (
    contexts as i18n_contexts,
    pgettext_iface as iface_,
)


class ImagePaintPanel(UnifiedPaintPanel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "UI"


class BrushButtonsPanel(UnifiedPaintPanel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "UI"

    @classmethod
    def poll(cls, context):
        tool_settings = context.tool_settings.image_paint
        return tool_settings.brush


class IMAGE_PT_active_tool(Panel, ToolActivePanelHelper):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "UI"
    bl_category = "Tool"


# BFA - menu
class IMAGE_MT_view_legacy(Menu):
    bl_label = "Legacy"

    def draw(self, context):
        layout = self.layout

        layout.operator("uv.cursor_set", text="Set 2D Cursor", icon="CURSOR")


# BFA - heavily modified, most props moved to options
class IMAGE_MT_view(Menu):
    bl_label = "View"

    def draw(self, context):
        layout = self.layout

        sima = context.space_data
        uv = sima.uv_editor
        tool_settings = context.tool_settings
        paint = tool_settings.image_paint

        show_uvedit = sima.show_uvedit
        show_render = sima.show_render
        show_maskedit = sima.show_maskedit

        layout.prop(sima, "show_region_toolbar")
        layout.prop(sima, "show_region_ui")
        layout.prop(sima, "show_region_tool_header")
        layout.prop(sima, "show_region_asset_shelf")
        layout.prop(sima, "show_region_hud")
        if sima.mode == "UV":
            layout.prop(sima, "show_toolshelf_tabs")

        layout.separator()

        # BFA - the view menu is shared between uv and image editor
        # and uv editor has a 3d cursor tool in the shelf. So legacy ...
        if sima.mode != "UV":
            if sima.ui_mode == "MASK":
                layout.operator("uv.cursor_set", text="Set 2D Cursor", icon="CURSOR")
        else:
            layout.menu("IMAGE_MT_view_legacy")

        layout.separator()

        layout.menu("IMAGE_MT_view_annotations")

        layout.separator()

        layout.operator("image.view_zoom_in", text="Zoom In", icon="ZOOM_IN")
        layout.operator("image.view_zoom_out", text="Zoom Out", icon="ZOOM_OUT")
        layout.operator("image.view_zoom_border", icon="ZOOM_BORDER")

        layout.separator()

        layout.menu("IMAGE_MT_view_zoom")

        layout.separator()

        if show_uvedit or show_maskedit:
            layout.operator("image.view_selected", text="View Selected", icon="VIEW_SELECTED")

        layout.operator("image.view_all", text="Frame All", icon="VIEWALL")
        layout.operator("image.view_all", text="View Fit", icon="VIEW_FIT").fit_view = True

        if sima.mode != "UV":
            if sima.ui_mode == "MASK":
                layout.operator("image.view_center_cursor", text="Center View to Cursor", icon="CENTERTOCURSOR")
        elif sima.mode == "UV":
            layout.operator("image.view_center_cursor", text="Center View to Cursor", icon="CENTERTOCURSOR")
            layout.operator("image.view_cursor_center", icon="CURSORTOCENTER")

        layout.separator()

        if show_render:
            layout.operator("image.render_border", icon="RENDERBORDER")
            layout.operator("image.clear_render_border", icon="RENDERBORDER_CLEAR")

            layout.separator()

            layout.operator("image.cycle_render_slot", text="Render Slot Cycle Next", icon="FRAME_NEXT")
            layout.operator(
                "image.cycle_render_slot", text="Render Slot Cycle Previous", icon="FRAME_PREV"
            ).reverse = True

        layout.separator()

        if paint.brush and (context.image_paint_object or sima.mode == "PAINT"):
            layout.prop(tool_settings, "show_uv_local_view", text="Show Same Material")

        layout.menu("INFO_MT_area")
        layout.menu("IMAGE_MT_view_pie_menus")


# BFA - Hidden legacy operators exposed to GUI
class IMAGE_MT_view_annotations(Menu):
    bl_label = "Annotations (Legacy)"

    def draw(self, context):
        layout = self.layout

        layout.operator(
            "gpencil.annotate",
            text="Draw Annotation",
            icon="PAINT_DRAW",
        ).mode = "DRAW"
        layout.operator("gpencil.annotate", text="Draw Line Annotation", icon="PAINT_DRAW_LINE").mode = "DRAW_STRAIGHT"
        layout.operator("gpencil.annotate", text="Draw Polyline Annotation", icon="PAINT_DRAW_POLY").mode = "DRAW_POLY"
        layout.operator("gpencil.annotate", text="Erase Annotation", icon="ERASE").mode = "ERASER"

        layout.separator()

        layout.operator("gpencil.annotation_add", text="Add Annotation Layer", icon="ADD")
        layout.operator(
            "gpencil.annotation_active_frame_delete", text="Erase Annotation Active Keyframe", icon="DELETE"
        )


class IMAGE_MT_view_pie_menus(Menu):
    bl_label = "Pie Menus"

    def draw(self, _context):
        layout = self.layout

        layout.operator("wm.call_menu_pie", text="Region Toggle", icon="MENU_PANEL").name = "WM_MT_region_toggle_pie"
        layout.operator("wm.call_menu_pie", text="Pivot", icon="MENU_PANEL").name = "IMAGE_MT_pivot_pie"
        layout.operator("wm.call_menu_pie", text="UV's snap", icon="MENU_PANEL").name = "IMAGE_MT_uvs_snap_pie"
        layout.operator("wm.call_menu_pie", text="View", icon="MENU_PANEL").name = "IMAGE_MT_view_pie"


class IMAGE_MT_view_zoom(Menu):
    bl_label = "Zoom"

    def draw(self, context):
        layout = self.layout
        from math import isclose

        current_zoom = context.space_data.zoom_percentage
        ratios = ((1, 8), (1, 4), (1, 2), (1, 1), (2, 1), (4, 1), (8, 1))

        for a, b in ratios:
            ratio = a / b
            percent = ratio * 100.0
            layout.operator(
                "image.view_zoom_ratio",
                text=iface_("Zoom {:g}% ({:d}:{:d})").format(percent, a, b),  # BFA
                translate=False,
                icon="ZOOM_SET",  # BFA
            ).ratio = ratio


class IMAGE_MT_select(Menu):
    bl_label = "Select"

    def draw(self, _context):
        layout = self.layout

        layout.menu("IMAGE_MT_select_legacy")

        layout.operator("uv.select_all", text="All", icon="SELECT_ALL").action = "SELECT"
        layout.operator("uv.select_all", text="None", icon="SELECT_NONE").action = "DESELECT"
        layout.operator("uv.select_all", text="Invert", icon="INVERSE").action = "INVERT"

        layout.separator()

        layout.operator("uv.select_box", text="Box Select Pinned", icon="BORDER_RECT").pinned = True
        # BFA - moved to legacy
        # BFA - moved to legacy
        layout.operator_menu_enum("uv.select_lasso", "mode", text="Lasso Select")

        layout.separator()
        layout.operator("uv.select_linked", text="Linked", icon="LINKED")
        myop = layout.operator("uv.select_linked_pick", text="Linked Pick", icon="LINKED_PICK")
        myop.extend = True
        myop.deselect = False
        layout.operator("uv.shortest_path_select", text="Shortest Path", icon="SELECT_SHORTESTPATH")
        layout.operator("uv.shortest_path_pick", text="Shortest Path Pick", icon="SELECT_SHORTESTPATHPICK")

        layout.separator()
        layout.operator("uv.select_tile", text="Tile", icon="SELECT_TILE")
        layout.operator("uv.select_pinned", text="Pinned", icon="PINNED")
        layout.operator("uv.select_split", text="Split", icon="SPLIT")
        layout.operator("uv.select_overlap", text="Overlap", icon="OVERLAP")
        layout.operator("uv.select_similar", text="Similar", icon="SIMILAR")
        #layout.menu("IMAGE_MT_select_all_by_trait") # BFA - not used, these are exposed to top level

        layout.separator()
        layout.menu("IMAGE_MT_select_more_less")


# BFA - not used
class IMAGE_MT_select_all_by_trait(Menu):
    bl_label = "Select All by Trait"

    def draw(self, _context):
        layout = self.layout
        layout.operator("uv.select_tile", text="Tile", icon="SELECT_TILE")
        layout.operator("uv.select_pinned", text="Pinned", icon="PINNED")
        layout.operator("uv.select_split", text="Split", icon="SPLIT")
        layout.operator("uv.select_overlap", text="Overlap", icon="OVERLAP")
        layout.operator("uv.select_by_winding", text="Winding", icon="WINDING")

# BFA - menu
class IMAGE_MT_select_more_less(Menu):
    bl_label = "More/Less"

    def draw(self, _context):
        layout = self.layout

        layout.operator("uv.select_more", text="More", icon="SELECTMORE")
        layout.operator("uv.select_less", text="Less", icon="SELECTLESS")


# BFA - Start select similiar
class IMAGE_MT_select_similar(Menu):
    bl_label = "Select Similar"

    def draw(self, context):
        layout = self.layout
        uv_island = context.tool_settings.use_uv_selected_island
        mode = bpy.context.tool_settings.uv_select_mode

        layout.operator_context = "INVOKE_REGION_WIN"
        layout.operator_context = "INVOKE_DEFAULT"
        layout.operator("uv.select_similar", text="Floating Menu", icon="SIMILAR")
        layout.separator()
        if uv_island:
            # Detects if it's in Island mode
            layout.operator("uv.select_similar_bfa", text="Area", icon="AREA").type = "AREA"
            layout.operator("uv.select_similar_bfa", text="Area 3D", icon="AREA").type = "AREA_3D"
            layout.operator("uv.select_similar_bfa", text="Amount of Faces", icon="WINDING").type = "FACE"
        elif mode == "EDGE":
            # Detects if it's in Edge mode
            layout.operator("uv.select_similar_bfa", text="Length", icon="PARTICLEBRUSH_LENGTH").type = "LENGTH"
            layout.operator("uv.select_similar_bfa", text="Length 3D", icon="PARTICLEBRUSH_LENGTH").type = "LENGTH_3D"
            layout.operator("uv.select_similar_bfa", text="Pinned", icon="PINNED").type = "PIN"
        elif mode == "FACE":
            # Detects if it's in Face mode
            layout.operator("uv.select_similar_bfa", text="Area", icon="AREA").type = "AREA"
            layout.operator("uv.select_similar_bfa", text="Area 3D", icon="AREA").type = "AREA_3D"
            layout.operator("uv.select_similar_bfa", text="Material", icon="MATERIAL_DATA").type = "MATERIAL"
            layout.operator("uv.select_similar_bfa", text="Object", icon="OBJECT_DATA").type = "OBJECT"
            layout.operator("uv.select_similar_bfa", text="Polygon Sides", icon="SELECT_FACES_BY_SIDE").type = "SIDES"
            layout.operator("uv.select_similar_bfa", text="Winding", icon="WINDING").type = "WINDING"
        else:
            # Detects if it's in Vertex mode, the default
            layout.operator("uv.select_similar_bfa", text="Pinned", icon="PINNED").type = "PIN"


# BFA - End of changes


class IMAGE_MT_select_legacy(Menu):
    bl_label = "Legacy"

    def draw(self, _context):
        layout = self.layout

        layout.operator("uv.select_box", text="Box Select", icon="BORDER_RECT").pinned = False
        layout.operator("uv.select_circle", icon="CIRCLE_SELECT")

# BFA - not used
class IMAGE_MT_select_linked(Menu):
    bl_label = "Select Linked"

    def draw(self, _context):
        layout = self.layout

        layout.operator("uv.select_linked", text="Linked", icon="LINKED")
        layout.operator("uv.shortest_path_select", text="Shortest Path", icon="LINKED")


# BFA - menu
class IMAGE_MT_brush(Menu):
    bl_label = "Brush"

    def draw(self, context):
        layout = self.layout

        brush = context.tool_settings.image_paint.brush

        # BFA - same message as VIEW3D_MT_brush (#5931)
        if not brush:
            layout.label(text="No Brush selected. Please select a brush first", icon="STATUS_INFO")
            return

        # BFA - brush controls with their hotkeys, shared with VIEW3D_MT_brush (#5931)
        draw_brush_radial_controls(layout, "image_paint")
        layout.operator("paint.sample_color", text="Color Picker", icon="EYEDROPPER")

        draw_stencil_texture_controls(layout, brush)


class IMAGE_MT_image(Menu):
    bl_label = "Image"

    def draw(self, context):
        import sys

        layout = self.layout

        sima = context.space_data
        ima = sima.image
        show_render = sima.show_render

        # BFA - paint layers: "New Layered" directly above "New". Lost: no way to start a layered image from the menu.
        _bfa_layer_hooks.draw("image_new", layout, context)
        # BFA - end
        layout.operator("image.new", text="New", icon="IMAGE_DATA", text_ctxt=i18n_contexts.id_image)
        layout.operator("image.open", text="Open", icon="FILE_FOLDER")
        # BFA - paint layers: Import OpenRaster right below the untouched Open entry (.ora files open through it, by
        # drag and drop, or Image > Open of a layered image is not changed). Lost: no menu entry for .ora files.
        _bfa_layer_hooks.draw("image_open_end", layout, context)
        # BFA - end

        layout.operator("image.read_viewlayers", icon="RENDERLAYERS")

        if ima:
            layout.separator()

            if not show_render:
                layout.operator("image.replace", text="Replace", icon="FILE_FOLDER")
                layout.operator("image.reload", text="Reload", icon="FILE_REFRESH")

            # bfa TODO: move this to image.external_edit poll
            # bfa - hide dysfunctional tools and settings for render result
            import os

            can_edit = True

            if ima.packed_file:
                can_edit = False

            if sima.type == "IMAGE_EDITOR":
                filepath = ima.filepath_from_user(image_user=sima.image_user)
            else:
                filepath = ima.filepath

            filepath = bpy.path.abspath(filepath, library=ima.library)

            filepath = os.path.normpath(filepath)

            if not filepath:
                can_edit = False

            if not os.path.exists(filepath) or not os.path.isfile(filepath):
                can_edit = False

            if can_edit:
                layout.operator("image.external_edit", text="Edit Externally", icon="EDIT_EXTERNAL")

        layout.separator()

        has_image_clipboard = False
        if (sys.platform[:3] == "win") or (sys.platform == "darwin"):
            has_image_clipboard = True
        else:
            from _bpy import _ghost_backend

            if _ghost_backend() == "WAYLAND":
                has_image_clipboard = True
            del _ghost_backend

        if has_image_clipboard:
            layout.operator("image.clipboard_copy", text="Copy", icon='COPYDOWN')
            layout.operator("image.clipboard_paste", text="Paste", icon='PASTEDOWN')
            layout.separator()

        if ima:
            layout.operator("image.save", icon="FILE_TICK")
            layout.operator("image.save_as", icon="SAVE_AS")
            layout.operator("image.save_as", text="Save a Copy", icon="SAVE_COPY").copy = True
            # BFA - paint layers (fix round 8 item 14): Save Layered Image / Save Layered Image As... (OpenRaster) after the
            # three upstream save entries, which keep their order (Save, Save As, Save a Copy); the hook lines are the only
            # insertion. Lost: no menu entry to save a layered image as .ora.
            _bfa_layer_hooks.draw("image_save_end", layout, context)
            # BFA - end

        if ima and ima.source == "SEQUENCE":
            layout.operator("image.save_sequence", icon="SAVE_All")

        layout.operator("image.save_all_modified", text="Save All Images", icon="SAVE_ALL")

        # BFA - hide disfunctional tools and settings for render result
        if ima:
            if ima.type != "RENDER_RESULT":
                layout.separator()

                layout.menu("IMAGE_MT_image_invert")
                layout.operator("image.resize", text="Resize", icon="MAN_SCALE")
                layout.menu("IMAGE_MT_image_transform")
                # BFA - paint layers: Convert to Layered Image / Flatten to Image.
                _bfa_layer_hooks.draw("image_edit", layout, context)
                # BFA - end

                if not show_render:
                    if ima.packed_file:
                        if ima.filepath:
                            layout.separator()
                            layout.operator("image.unpack", text="Unpack", icon="PACKAGE")
                    else:
                        layout.separator()
                        layout.operator("image.pack", text="Pack", icon="PACKAGE")

                if context.area.ui_type == "IMAGE_EDITOR":
                    layout.separator()

        if ima and context.area.ui_type == "IMAGE_EDITOR":
            layout.separator()
            layout.operator("palette.extract_from_image", text="Extract Palette", icon="PALETTE")


class IMAGE_MT_image_transform(Menu):
    bl_label = "Transform"

    def draw(self, _context):
        layout = self.layout
        layout.operator("image.flip", text="Flip Horizontally", icon="FLIP_Y").use_flip_x = True
        layout.operator("image.flip", text="Flip Vertically", icon="FLIP_X").use_flip_y = True
        layout.separator()
        layout.operator(
            "image.rotate_orthogonal", text="Rotate Clockwise 90\u00b0", icon="ROTATE_PLUS_90"
        ).degrees = "90"
        layout.operator(
            "image.rotate_orthogonal", text="Rotate Counter-Clockwise 90\u00b0", icon="ROTATE_MINUS_90"
        ).degrees = "270"
        layout.operator("image.rotate_orthogonal", text="Rotate Flip 180\u00b0", icon="FLIP").degrees = "180"


class IMAGE_MT_image_invert(Menu):
    bl_label = "Invert"

    def draw(self, _context):
        layout = self.layout

        props = layout.operator("image.invert", text="Invert Image Colors", icon="IMAGE_RGB")
        props.invert_r = True
        props.invert_g = True
        props.invert_b = True

        layout.separator()

        layout.operator("image.invert", text="Invert Red Channel", icon="RGB_RED").invert_r = True
        layout.operator("image.invert", text="Invert Green Channel", icon="RGB_GREEN").invert_g = True
        layout.operator("image.invert", text="Invert Blue Channel", icon="RGB_BLUE").invert_b = True
        layout.operator("image.invert", text="Invert Alpha Channel", icon="IMAGE_ALPHA").invert_a = True


class IMAGE_MT_uvs_showhide(Menu):
    bl_label = "Show/Hide Faces"

    def draw(self, _context):
        layout = self.layout

        layout.operator("uv.reveal", icon="HIDE_OFF")
        layout.operator("uv.hide", text="Hide Selected", icon="HIDE_ON").unselected = False
        layout.operator("uv.hide", text="Hide Unselected", icon="HIDE_UNSELECTED").unselected = True


class IMAGE_MT_uvs_transform(Menu):
    bl_label = "Transform"

    def draw(self, _context):
        layout = self.layout

        # BFA - Conditional to define what selection mode you're in for the slide operators
        context = bpy.context
        ts = context.tool_settings
        if ts.use_uv_select_sync:
            is_vert_mode, is_edge_mode, _ = ts.mesh_select_mode
        else:
            uv_select_mode = ts.uv_select_mode
            is_vert_mode = uv_select_mode == "VERTEX"
            is_edge_mode = uv_select_mode == "EDGE"
            # is_face_mode = uv_select_mode == 'FACE'
            # is_island_mode = uv_select_mode == 'ISLAND'

        layout.operator_context = "EXEC_REGION_WIN"
        layout.operator("transform.rotate", text="Rotate Clockwise 90\u00b0", icon="ROTATE_PLUS_90").value = math.pi / 2
        layout.operator("transform.rotate", text="Rotate Counter-Clockwise 90\u00b0", icon="ROTATE_MINUS_90").value = (
            math.pi / -2
        )
        layout.operator_context = "INVOKE_DEFAULT"

        layout.separator()

        layout.operator("transform.shear", icon="SHEAR")
        layout.separator()

        if is_vert_mode or is_edge_mode:  # BFA - now conditional based on context, for consistency
            layout.operator_context = "INVOKE_DEFAULT"
            if is_vert_mode:
                layout.operator("transform.vert_slide", icon="SLIDE_VERTEX")
            if is_edge_mode:
                layout.operator("transform.edge_slide", icon="SLIDE_EDGE")

        layout.separator()

        layout.operator("uv.randomize_uv_transform", icon="RANDOMIZE")


class IMAGE_MT_uvs_snap(Menu):
    bl_label = "Snap"

    def draw(self, _context):
        layout = self.layout

        layout.operator_context = "EXEC_REGION_WIN"

        layout.operator("uv.snap_selected", text="Selected to Pixels", icon="SNAP_TO_PIXELS").target = "PIXELS"
        layout.operator("uv.snap_selected", text="Selected to Cursor", icon="SELECTIONTOCURSOR").target = "CURSOR"
        layout.operator(
            "uv.snap_selected", text="Selected to Cursor (Offset)", icon="SELECTIONTOCURSOROFFSET"
        ).target = "CURSOR_OFFSET"
        layout.operator(
            "uv.snap_selected", text="Selected to Adjacent Unselected", icon="SNAP_TO_ADJACENT"
        ).target = "ADJACENT_UNSELECTED"

        layout.separator()

        layout.operator("uv.snap_cursor", text="Cursor to Pixels", icon="CURSOR_TO_PIXELS").target = "PIXELS"
        layout.operator("uv.snap_cursor", text="Cursor to Selected", icon="CURSORTOSELECTION").target = "SELECTED"
        layout.operator("uv.snap_cursor", text="Cursor to Origin", icon="ORIGIN_TO_CURSOR").target = "ORIGIN"


class IMAGE_MT_uvs_mirror(Menu):
    bl_label = "Mirror"
    bl_translation_context = i18n_contexts.operator_default

    def draw(self, _context):
        layout = self.layout

        layout.operator("uv.copy_mirrored_faces", icon="COPYMIRRORED")

        layout.separator()

        layout.operator_context = "EXEC_REGION_WIN"

        layout.operator("transform.mirror", text="X Axis", icon="MIRROR_X").constraint_axis[0] = True
        layout.operator("transform.mirror", text="Y Axis", icon="MIRROR_Y").constraint_axis[1] = True


class IMAGE_MT_uvs_align(Menu):
    bl_label = "Align"

    def draw(self, _context):
        layout = self.layout

        layout.operator_enum("uv.align", "axis")
        layout.separator()
        layout.operator("uv.align_rotation", text="Align Rotation", icon="DRIVER_ROTATIONAL_DIFFERENCE")


class IMAGE_MT_uvs_merge(Menu):
    bl_label = "Merge"

    def draw(self, _context):
        layout = self.layout

        layout.operator("uv.weld", text="At Center", icon="MERGE_CENTER")
        # Mainly to match the mesh menu.
        layout.operator("uv.snap_selected", text="At Cursor", icon="MERGE_CURSOR").target = "CURSOR"

        layout.separator()

        layout.operator("uv.remove_doubles", text="By Distance", icon="REMOVE_DOUBLES")


# BFA - New menu: Move on Axis split into positive/negative X/Y operators
class IMAGE_MT_uvs_move(Menu):
    bl_label = "Move"

    def draw(self, _context):
        layout = self.layout
        layout.operator_context = "EXEC_REGION_WIN"

        # Positive
        layout.label(text="▶ +X")
        op = layout.operator("uv.move_on_axis", text="  Dynamic Grid", icon="SNAP_GRID")
        op.type = "DYNAMIC"
        op.axis = "X"
        op.distance = 1
        op = layout.operator("uv.move_on_axis", text="  Pixel", icon="SNAP_TO_PIXELS")
        op.type = "PIXEL"
        op.axis = "X"
        op.distance = 1
        op = layout.operator("uv.move_on_axis", text="  UDIM", icon="SNAPTOUDIM")
        op.type = "UDIM"
        op.axis = "X"
        op.distance = 1

        layout.separator()

        # Negative
        layout.label(text="◀ -X")
        op = layout.operator("uv.move_on_axis", text="  Dynamic Grid", icon="SNAP_GRID")
        op.type = "DYNAMIC"
        op.axis = "X"
        op.distance = -1
        op = layout.operator("uv.move_on_axis", text="  Pixel", icon="SNAP_TO_PIXELS")
        op.type = "PIXEL"
        op.axis = "X"
        op.distance = -1
        op = layout.operator("uv.move_on_axis", text="  UDIM", icon="SNAPTOUDIM")
        op.type = "UDIM"
        op.axis = "X"
        op.distance = -1

        layout.separator()

        layout.label(text="▲ +Y")
        op = layout.operator("uv.move_on_axis", text="  Dynamic Grid", icon="SNAP_GRID")
        op.type = "DYNAMIC"
        op.axis = "Y"
        op.distance = 1
        op = layout.operator("uv.move_on_axis", text="  Pixel", icon="SNAP_TO_PIXELS")
        op.type = "PIXEL"
        op.axis = "Y"
        op.distance = 1
        op = layout.operator("uv.move_on_axis", text="  UDIM", icon="SNAPTOUDIM")
        op.type = "UDIM"
        op.axis = "Y"
        op.distance = 1

        layout.separator()

        layout.label(text="▼ -Y")
        op = layout.operator("uv.move_on_axis", text="  Dynamic Grid", icon="SNAP_GRID")
        op.type = "DYNAMIC"
        op.axis = "Y"
        op.distance = -1
        op = layout.operator("uv.move_on_axis", text="  Pixel", icon="SNAP_TO_PIXELS")
        op.type = "PIXEL"
        op.axis = "Y"
        op.distance = -1
        op = layout.operator("uv.move_on_axis", text="  UDIM", icon="SNAPTOUDIM")
        op.type = "UDIM"
        op.axis = "Y"
        op.distance = -1


class IMAGE_MT_uvs_split(Menu):
    bl_label = "Split"

    def draw(self, _context):
        layout = self.layout

        layout.operator("uv.select_split", text="Selection", icon="SPLIT")


# BFA - Tooltip and operator for Clear Seam.
class IMAGE_MT_uvs_clear_seam(bpy.types.Operator):
    """Clears the UV Seam for selected edges"""  # blender will use this as a tooltip for menu items and buttons.

    bl_idname = "uv.clear_seam"  # unique identifier for buttons and menu items to reference.
    bl_label = "Clear Seam"  # display name in the interface.
    bl_options = {"REGISTER", "UNDO"}  # enable undo for the operator.

    def execute(self, context):  # execute() is called by blender when running the operator.
        bpy.ops.uv.mark_seam(clear=True)
        return {"FINISHED"}


class IMAGE_MT_uvs_unwrap(Menu):
    bl_label = "Unwrap"

    def draw(self, _context):
        layout = self.layout
        # BFA - exposed both methods to top level
        layout.operator_enum("uv.unwrap", "method")

        # It would be nice to do: `layout.operator_enum("uv.unwrap", "method")`
        # However the menu items don't have an "Unwrap" prefix, so inline the operators.
        # layout.operator("uv.unwrap", text="Unwrap Angle Based").method = 'ANGLE_BASED'
        # layout.operator("uv.unwrap", text="Unwrap Conformal").method = 'CONFORMAL'
        # layout.operator("uv.unwrap", text="Unwrap Minimum Stretch").method = 'MINIMUM_STRETCH'

        layout.separator()

        layout.operator_context = "INVOKE_DEFAULT"
        layout.operator("uv.smart_project", icon="MOD_UVPROJECT")
        layout.operator("uv.lightmap_pack", icon="LIGHTMAPPACK")
        layout.operator("uv.follow_active_quads", icon="FOLLOWQUADS")

        layout.separator()

        layout.operator_context = "EXEC_REGION_WIN"
        layout.operator("uv.cube_project", icon="CUBEPROJECT")
        layout.operator("uv.cylinder_project", icon="CYLINDERPROJECT")
        layout.operator("uv.sphere_project", icon="SPHEREPROJECT")


class IMAGE_MT_uvs(Menu):
    bl_label = "UV"

    def draw(self, context):
        layout = self.layout

        sima = context.space_data
        uv = sima.uv_editor

        layout.menu("IMAGE_MT_uvs_legacy")  # BFA - Menu

        layout.separator()

        layout.menu("IMAGE_MT_uvs_transform")
        layout.menu("IMAGE_MT_uvs_mirror")
        layout.menu("IMAGE_MT_uvs_snap")

        layout.separator()
        # BFA order of these group of ops changed so that the pin operators are in their own group.
        layout.operator("uv.pin", icon="PINNED").clear = False
        layout.operator("uv.pin", text="Unpin", icon="UNPINNED").clear = True
        layout.operator("uv.pin", text="Invert Pins", icon="INVERSE").invert = True

        layout.separator()

        layout.menu("IMAGE_MT_uvs_unwrap")
        layout.menu("IMAGE_MT_uvs_merge")
        layout.operator("uv.select_split", text="Split Selection", icon="SPLIT")

        layout.separator()

        # BFA: changed order of items in menu
        layout.operator_context = "INVOKE_REGION_WIN"
        layout.operator("uv.pack_islands", icon="PACKISLAND")

        layout.operator_context = "EXEC_REGION_WIN"
        layout.operator("uv.average_islands_scale", icon="AVERAGEISLANDSCALE")
        layout.operator("uv.minimize_stretch", icon="MINIMIZESTRETCH")

        layout.operator_context = 'INVOKE_REGION_WIN'
        layout.operator("uv.stitch", icon="STITCH")

        layout.operator("uv.arrange_islands", icon="UV_ISLANDALIGN")

        layout.separator()

        layout.operator_context = 'INVOKE_REGION_WIN'
        layout.operator("uv.custom_region_set", icon="RENDER_REGION")

        layout.separator()

        layout.operator("uv.mark_seam", icon="MARK_SEAM").clear = False
        layout.operator("uv.clear_seam", text="Clear Seam", icon="CLEAR_SEAM")
        layout.operator("uv.seams_from_islands", icon="SEAMSFROMISLAND")

        layout.separator()

        layout.menu("IMAGE_MT_uvs_align")
        layout.menu("IMAGE_MT_uvs_move")
        # layout.menu("IMAGE_MT_uvs_select_mode") # BFA - double as they are in the header

        layout.separator()

        layout.operator("uv.copy", icon='COPYDOWN')
        layout.operator("uv.paste", icon='PASTEDOWN')

        layout.separator()

        layout.menu("IMAGE_MT_uvs_showhide")
        layout.operator("uv.reset", icon="RESET")


# BFA - Menu
class IMAGE_MT_uvs_legacy(Menu):
    bl_label = "Legacy"

    def draw(self, context):
        layout = self.layout

        sima = context.space_data
        uv = sima.uv_editor

        layout.operator("uv.rip_move", text="Rip UVs and Move", icon="RIP")


# BFA - not used
class IMAGE_MT_uvs_select_mode(Menu):
    bl_label = "UV Select Mode"

    def draw(self, context):
        layout = self.layout

        layout.operator_context = "INVOKE_REGION_WIN"
        tool_settings = context.tool_settings

        # Do smart things depending on whether uv_select_sync is on.

        if tool_settings.use_uv_select_sync:
            props = layout.operator("wm.context_set_value", text="Vertex", icon="VERTEXSEL")
            props.value = "(True, False, False)"
            props.data_path = "tool_settings.mesh_select_mode"

            props = layout.operator("wm.context_set_value", text="Edge", icon="EDGESEL")
            props.value = "(False, True, False)"
            props.data_path = "tool_settings.mesh_select_mode"

            props = layout.operator("wm.context_set_value", text="Face", icon="FACESEL")
            props.value = "(False, False, True)"
            props.data_path = "tool_settings.mesh_select_mode"

        else:
            props = layout.operator("wm.context_set_string", text="Vertex", icon="UV_VERTEXSEL")
            props.value = "VERTEX"
            props.data_path = "tool_settings.uv_select_mode"

            props = layout.operator("wm.context_set_string", text="Edge", icon="UV_EDGESEL")
            props.value = "EDGE"
            props.data_path = "tool_settings.uv_select_mode"

            props = layout.operator("wm.context_set_string", text="Face", icon="UV_FACESEL")
            props.value = "FACE"
            props.data_path = "tool_settings.uv_select_mode"

        layout.separator()

        layout.prop(tool_settings, "use_uv_select_island", text="Island", icon="UV_ISLANDSEL")


class IMAGE_MT_uvs_context_menu(Menu):
    bl_label = "UV"

    def draw(self, context):
        layout = self.layout

        sima = context.space_data

        # UV Edit Mode
        if sima.show_uvedit:
            ts = context.tool_settings
            if ts.use_uv_select_sync:
                is_vert_mode, is_edge_mode, _ = ts.mesh_select_mode
            else:
                uv_select_mode = ts.uv_select_mode
                is_vert_mode = uv_select_mode == "VERTEX"
                is_edge_mode = uv_select_mode == "EDGE"
                # is_face_mode = uv_select_mode == 'FACE'
                # is_island_mode = ts.use_uv_select_island

            # Add
            layout.operator("uv.unwrap", icon="UNWRAP_ABF")
            layout.operator("uv.follow_active_quads", icon="FOLLOWQUADS")

            layout.separator()

            # Modify
            layout.operator("uv.pin", icon="PINNED").clear = False
            layout.operator("uv.pin", text="Unpin", icon="UNPINNED").clear = True
            layout.operator(
                "uv.pin", text="Invert Pins", icon="INVERSE"
            ).invert = True  # BFA - added for consistency with ehader menu

            layout.separator()

            layout.menu("IMAGE_MT_uvs_snap")

            layout.separator()

            layout.operator("transform.mirror", text="Mirror X", icon="MIRROR_X").constraint_axis[0] = True
            layout.operator("transform.mirror", text="Mirror Y", icon="MIRROR_Y").constraint_axis[1] = True

            layout.separator()

            layout.operator_enum("uv.align", "axis")  # W, 2/3/4.

            layout.separator()

            if is_vert_mode or is_edge_mode:
                layout.operator_context = "INVOKE_DEFAULT"

                if is_vert_mode:
                    layout.operator("transform.vert_slide", icon="SLIDE_VERTEX")

                if is_edge_mode:
                    layout.operator("transform.edge_slide", icon="SLIDE_EDGE")

                layout.operator_context = "EXEC_REGION_WIN"
                layout.separator()

            # Remove
            layout.menu("IMAGE_MT_uvs_merge")
            layout.operator_context = "INVOKE_REGION_WIN"
            layout.operator("uv.stitch", icon="STITCH")
            layout.operator_context = "EXEC_REGION_WIN"
            layout.menu("IMAGE_MT_uvs_split")


class IMAGE_MT_pivot_pie(Menu):
    bl_label = "Pivot Point"

    def draw(self, context):
        layout = self.layout
        pie = layout.menu_pie()

        sima = context.space_data

        # BFA - NOTE: We still using the old icon names, information https://projects.blender.org/blender/blender/pulls/153560 
        pie.prop_enum(sima, "pivot_point", value="CENTER")
        pie.prop_enum(sima, "pivot_point", value="CURSOR")
        pie.prop_enum(sima, "pivot_point", value="INDIVIDUAL_ORIGINS")
        pie.prop_enum(sima, "pivot_point", value="MEDIAN")


class IMAGE_MT_uvs_snap_pie(Menu):
    bl_label = "Snap"

    def draw(self, _context):
        layout = self.layout
        pie = layout.menu_pie()

        layout.operator_context = "EXEC_REGION_WIN"

        pie.operator(
            "uv.snap_cursor",
            text="Cursor to Pixels",
            icon="PIVOT_CURSOR",
        ).target = "PIXELS"
        pie.operator(
            "uv.snap_selected",
            text="Selected to Pixels",
            icon="RESTRICT_SELECT_OFF",
        ).target = "PIXELS"
        pie.operator(
            "uv.snap_cursor",
            text="Cursor to Selected",
            icon="PIVOT_CURSOR",
        ).target = "SELECTED"
        pie.operator(
            "uv.snap_selected",
            text="Selected to Cursor",
            icon="RESTRICT_SELECT_OFF",
        ).target = "CURSOR"
        pie.operator(
            "uv.snap_selected",
            text="Selected to Cursor (Offset)",
            icon="RESTRICT_SELECT_OFF",
        ).target = "CURSOR_OFFSET"
        pie.operator(
            "uv.snap_selected",
            text="Selected to Adjacent Unselected",
            icon="RESTRICT_SELECT_OFF",
        ).target = "ADJACENT_UNSELECTED"
        pie.operator(
            "uv.snap_cursor",
            text="Cursor to Origin",
            icon="PIVOT_CURSOR",
        ).target = "ORIGIN"


class IMAGE_MT_view_pie(Menu):
    bl_label = "View"

    def draw(self, context):
        layout = self.layout

        sima = context.space_data
        show_uvedit = sima.show_uvedit
        show_maskedit = sima.show_maskedit

        pie = layout.menu_pie()
        pie.operator("image.view_all")

        if show_uvedit or show_maskedit:
            pie.operator("image.view_selected", text="Frame Selected", icon="ZOOM_SELECTED")
            pie.operator("image.view_center_cursor", text="Center View to Cursor")
        else:
            # Add spaces so items stay in the same position through all modes.
            pie.separator()
            pie.separator()

        pie.operator("image.view_zoom_ratio", text="Zoom 1:1").ratio = 1
        pie.operator("image.view_all", text="Frame All Fit").fit_view = True


class IMAGE_HT_tool_header(Header):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "TOOL_HEADER"

    def draw(self, context):
        layout = self.layout

        self.draw_tool_settings(context)

        layout.separator_spacer()

        self.draw_mode_settings(context)

    def draw_tool_settings(self, context):
        layout = self.layout

        # Active Tool
        # -----------
        from bl_ui.space_toolsystem_common import ToolSelectPanelHelper

        tool = ToolSelectPanelHelper.draw_active_tool_header(context, layout)
        tool_mode = context.mode if tool is None else tool.mode

        # Object Mode Options
        # -------------------

        # Example of how tool_settings can be accessed as pop-overs.

        # TODO(campbell): editing options should be after active tool options
        # (obviously separated for from the users POV)
        draw_fn = getattr(_draw_tool_settings_context_mode, tool_mode, None)
        if draw_fn is not None:
            draw_fn(context, layout, tool)

        if tool_mode == "PAINT":
            if (tool is not None) and tool.use_brushes:
                layout.popover("IMAGE_PT_paint_settings_advanced")
                layout.popover("IMAGE_PT_tools_brush_texture")
                layout.popover("IMAGE_PT_tools_mask_texture")
                layout.popover("IMAGE_PT_paint_stroke")
                layout.popover("IMAGE_PT_tools_brush_shape")
                layout.popover("IMAGE_PT_tools_brush_display")

    def draw_mode_settings(self, context):
        layout = self.layout

        # Active Tool
        # -----------
        from bl_ui.space_toolsystem_common import ToolSelectPanelHelper

        tool = ToolSelectPanelHelper.tool_active_from_context(context)
        tool_mode = context.mode if tool is None else tool.mode

        if tool_mode == "PAINT":
            layout.popover_group(space_type="IMAGE_EDITOR", region_type="UI", context=".imagepaint_2d", category="")


class _draw_tool_settings_context_mode:
    @staticmethod
    def UV(context, layout, tool):
        if tool and tool.use_brushes:
            if context.mode == "EDIT_MESH":
                tool_settings = context.tool_settings
                uv_sculpt = tool_settings.uv_sculpt
                brush = uv_sculpt.brush
                if brush:
                    UnifiedPaintPanel.prop_unified(
                        layout,
                        context,
                        brush,
                        "size",
                        pressure_name="use_pressure_size",
                        unified_name="use_unified_size",
                        slider=True,
                        header=True,
                    )
                    UnifiedPaintPanel.prop_unified(
                        layout,
                        context,
                        brush,
                        "strength",
                        pressure_name="use_pressure_strength",
                        unified_name="use_unified_strength",
                        slider=True,
                        header=True,
                    )

    @staticmethod
    def PAINT(context, layout, tool):
        if (tool is None) or (not tool.use_brushes):
            return

        paint = context.tool_settings.image_paint
        brush = paint.brush

        BrushAssetShelf.draw_popup_selector(layout, context, brush)

        if brush is None:
            return

        brush_basic_texpaint_settings(layout, context, brush, compact=True)


class IMAGE_HT_header(Header):
    bl_space_type = "IMAGE_EDITOR"

    @staticmethod
    def draw_xform_template(layout, context):
        sima = context.space_data
        show_uvedit = sima.show_uvedit

        # BFA - paint layers: the pivot menu (bounding box centre / 2D cursor) also for the transform tools of a
        # layered image in View and Paint mode. Lost: no way to pick the 2D cursor as the pivot.
        layers = getattr(sima.image, "bfa_layers", None)
        show_layer_pivot = (sima.mode in {'VIEW', 'PAINT'} and layers is not None and layers.is_layered)
        # BFA - end
        if show_uvedit or show_layer_pivot:
            layout.prop(sima, "pivot_point", icon_only=True)

        if show_uvedit:
            tool_settings = context.tool_settings

            # Snap.
            snap_uv_elements = tool_settings.snap_uv_element
            if len(snap_uv_elements) == 1:
                text = ""
                elem = next(iter(snap_uv_elements))
                act_snap_icon = tool_settings.bl_rna.properties["snap_uv_element"].enum_items[elem].icon
            else:
                text = iface_("Mix", i18n_contexts.id_image)
                act_snap_icon = "NONE"

            row = layout.row(align=True)
            row.prop(tool_settings, "use_snap_uv", text="")

            sub = row.row(align=True)
            sub.popover(
                panel="IMAGE_PT_snapping",
                icon=act_snap_icon,
                text=text,
            )

            # Proportional Editing
            row = layout.row(align=True)
            row.prop(
                tool_settings,
                "use_proportional_edit",
                icon_only=True,
                icon="PROP_CON" if tool_settings.use_proportional_connected else "PROP_ON",
            )
            sub = row.row(align=True)
            # proportional editing settings
            if tool_settings.use_proportional_edit is True:
                sub = row.row(align=True)
                sub.prop_with_popover(
                    tool_settings,
                    "proportional_edit_falloff",
                    text="",
                    icon_only=True,
                    panel="IMAGE_PT_proportional_edit",
                )  # BFA - was VIEW3D_PT_proportional_edit
            if show_uvedit:
                uvedit = sima.uv_editor

                mesh = context.edit_object.data
                layout.prop_search(mesh.uv_layers, "active", mesh, "uv_layers", text="", icon='GROUP_UVS')


    def draw(self, context):
        self.draw_editor_type_menu(context)

        layout = self.layout

        sima = context.space_data
        overlay = sima.overlay
        ima = sima.image
        iuser = sima.image_user
        tool_settings = context.tool_settings
        show_region_tool_header = sima.show_region_tool_header

        show_render = sima.show_render
        show_uvedit = sima.show_uvedit
        show_maskedit = sima.show_maskedit

        # BFA - hide disfunctional tools and settings for render result
        is_render = False
        if ima:
            is_render = ima.type == "RENDER_RESULT"

        if sima.mode != "UV":
            row = layout.row(align=True)
            row.operator("wm.switch_editor_to_uv", text="", icon="UV")
            if is_render:
                layout.prop(sima, "ui_non_render_mode", text="")
            else:
                layout.prop(sima, "ui_mode", text="")

        else:
            row = layout.row(align=True)
            row.operator("wm.switch_editor_to_image", text="", icon="IMAGE")

        # UV editing.
        if show_uvedit:
            layout.prop(tool_settings, "use_uv_select_sync", text="")

            if tool_settings.use_uv_select_sync:
                layout.template_edit_mode_selection()
            else:
                row = layout.row(align=True)
                uv_select_mode = tool_settings.uv_select_mode[:]
                row.operator(
                    "uv.select_mode", text="", icon='UV_VERTEXSEL',
                    depress=(uv_select_mode == 'VERTEX'),
                ).type = 'VERTEX'
                row.operator(
                    "uv.select_mode", text="", icon='UV_EDGESEL',
                    depress=(uv_select_mode == 'EDGE'),
                ).type = 'EDGE'
                row.operator(
                    "uv.select_mode", text="", icon='UV_FACESEL',
                    depress=(uv_select_mode == 'FACE'),
                ).type = 'FACE'

            layout.prop(tool_settings, "use_uv_select_island", icon_only=True)
            layout.prop(tool_settings, "uv_sticky_select_mode", icon_only=True)

        IMAGE_MT_editor_menus.draw_collapsible(context, layout)

        # layout.separator_spacer()

        IMAGE_HT_header.draw_xform_template(layout, context)

        layout.template_ID(sima, "image", new="image.new", open="image.open")

        if show_maskedit:
            layout.template_ID(sima, "mask", new="mask.new")
            layout.prop(sima, "pivot_point", icon_only=True)

            row = layout.row(align=True)
            row.prop(tool_settings, "use_proportional_edit_mask", text="", icon_only=True)
            sub = row.row(align=True)
            sub.active = tool_settings.use_proportional_edit_mask
            sub.prop_with_popover(
                tool_settings,
                "proportional_edit_falloff",
                text="",
                icon_only=True,
                panel="IMAGE_PT_proportional_edit",
            )

        if not show_render:
            layout.prop(sima, "use_image_pin", text="", emboss=False)

        # BFA - paint layers: the active layer dropdown of a layered image in the header centre, placed like the Grease
        # Pencil layer dropdown of the 3D View header (the slot draws its own spacer first). Lost: no layer dropdown.
        _bfa_layer_hooks.draw("header_centre", layout, context)
        # BFA - end

        layout.separator_spacer()

        # BFA - paint layers: the Pull buttons (round 14), the Paint Over toggle and popover (what is shown in 3D) at the start of the
        # right group, left of the gizmo and overlay controls. They sit HERE, not after the overlay popover: the Options popover at
        # the end of this function is added to the `row` variable of the last row above, so everything drawn after the overlay
        # rows lands to the right of Options and was pushed out of the header (measured, y5_header_pulls.py). Lost: the pull
        # buttons and the Paint Over toggle do not show in the header.
        _bfa_layer_hooks.draw("header_pulls", layout, context)
        _bfa_layer_hooks.draw("header_overlay", layout, context)
        # BFA - end

        # Gizmo toggle & popover.
        row = layout.row(align=True)
        row.prop(sima, "show_gizmo", icon="GIZMO", text="")
        sub = row.row(align=True)
        sub.active = sima.show_gizmo
        sub.popover(panel="IMAGE_PT_gizmo_display", text="")

        # Overlay toggle & popover
        row = layout.row(align=True)
        row.prop(overlay, "show_overlays", icon="OVERLAY", text="")
        sub = row.row(align=True)
        sub.active = overlay.show_overlays
        sub.popover(panel="IMAGE_PT_overlay", text="")

        # BFA - moved Search above to be consistent
        if ima:
            seq_scene = context.sequencer_scene
            scene = context.scene

            if show_render and seq_scene and (seq_scene != scene):
                row = layout.row()
                row.prop(sima, "show_sequencer_scene", text="")

            if ima.is_stereo_3d:
                row = layout.row()
                row.prop(sima, "show_stereo_3d", text="")

            # layers.
            layout.template_image_layers(ima, iuser)

            # draw options.
            row = layout.row()
            row.prop(sima, "display_channels", icon_only=True)

        row.popover(panel="IMAGE_PT_image_options", text="Options")


class IMAGE_MT_editor_menus(Menu):
    bl_idname = "IMAGE_MT_editor_menus"
    bl_label = ""

    def draw(self, context):
        layout = self.layout
        sima = context.space_data
        ima = sima.image

        show_uvedit = sima.show_uvedit
        show_maskedit = sima.show_maskedit

        layout.menu("SCREEN_MT_user_menu", text="Quick")  # BFA - Quick favourites menu
        layout.menu("IMAGE_MT_view")

        if show_uvedit:
            layout.menu("IMAGE_MT_select")
        if show_maskedit:
            layout.menu("MASK_MT_select")

        if ima and ima.is_dirty:
            # Show "*" to the left for consistency with unsaved files in the title bar.
            layout.menu("IMAGE_MT_image", text="* Image")
        else:
            layout.menu("IMAGE_MT_image", text="Image")

        # BFA - Brush menu in paint mode, it holds the stencil texture controls (#5931)
        if sima.mode == 'PAINT':
            layout.menu("IMAGE_MT_brush")

        if show_uvedit:
            layout.menu("IMAGE_MT_uvs")
        if show_maskedit:
            layout.menu("MASK_MT_add")
            layout.menu("MASK_MT_mask")

        # BFA - paint layers: the "Layer" menu (layer, transform, snap, Paint Over operators), after Image and Brush.
        _bfa_layer_hooks.draw("editor_menus", layout, context)
        # BFA - end


class IMAGE_MT_mask_context_menu(Menu):
    bl_label = "Mask"

    @classmethod
    def poll(cls, context):
        sima = context.space_data
        return sima.show_maskedit

    def draw(self, context):
        layout = self.layout
        from .properties_mask_common import draw_mask_context_menu

        draw_mask_context_menu(layout, context)


# -----------------------------------------------------------------------------
# Mask (similar code in space_clip.py, keep in sync)
# note! - panel placement does _not_ fit well with image panels... need to fix.

from bl_ui.properties_mask_common import (
    MASK_PT_mask,
    MASK_PT_layers,
    MASK_PT_spline,
    MASK_PT_point,
    MASK_PT_animation,
    MASK_PT_display,
)


class IMAGE_PT_mask(MASK_PT_mask, Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "UI"
    bl_category = "Mask"


class IMAGE_PT_mask_layers(MASK_PT_layers, Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "UI"
    bl_category = "Mask"


class IMAGE_PT_active_mask_spline(MASK_PT_spline, Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "UI"
    bl_category = "Mask"


class IMAGE_PT_active_mask_point(MASK_PT_point, Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "UI"
    bl_category = "Mask"


class IMAGE_PT_mask_animation(MASK_PT_animation, Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "UI"
    bl_category = "Mask"


# --- end mask ---


class IMAGE_PT_snapping(Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "HEADER"
    bl_label = "Snapping"

    def draw(self, context):
        tool_settings = context.tool_settings

        layout = self.layout
        col = layout.column()
        col.label(text="Snap Target")
        col.prop(tool_settings, "snap_uv_element", expand=True)

        col.label(text="Snap Base")
        row = col.row(align=True)
        row.active = bool(tool_settings.snap_uv_element.difference({"INCREMENT", "GRID"}))
        row.prop(tool_settings, "snap_target", expand=True)

        col.separator()

        col.label(text="Affect")
        row = col.row(align=True)
        row.prop(
            tool_settings,
            "use_snap_translate",
            text="Move",
            text_ctxt=i18n_contexts.operator_default,
            toggle=True,
        )
        row.prop(tool_settings, "use_snap_rotate", text="Rotate", text_ctxt=i18n_contexts.operator_default, toggle=True)
        row.prop(tool_settings, "use_snap_scale", text="Scale", text_ctxt=i18n_contexts.operator_default, toggle=True)
        col.label(text="Rotation Increment")
        row = col.row(align=True)
        row.prop(tool_settings, "snap_angle_increment_2d", text="")
        row.prop(tool_settings, "snap_angle_increment_2d_precision", text="")


# BFA menu
class IMAGE_PT_image_options(Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "HEADER"
    bl_label = "Options"

    def draw(self, context):
        layout = self.layout

        sima = context.space_data
        uv = sima.uv_editor
        tool_settings = context.tool_settings
        paint = tool_settings.image_paint

        show_uvedit = sima.show_uvedit
        show_render = sima.show_render

        if sima.mode == "UV":
            col = layout.column(align=True)
            col.prop(uv, "lock_bounds")

            col.prop(uv, "use_live_unwrap")

            col.operator_context = 'EXEC_REGION_WIN'
            col.prop(tool_settings, "use_uv_custom_region")

        col = layout.column(align=True)
        col.prop(sima, "use_realtime_update")
        col.prop(uv, "show_metadata")

        if sima.mode == "UV":
            row = layout.row(heading="Snap to Pixels")
            row.prop(uv, "pixel_round_mode", expand=True, text="")

        if paint.brush and (context.image_paint_object or sima.mode == "PAINT"):
            layout.prop(tool_settings, "show_uv_local_view", text="Show Same Material")


class IMAGE_PT_proportional_edit(Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "HEADER"
    bl_label = "Proportional Editing"
    bl_ui_units_x = 8

    def draw(self, context):
        layout = self.layout
        tool_settings = context.tool_settings
        col = layout.column()

        col.prop(tool_settings, "use_proportional_connected")
        col.separator()

        col.prop(tool_settings, "proportional_edit_falloff", expand=True)
        col.prop(tool_settings, "proportional_size")


class IMAGE_PT_image_properties(Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "UI"
    bl_category = "Image"
    bl_label = "Image"

    @classmethod
    def poll(cls, context):
        sima = context.space_data
        return sima.image

    def draw(self, context):
        layout = self.layout

        sima = context.space_data
        iuser = sima.image_user

        # BFA - paint layers (round 14): a layered image shows the painting (size, type, layers, saved file, colour
        # options) instead of the settings of its flat; the slot returns True when it drew them. Reverting this shows the
        # flat's Source / Size / Float Buffer block on a layered image again.
        if _bfa_layer_hooks.draw("image_properties", layout, context):
            return
        # BFA - end

        layout.template_image(sima, "image", iuser, multiview=True)


class IMAGE_PT_view_display(Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "UI"
    bl_label = "Display"
    bl_category = "View"

    @classmethod
    def poll(cls, context):
        sima = context.space_data
        return sima and (sima.image or sima.show_uvedit)

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = False

        sima = context.space_data
        ima = sima.image

        show_uvedit = sima.show_uvedit
        uvedit = sima.uv_editor

        col = layout.column()

        if ima:
            col.use_property_split = True
            col.prop(ima, "display_aspect", text="Aspect Ratio")
            col.use_property_split = False
            if ima.source != "TILED":
                col.prop(sima, "show_repeat", text="Repeat Image")

        if show_uvedit:
            col.prop(uvedit, "show_pixel_coords", text="Pixel Coordinates")


class IMAGE_UL_render_slots(UIList):
    def draw_item(self, _context, layout, _data, item, _icon, _active_data, _active_propname, _index):
        slot = item
        layout.prop(slot, "name", text="", emboss=False)


class IMAGE_PT_render_slots(Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "UI"
    bl_category = "Image"
    bl_label = "Render Slots"

    @classmethod
    def poll(cls, context):
        sima = context.space_data
        return sima and sima.image and sima.show_render

    def draw(self, context):
        layout = self.layout

        sima = context.space_data
        ima = sima.image

        row = layout.row()

        col = row.column()
        col.template_list(
            "IMAGE_UL_render_slots",
            "render_slots",
            ima,
            "render_slots",
            ima.render_slots,
            "active_index",
            rows=3,
        )

        col = row.column(align=True)
        col.operator("image.add_render_slot", icon="ADD", text="")
        col.operator("image.remove_render_slot", icon="REMOVE", text="")

        col.separator()

        col.operator("image.clear_render_slot", icon="X", text="")


class IMAGE_UL_udim_tiles(UIList):
    def draw_item(self, _context, layout, _data, item, _icon, _active_data, _active_propname, _index):
        tile = item
        layout.prop(tile, "label", text="", emboss=False)


class IMAGE_PT_udim_tiles(Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "UI"
    bl_category = "Image"
    bl_label = "UDIM Tiles"

    @classmethod
    def poll(cls, context):
        sima = context.space_data
        return sima and sima.image and sima.image.source == "TILED"

    def draw(self, context):
        layout = self.layout

        sima = context.space_data
        ima = sima.image

        row = layout.row()
        col = row.column()
        col.template_list("IMAGE_UL_udim_tiles", "", ima, "tiles", ima.tiles, "active_index", rows=4)

        col = row.column()
        sub = col.column(align=True)
        sub.operator("image.tile_add", icon="ADD", text="")
        sub.operator("image.tile_remove", icon="REMOVE", text="")

        tile = ima.tiles.active
        if tile:
            col = layout.column(align=True)
            col.operator("image.tile_fill")


class IMAGE_PT_paint_select(Panel, ImagePaintPanel, BrushSelectPanel):
    bl_label = "Brush Asset"
    bl_context = ".paint_common_2d"
    bl_category = "Tool"

    @classmethod
    def poll(cls, context):
        return cls.active_tool_uses_brushes(context) and cls.get_brush_mode(context) is not None


class IMAGE_PT_paint_settings(Panel, ImagePaintPanel):
    bl_context = ".paint_common_2d"
    bl_category = "Tool"
    bl_label = "Brush Settings"

    @classmethod
    def poll(cls, context):
        settings = cls.paint_settings_from_active_tool(context)
        return cls.active_tool_uses_brushes(context) and settings and settings.brush is not None

    def draw(self, context):
        layout = self.layout

        layout.use_property_split = True
        layout.use_property_decorate = False

        settings = self.paint_settings_from_active_tool(context)
        brush = settings.brush

        if brush:
            brush_settings(layout.column(), context, brush, popover=self.is_popover)


class IMAGE_PT_paint_settings_advanced(Panel, ImagePaintPanel):
    bl_context = ".paint_common_2d"
    bl_parent_id = "IMAGE_PT_paint_settings"
    bl_category = "Tool"
    bl_label = "Advanced"
    bl_ui_units_x = 12

    @classmethod
    def poll(cls, context):
        settings = cls.paint_settings_from_active_tool(context)
        return settings and settings.brush is not None

    def draw(self, context):
        layout = self.layout

        layout.use_property_split = True
        layout.use_property_decorate = False  # No animation.

        settings = self.paint_settings_from_active_tool(context)
        brush = settings.brush
        if brush:
            brush_settings_advanced(layout.column(), context, settings, brush, self.is_popover)


class IMAGE_PT_paint_color(Panel, ImagePaintPanel):
    bl_context = ".paint_common_2d"
    bl_parent_id = "IMAGE_PT_paint_settings"
    bl_category = "Tool"
    bl_label = "Color Picker"

    @classmethod
    def poll(cls, context):
        settings = context.tool_settings.image_paint
        brush = settings.brush
        if not brush:
            return False
        capabilities = brush.image_paint_capabilities
        return capabilities.has_color

    def draw(self, context):
        layout = self.layout
        settings = context.tool_settings.image_paint
        brush = settings.brush
        if brush:
            draw_color_settings(context, layout, brush, color_type=True)


class IMAGE_PT_paint_swatches(Panel, ImagePaintPanel, ColorPalettePanel):
    bl_category = "Tool"
    bl_context = ".paint_common_2d"
    bl_parent_id = "IMAGE_PT_paint_settings"
    bl_label = "Color Palette"
    bl_options = {"DEFAULT_CLOSED"}


class IMAGE_PT_paint_clone(Panel, ImagePaintPanel, ClonePanel):
    bl_category = "Tool"
    bl_context = ".paint_common_2d"
    bl_parent_id = "IMAGE_PT_paint_settings"
    bl_label = "Clone from Image/UV Map"


class IMAGE_PT_tools_brush_display(Panel, BrushButtonsPanel, DisplayPanel):
    bl_context = ".paint_common_2d"
    bl_parent_id = "IMAGE_PT_paint_settings"
    bl_category = "Tool"
    bl_label = "Cursor"
    bl_options = {"DEFAULT_CLOSED"}
    bl_ui_units_x = 15


class IMAGE_PT_tools_brush_texture(BrushButtonsPanel, Panel):
    bl_label = "Texture"
    bl_context = ".paint_common_2d"
    bl_parent_id = "IMAGE_PT_paint_settings"
    bl_category = "Tool"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        layout = self.layout

        tool_settings = context.tool_settings.image_paint
        brush = tool_settings.brush
        tex_slot = brush.texture_slot

        col = layout.column()
        col.template_ID_preview(tex_slot, "texture", new="texture.new", rows=3, cols=8)

        brush_texture_settings(col, brush, 0)


class IMAGE_PT_tools_mask_texture(Panel, BrushButtonsPanel, TextureMaskPanel):
    bl_context = ".paint_common_2d"
    bl_parent_id = "IMAGE_PT_paint_settings"
    bl_category = "Tool"
    bl_label = "Texture Mask"
    bl_ui_units_x = 12


class IMAGE_PT_paint_stroke(BrushButtonsPanel, Panel, StrokePanel):
    bl_label = "Stroke"
    bl_context = ".paint_common_2d"
    bl_parent_id = "IMAGE_PT_paint_settings"
    bl_category = "Tool"
    bl_options = {'DEFAULT_CLOSED'}
    bl_ui_units_x = 14


class IMAGE_PT_paint_stroke_smooth_stroke(Panel, BrushButtonsPanel, SmoothStrokePanel):
    bl_context = ".paint_common_2d"
    bl_label = "Stabilize Stroke"
    bl_parent_id = "IMAGE_PT_paint_stroke"
    bl_category = "Tool"
    bl_options = {"DEFAULT_CLOSED"}


class IMAGE_PT_tools_brush_shape(BrushButtonsPanel, Panel, ShapePanel):
    bl_label = "Shape"
    bl_context = ".paint_common_2d"
    bl_parent_id = "IMAGE_PT_paint_settings"
    bl_category = "Tool"
    bl_options = {"DEFAULT_CLOSED"}


class IMAGE_PT_tools_imagepaint_symmetry(BrushButtonsPanel, Panel):
    bl_context = ".imagepaint_2d"
    bl_label = "Tiling"
    bl_category = "Tool"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        layout = self.layout

        tool_settings = context.tool_settings
        ipaint = tool_settings.image_paint

        col = layout.column(align=True)
        row = col.row(align=True)
        row.prop(ipaint, "tile_x", text="X", toggle=True)
        row.prop(ipaint, "tile_y", text="Y", toggle=True)


# Only a popover.
class IMAGE_PT_uv_sculpt_curve(Panel):
    bl_space_type = "TOPBAR"  # dummy.
    bl_region_type = "HEADER"

    bl_context = ".uv_sculpt"  # Dot on purpose (access from top-bar).
    bl_label = "Falloff"

    def draw(self, context):
        layout = self.layout
        props = context.scene.tool_settings.uv_sculpt

        col = layout.column()
        col.prop(props, "curve_distance_falloff_preset", expand=True)

        if props.curve_distance_falloff_preset == 'CUSTOM':
            col = layout.column()
            col.template_curve_mapping(props, "curve_distance_falloff")


# Only a popover.
class IMAGE_PT_uv_sculpt_options(Panel):
    bl_space_type = "TOPBAR"  # dummy.
    bl_region_type = "HEADER"

    bl_context = ".uv_sculpt"  # Dot on purpose (access from top-bar).
    bl_label = "Options"

    def draw(self, context):
        layout = self.layout

        tool_settings = context.tool_settings

        col = layout.column()
        col.prop(tool_settings, "uv_sculpt_lock_borders")
        col.prop(tool_settings, "uv_sculpt_all_islands")


class ImageScopesPanel:
    @classmethod
    def poll(cls, context):
        sima = context.space_data

        if not (sima and sima.image):
            return False

        # scopes are not updated in paint modes, hide.
        if sima.mode == "PAINT":
            return False

        ob = context.active_object
        if ob and ob.mode in {"TEXTURE_PAINT", "EDIT"}:
            return False

        return True


class IMAGE_PT_view_histogram(ImageScopesPanel, Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "UI"
    bl_category = "Scopes"
    bl_label = "Histogram"

    def draw(self, context):
        layout = self.layout

        sima = context.space_data
        hist = sima.scopes.histogram

        layout.template_histogram(sima.scopes, "histogram")

        row = layout.row(align=True)
        row.prop(hist, "mode", expand=True)
        row.prop(hist, "show_line", text="")


class IMAGE_PT_view_waveform(ImageScopesPanel, Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "UI"
    bl_category = "Scopes"
    bl_label = "Waveform"

    def draw(self, context):
        layout = self.layout

        sima = context.space_data

        layout.use_property_split = True

        layout.template_waveform(sima, "scopes")
        layout.use_property_decorate = False
        row = layout.split(factor=0.3)
        row.label(text="Opacity")
        row.prop(sima.scopes, "waveform_alpha", text="")
        row = layout.split(factor=0.3)
        row.label(text="Mode")
        row.prop(sima.scopes, "waveform_mode", text="")


class IMAGE_PT_view_vectorscope(ImageScopesPanel, Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "UI"
    bl_category = "Scopes"
    bl_label = "Vectorscope"

    def draw(self, context):
        layout = self.layout

        layout.use_property_split = True

        sima = context.space_data

        layout.template_vectorscope(sima, "scopes")
        layout.use_property_decorate = False
        row = layout.split(factor=0.3)
        row.label(text="Opacity")
        row.prop(sima.scopes, "vectorscope_alpha", text="")
        row = layout.split(factor=0.3)
        row.label(text="Mode")
        row.prop(sima.scopes, "vectorscope_mode", text="")


class IMAGE_PT_sample_line(ImageScopesPanel, Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "UI"
    bl_category = "Scopes"
    bl_label = "Sample Line"

    def draw(self, context):
        layout = self.layout

        sima = context.space_data
        hist = sima.sample_histogram

        layout.operator("image.sample_line")
        layout.template_histogram(sima, "sample_histogram")

        row = layout.row(align=True)
        row.prop(hist, "mode", expand=True)
        row.prop(hist, "show_line", text="")


class IMAGE_PT_scope_sample(ImageScopesPanel, Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "UI"
    bl_category = "Scopes"
    bl_label = "Samples"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        flow = layout.grid_flow(row_major=True, columns=0, even_columns=True, even_rows=False, align=True)

        sima = context.space_data

        col = flow.column()
        col.use_property_split = False
        col.prop(sima.scopes, "use_full_resolution")

        col = flow.column()
        col.active = not sima.scopes.use_full_resolution
        col.prop(sima.scopes, "accuracy")


class IMAGE_PT_uv_cursor(Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "UI"
    bl_category = "View"
    bl_label = "2D Cursor"

    @classmethod
    def poll(cls, context):
        sima = context.space_data

        # BFA - paint layers: also for a layered image in View and Paint mode (its 2D cursor is the pivot and the snap target)
        layers = getattr(getattr(sima, "image", None), "bfa_layers", None)
        show_layer_cursor = (sima is not None and sima.mode in {'VIEW', 'PAINT'} and layers is not None and layers.is_layered)
        # BFA - end
        return sima and (sima.show_uvedit or sima.show_maskedit or show_layer_cursor)

    def draw(self, context):
        layout = self.layout

        sima = context.space_data

        layout.use_property_split = True  # BFA - use split for non-bool properties
        layout.use_property_decorate = False

        col = layout.column()

        col = layout.column()
        col.prop(sima, "cursor_location", text="Location")


class IMAGE_PT_gizmo_display(Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "HEADER"
    bl_label = "Gizmos"
    bl_ui_units_x = 8

    def draw(self, context):
        layout = self.layout

        view = context.space_data

        col = layout.column()
        col.label(text="Viewport Gizmos")
        col.separator()

        col.active = view.show_gizmo
        colsub = col.column()
        colsub.prop(view, "show_gizmo_navigate", text="Navigate")

        image = view.image
        # BFA - read `mode`, `ui_mode` has no UV item and warns when read in the UV Editor.
        show_compositor_gizmos = (image is not None and image.type == 'COMPOSITING' and
                                  view.mode in ('VIEW', 'MASK'))
        if show_compositor_gizmos:
            colsub = col.column()
            colsub.prop(view, "show_gizmo_active_node")


class IMAGE_PT_overlay(Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "HEADER"
    bl_label = "Overlays"
    bl_ui_units_x = 14

    def draw(self, context):
        pass


class IMAGE_PT_overlay_guides(Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "HEADER"
    bl_label = "Guides"
    bl_parent_id = "IMAGE_PT_overlay"

    def draw(self, context):
        layout = self.layout

        sima = context.space_data
        overlay = sima.overlay
        uvedit = sima.uv_editor

        layout.active = overlay.show_overlays

        # BFA - grid settings greaty improved and changed
        col = layout.column()
        row = col.row()
        row.separator() # BFA - Indent properties
        col = row.column()

        row = col.row()
        row.alignment = 'LEFT'
        row.prop(overlay, "show_grid_background", text="Grid")

        if overlay.show_grid_background:
            row.label(icon="DISCLOSURE_TRI_DOWN")
        else:
            row.label(icon="DISCLOSURE_TRI_RIGHT")

        if overlay.show_grid_background:
            row = col.row()
            row.separator()
            col = row.column()

            row = col.row()
            row.prop(uvedit, "grid_shape_source", expand=True)

            col.use_property_split = True
            col.use_property_decorate = False
            col.prop(uvedit, "tile_grid_shape", text="Tiles")

            if uvedit.grid_shape_source == "FIXED":
                col.prop(uvedit, "custom_grid_subdivisions", text="Subdivisions")

            if sima.image is not None:
                col.separator(factor=0.5)
                col.use_property_split = False
                col.prop(uvedit, "show_grid_over_image")


class IMAGE_PT_overlay_uv_stretch(Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "HEADER"
    bl_label = "UV Stretch"
    bl_parent_id = "IMAGE_PT_overlay"

    @classmethod
    def poll(cls, context):
        sima = context.space_data
        return sima and (sima.show_uvedit)

    def draw(self, context):
        layout = self.layout

        sima = context.space_data
        uvedit = sima.uv_editor
        overlay = sima.overlay

        layout.active = overlay.show_overlays

        # BFA - changed greatly to be improved
        # UV Stretching
        col = layout.column()
        row = col.row()
        row.separator() # BFA - Indent properties
        col = row.column()

        row = col.row()
        row.alignment = 'LEFT'
        row.prop(uvedit, "show_stretch")

        if uvedit.show_stretch:
            row.label(icon="DISCLOSURE_TRI_DOWN")
        else:
            row.label(icon="DISCLOSURE_TRI_RIGHT")

        if uvedit.show_stretch:
            col = col.column()
            row = col.row()
            row.separator() # BFA - Indent properties
            col = row.column()

            col.use_property_split = True
            col.prop(uvedit, "display_stretch_type", text="Type")
            col.prop(uvedit, "stretch_opacity", text="Opacity")


class IMAGE_PT_overlay_uv_edit_geometry(Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "HEADER"
    bl_label = "Geometry"
    bl_parent_id = "IMAGE_PT_overlay"

    @classmethod
    def poll(cls, context):
        sima = context.space_data
        return sima and (sima.show_uvedit)

    def draw(self, context):
        layout = self.layout

        sima = context.space_data
        uvedit = sima.uv_editor
        overlay = sima.overlay

        layout.active = overlay.show_overlays

        # Edges
        col = layout.column()
        row = col.row()
        row.separator() # BFA - Indent properties
        col = row.column()

        col.use_property_split = True
        col.prop(uvedit, "uv_opacity")
        col.prop(uvedit, "edge_display_type")
        col.use_property_split = False
        col.prop(uvedit, "show_modified_edges", text="Modified Edges")

        # Faces
        if not uvedit.show_stretch:
            col.prop(uvedit, "show_faces")


class IMAGE_PT_overlay_uv_display(Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "HEADER"
    bl_label = "Geometry"
    bl_parent_id = "IMAGE_PT_overlay"

    @classmethod
    def poll(cls, context):
        sima = context.space_data
        return sima and sima.mode in {"UV", "PAINT"} and not (sima.show_uvedit or sima.show_render)

    def draw(self, context):
        layout = self.layout

        sima = context.space_data
        uvedit = sima.uv_editor
        overlay = sima.overlay

        layout.active = overlay.show_overlays
        # BFA - drastically change layout
        col = layout.column()
        row = col.row()
        row.separator() # BFA - Indent properties
        col = row.column()

        row = col.row()
        row.alignment = 'LEFT'
        row.prop(uvedit, "show_uv")

        if uvedit.show_uv:
            row.label(icon="DISCLOSURE_TRI_DOWN")
        else:
            row.label(icon="DISCLOSURE_TRI_RIGHT")

        if uvedit.show_uv:
            col = col.column()
            row = col.row()
            row.separator() # BFA - Indent properties
            col = row.column(align=True)

            col.use_property_split = True
            col.prop(uvedit, "uv_face_opacity", text="Faces")
            col.prop(uvedit, "uv_edge_opacity", text="Edges")


class IMAGE_PT_overlay_image(Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "HEADER"
    bl_label = "Image"
    bl_parent_id = "IMAGE_PT_overlay"

    def draw(self, context):
        layout = self.layout

        sima = context.space_data
        uvedit = sima.uv_editor
        overlay = sima.overlay

        layout.active = overlay.show_overlays
        row = layout.row()
        row.separator()
        row.prop(uvedit, "show_metadata")


class IMAGE_PT_overlay_render_guides(Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "HEADER"
    bl_label = "Guides"
    bl_parent_id = "IMAGE_PT_overlay"

    @classmethod
    def poll(cls, context):
        sima = context.space_data
        return (
            (sima.mode in {"MASK", "VIEW"})
            and (image := sima.image) is not None
            and (image.source == "VIEWER")
            and (image.type == "COMPOSITING")
        )

    def draw(self, context):
        layout = self.layout

        sima = context.space_data
        overlay = sima.overlay

        layout.active = overlay.show_overlays

        row = layout.row(align=True)
        layout.prop(overlay, "show_text_info")

        row = layout.row(align=True)
        row.prop(overlay, "show_render_size")
        subrow = row.row()
        subrow.active = overlay.show_render_size
        subrow.prop(overlay, "passepartout_alpha", text="Passepartout")


class IMAGE_PT_overlay_mask(MASK_PT_display, Panel):
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'HEADER'
    bl_parent_id = "IMAGE_PT_overlay"

    @classmethod
    def poll(cls, context):
        si = context.space_data

        return si.mode == 'MASK'


# Grease Pencil properties
class IMAGE_PT_annotation(AnnotationDataPanel, Panel):
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "UI"
    bl_category = "View"

    # NOTE: this is just a wrapper around the generic GP Panel.


# Grease Pencil drawing tools.


# -------------------- BFA - tabs to switch between uv and image editor


class IMAGE_OT_switch_editors_to_uv(bpy.types.Operator):
    """Switch to the UV Editor"""  # blender will use this as a tooltip for menu items and buttons.

    bl_idname = "wm.switch_editor_to_uv"  # unique identifier for buttons and menu items to reference.
    # display name in the interface.
    bl_label = "Switch to UV Editor"

    # execute() is called by blender when running the operator.
    def execute(self, context):
        bpy.ops.wm.context_set_enum(data_path="area.ui_type", value="UV")
        return {"FINISHED"}


class IMAGE_OT_switch_editors_to_image(bpy.types.Operator):
    """Switch to the Image Editor"""  # blender will use this as a tooltip for menu items and buttons.

    bl_idname = "wm.switch_editor_to_image"  # unique identifier for buttons and menu items to reference.
    # display name in the interface.
    bl_label = "Switch to Image Editor"

    # execute() is called by blender when running the operator.
    def execute(self, context):
        bpy.ops.wm.context_set_enum(data_path="area.ui_type", value="IMAGE_EDITOR")
        return {"FINISHED"}


class ImageAssetShelf(BrushAssetShelf):
    bl_space_type = "IMAGE_EDITOR"


class IMAGE_AST_brush_paint(ImageAssetShelf, AssetShelf):
    mode_prop = "use_paint_image"
    brush_type_prop = "image_brush_type"

    @classmethod
    def poll(cls, context):
        return context.space_data and context.space_data.mode == "PAINT"


classes = (
    IMAGE_MT_view_legacy,  # BFA menu
    IMAGE_MT_view,
    IMAGE_MT_view_pie_menus,  # BFA menu
    IMAGE_MT_view_zoom,
    IMAGE_MT_select,
    IMAGE_MT_select_legacy,  # BFA menu
    IMAGE_MT_select_linked, # BFA - not used
    IMAGE_MT_select_all_by_trait, # BFA - not used
    IMAGE_MT_select_more_less,  # BFA menu
    IMAGE_MT_brush,  # BFA - menu, registered so it shows in paint mode (#5931)
    IMAGE_MT_image,
    IMAGE_MT_image_transform,
    IMAGE_MT_image_invert,
    IMAGE_MT_uvs_clear_seam,  # BFA menu
    IMAGE_MT_uvs,
    IMAGE_MT_uvs_showhide,
    IMAGE_MT_uvs_transform,
    IMAGE_MT_uvs_snap,
    IMAGE_MT_uvs_mirror,
    IMAGE_MT_uvs_align,
    IMAGE_MT_uvs_merge,
    IMAGE_MT_uvs_move,  # BFA menu
    IMAGE_MT_uvs_split,
    IMAGE_MT_uvs_unwrap,
    IMAGE_MT_uvs_legacy,  # BFA menu
    IMAGE_MT_uvs_select_mode,  # BFA - not used
    IMAGE_MT_uvs_context_menu,
    IMAGE_MT_mask_context_menu,
    IMAGE_MT_pivot_pie,
    IMAGE_MT_uvs_snap_pie,
    IMAGE_MT_view_annotations,  # BFA menu
    IMAGE_MT_view_pie,
    IMAGE_MT_select_similar,  # BFA menu
    IMAGE_HT_tool_header,
    IMAGE_HT_header,
    IMAGE_MT_editor_menus,
    IMAGE_PT_active_tool,
    IMAGE_PT_mask,
    IMAGE_PT_mask_layers,
    IMAGE_PT_active_mask_spline,
    IMAGE_PT_active_mask_point,
    IMAGE_PT_mask_animation,
    IMAGE_PT_snapping,
    IMAGE_PT_proportional_edit,
    IMAGE_PT_image_options,  # BFA menu
    IMAGE_PT_image_properties,
    IMAGE_UL_render_slots,
    IMAGE_PT_render_slots,
    IMAGE_UL_udim_tiles,
    IMAGE_PT_udim_tiles,
    IMAGE_PT_view_display,
    IMAGE_PT_paint_select,
    IMAGE_PT_paint_settings,
    IMAGE_PT_paint_color,
    IMAGE_PT_paint_swatches,
    IMAGE_PT_paint_settings_advanced,
    IMAGE_PT_paint_clone,
    IMAGE_PT_tools_brush_texture,
    IMAGE_PT_tools_mask_texture,
    IMAGE_PT_paint_stroke,
    IMAGE_PT_paint_stroke_smooth_stroke,
    IMAGE_PT_tools_brush_shape,
    IMAGE_PT_tools_brush_display,
    IMAGE_PT_tools_imagepaint_symmetry,
    IMAGE_PT_uv_sculpt_options,
    IMAGE_PT_uv_sculpt_curve,
    IMAGE_PT_view_histogram,
    IMAGE_PT_view_waveform,
    IMAGE_PT_view_vectorscope,
    IMAGE_PT_sample_line,
    IMAGE_PT_scope_sample,
    IMAGE_PT_uv_cursor,
    IMAGE_PT_annotation,
    IMAGE_PT_gizmo_display,
    IMAGE_PT_overlay,
    IMAGE_PT_overlay_guides,
    IMAGE_PT_overlay_uv_stretch,
    IMAGE_PT_overlay_uv_edit_geometry,
    IMAGE_PT_overlay_uv_display,
    IMAGE_PT_overlay_image,
    IMAGE_PT_overlay_render_guides,
    IMAGE_PT_overlay_mask,
    IMAGE_AST_brush_paint,
    IMAGE_OT_switch_editors_to_uv,  # BFA menu
    IMAGE_OT_switch_editors_to_image,  # BFA menu
)


if __name__ == "__main__":  # only for live edit.
    from bpy.utils import register_class

    for cls in classes:
        register_class(cls)
