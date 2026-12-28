# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7405: the picture of an armature asset, chosen beside its name when it is saved: Capture Picture or Load Image. Without one the asset keeps the diagram tile drawn from its
joints (tile.py). The file is a temporary one and is removed once another takes its place.

Capture Picture draws its square as Blender's own preview capture does (ASSET_OT_screenshot_preview) and takes it as soon as the mouse is let go (BFA #7405). The stock operator writes into an asset that already exists; the one being made does not yet, so the gesture is made here."""
import os
import tempfile

import bpy
import bpy.utils.previews
import gpu
import numpy as np
from bpy.props import BoolProperty, StringProperty
from gpu_extras.batch import batch_for_shader

from .heard import Heard

PICKED = dict(path="", preview=None)
SIZE = 256


def clear():
    path = PICKED["path"]
    if path and os.path.basename(path).startswith("bfa_rig_picture_") and os.path.isfile(path):
        try:
            os.remove(path)
        except OSError:
            pass
    PICKED["path"] = ""
    if PICKED["preview"] is not None:
        PICKED["preview"].clear()


def _set(path):
    PICKED["path"] = path
    if PICKED["preview"] is not None:
        PICKED["preview"].clear()
        PICKED["preview"].load("asset", path, 'IMAGE')


def draw(layout, context):
    """the standard preview controls, next to the name"""
    pv = PICKED["preview"]
    if PICKED["path"] and pv is not None and "asset" in pv:
        layout.template_icon(icon_value=pv["asset"].icon_id, scale=5.0)
    col = layout.column(align=True)
    col.operator("bfa_rig.picture_capture", icon='MAKE_SCREENSHOT')
    col.operator("bfa_rig.picture_load", icon='FILE_FOLDER')
    if PICKED["path"]:
        col.operator("bfa_rig.picture_clear", icon='X')


def _redraw(context):
    for a in context.screen.areas if context.screen else ():
        a.tag_redraw()


SPACES = ("SpaceView3D", "SpaceOutliner", "SpaceProperties", "SpaceImageEditor", "SpaceNodeEditor", "SpaceDopeSheetEditor", "SpaceGraphEditor", "SpaceNLA",
          "SpaceSequenceEditor", "SpaceTextEditor", "SpaceConsole", "SpaceInfo", "SpaceFileBrowser", "SpacePreferences", "SpaceSpreadsheet", "SpaceClipEditor")
REGIONS = ("WINDOW", "HEADER", "TOOL_HEADER", "UI", "TOOLS", "ASSET_SHELF", "ASSET_SHELF_HEADER", "NAVIGATION_BAR", "FOOTER")
MIN_SIDE = 16
CAPTURE = dict(rect=None, handles=[], at=None)          # rect: (x, y, side) in window pixels; at: the window pointer it is drawn in


def _draw_mask():
    """drawn by every region: dims all but the chosen square and frames it"""
    region, window = bpy.context.region, bpy.context.window
    if region is None or window is None or window.as_pointer() != CAPTURE["at"]:
        return
    sh = gpu.shader.from_builtin('UNIFORM_COLOR')
    gpu.state.blend_set('ALPHA')

    def box(x0, y0, x1, y1, col):
        if x1 <= x0 or y1 <= y0:
            return
        sh.bind()
        sh.uniform_float("color", col)
        pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y0), (x1, y1), (x0, y1)]
        batch_for_shader(sh, 'TRIS', {"pos": pts}).draw(sh)
    w, h, shade = region.width, region.height, (0.0, 0.0, 0.0, 0.45)
    if CAPTURE["rect"] is None:
        box(0, 0, w, h, shade)
    else:
        x, y, side = CAPTURE["rect"]
        x0, y0 = x - region.x, y - region.y
        x1, y1 = x0 + side, y0 + side
        box(0, 0, w, min(max(y0, 0), h), shade)
        box(0, max(min(y1, h), 0), w, h, shade)
        box(0, max(y0, 0), min(x0, w), min(y1, h), shade)
        box(max(x1, 0), max(y0, 0), w, min(y1, h), shade)
        edge, t = (1.0, 1.0, 1.0, 0.9), 1.0 * bpy.context.preferences.system.ui_scale
        for ex0, ey0, ex1, ey1 in ((x0 - t, y0 - t, x1 + t, y0), (x0 - t, y1, x1 + t, y1 + t), (x0 - t, y0, x0, y1), (x1, y0, x1 + t, y1)):
            box(ex0, ey0, ex1, ey1, edge)
    gpu.state.blend_set('NONE')


def _redraw_window(window):
    for area in window.screen.areas:
        area.tag_redraw()


def _mask_off():
    for space, region, handle in CAPTURE["handles"]:
        space.draw_handler_remove(handle, region)
    CAPTURE["handles"].clear()
    CAPTURE["rect"] = None


def _take(window, rect):
    """the square of the window as the picture. Run by a timer, after the mask is off the screen"""
    x, y, side = rect
    whole = os.path.join(tempfile.gettempdir(), "bfa_rig_window_%d.png" % os.getpid())
    with bpy.context.temp_override(window=window):
        bpy.ops.screen.screenshot(filepath=whole)
    img = bpy.data.images.load(whole, check_existing=False)
    try:
        w, h = img.size
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
    finally:
        bpy.data.images.remove(img)
        os.remove(whole)
    cut = px.reshape(h, w, 4)[max(y, 0):min(y + side, h), max(x, 0):min(x + side, w)].copy()
    cut[..., 3] = 1.0
    out = bpy.data.images.new("bfa_rig_capture", cut.shape[1], cut.shape[0], alpha=True)
    path = os.path.join(tempfile.gettempdir(), "bfa_rig_picture_%d.png" % os.getpid())
    try:
        out.pixels.foreach_set(cut.ravel())
        out.scale(SIZE, SIZE)
        clear()
        out.filepath_raw, out.file_format = path, 'PNG'
        out.save()
    finally:
        bpy.data.images.remove(out)
    _set(path)
    _redraw_window(window)


class BFA_RIG_OT_picture_capture(Heard, bpy.types.Operator):
    """Take the asset's picture: drag a square anywhere in the window, it is taken when you let go (Esc or right click: cancel)"""
    bl_idname = "bfa_rig.picture_capture"
    bl_label = "Capture Picture"
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):          # BFA #7405: in the tool shelf it is greyed outside the steps that have a picture
        from . import tool
        return tool.making(context)

    def invoke(self, context, event):
        if bpy.app.background or context.window is None:
            self.report({'WARNING'}, "No window to take the picture from")
            return {'CANCELLED'}
        if CAPTURE["handles"]:
            return {'CANCELLED'}
        self.start = None
        CAPTURE.update(rect=None, at=context.window.as_pointer())
        for name in SPACES:
            space = getattr(bpy.types, name, None)
            if space is None:
                continue
            for region in REGIONS:
                try:
                    CAPTURE["handles"].append((space, region, space.draw_handler_add(_draw_mask, (), region, 'POST_PIXEL')))
                except (TypeError, ValueError):
                    pass          # that editor has no such region
        context.window.cursor_modal_set('CROSSHAIR')
        context.workspace.status_text_set("Drag a square anywhere for the picture, let go to take it.    Esc or right click: cancel")
        context.window_manager.modal_handler_add(self)
        _redraw_window(context.window)
        return {'RUNNING_MODAL'}

    def _done(self, context):
        _mask_off()
        context.window.cursor_modal_restore()
        context.workspace.status_text_set(None)
        _redraw_window(context.window)

    def cancel(self, context):          # BFA #7405 (review): ended from outside (a file opens): the mask went on being drawn, and the next capture was refused
        self._done(context)

    def _confirm(self, context):
        rect, window = CAPTURE["rect"], context.window
        self._done(context)
        bpy.app.timers.register(lambda: _take(window, rect), first_interval=0.15)          # after the screen is drawn without the mask
        return {'FINISHED'}

    def modal(self, context, event):
        mouse = (event.mouse_x, event.mouse_y)
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            self._done(context)
            return {'CANCELLED'}
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            self.start = mouse
        elif event.type == 'LEFTMOUSE' and event.value == 'RELEASE':          # BFA #7405: a drawn square is taken at once; a click without a drag does nothing
            self.start = None
            rect = CAPTURE["rect"]
            if rect is not None and rect[2] >= MIN_SIDE:
                return self._confirm(context)
            CAPTURE["rect"] = None
            _redraw_window(context.window)
        elif event.type == 'MOUSEMOVE' and self.start is not None:
            dx, dy = mouse[0] - self.start[0], mouse[1] - self.start[1]
            side = max(abs(dx), abs(dy))          # a picture is square
            CAPTURE["rect"] = (self.start[0] - (side if dx < 0 else 0), self.start[1] - (side if dy < 0 else 0), side)
            _redraw_window(context.window)
        return {'RUNNING_MODAL'}


class BFA_RIG_OT_picture_load(Heard, bpy.types.Operator):
    """Use an image file as the asset's picture"""
    bl_idname = "bfa_rig.picture_load"
    bl_label = "Load Image"
    bl_options = {'INTERNAL'}
    filepath: StringProperty(subtype='FILE_PATH', options={'SKIP_SAVE'})
    filter_image: BoolProperty(default=True, options={'HIDDEN'})
    filter_folder: BoolProperty(default=True, options={'HIDDEN'})

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        if not os.path.isfile(self.filepath):
            self.report({'WARNING'}, "No image file chosen")
            return {'CANCELLED'}
        clear()
        _set(self.filepath)
        _redraw(context)
        return {'FINISHED'}


class BFA_RIG_OT_picture_clear(bpy.types.Operator):
    """Go back to the picture drawn from the joints"""
    bl_idname = "bfa_rig.picture_clear"
    bl_label = "Clear Picture"
    bl_options = {'INTERNAL'}

    def execute(self, context):
        clear()
        _redraw(context)
        return {'FINISHED'}


classes = (BFA_RIG_OT_picture_capture, BFA_RIG_OT_picture_load, BFA_RIG_OT_picture_clear)


def register():
    PICKED["preview"] = bpy.utils.previews.new()
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    _mask_off()
    clear()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    if PICKED["preview"] is not None:
        bpy.utils.previews.remove(PICKED["preview"])
        PICKED["preview"] = None
