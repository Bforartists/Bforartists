# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7405: the picture of an armature asset, chosen beside its name when it is saved: Capture from Viewport (framed on the asset, its bones drawn over it, overlays off) or Load Image. Without one the
asset keeps the diagram tile drawn from its joints (tile.py). The file is a temporary one and is removed once another takes its place."""
import os
import tempfile

import bpy
import bpy.utils.previews
import gpu
import numpy as np
from bpy.props import BoolProperty, StringProperty
from mathutils import Matrix, Vector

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
    col.operator("bfa_rig.picture_capture", icon='RENDER_STILL')
    col.operator("bfa_rig.picture_load", icon='FILE_FOLDER')
    if PICKED["path"]:
        col.operator("bfa_rig.picture_clear", icon='X')


def _redraw(context):
    for a in context.screen.areas if context.screen else ():
        a.tag_redraw()


def subject(context):
    """(bones [(head, tail)], joints [point]) of the asset being named, in world space: the guided steps' bones and answers, else the armature's bones"""
    from . import wizard as W
    if W.active() and W.rig_of() is not None:
        M = W.rig_of().matrix_world
        sub = W.WZ.get("subset")
        bones = [(M @ h, M @ t) for n, (h, t) in W.preview_bones().items() if not sub or n in sub]
        joints = [M @ W.place_pos(j) for _i, j in W.filled()] if "template" in W.WZ else []
        return bones, joints
    ob = context.object
    if ob is None or ob.type != 'ARMATURE':
        return [], []
    M = ob.matrix_world
    if ob.mode == 'EDIT':
        return [(M @ b.head, M @ b.tail) for b in ob.data.edit_bones], []
    return [(M @ b.head_local, M @ b.tail_local) for b in ob.data.bones], []


def framed(rv3d, points):
    """an orthographic view from the viewport's direction that holds `points` with a margin: (view matrix, projection matrix)"""
    R = rv3d.view_rotation.to_matrix().to_4x4()
    flat = [R.inverted() @ q for q in points]
    lo = [min(v[i] for v in flat) for i in range(3)]
    hi = [max(v[i] for v in flat) for i in range(3)]
    half = max(hi[0] - lo[0], hi[1] - lo[1], 1e-3) * 0.62
    mid = R @ Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2))
    far = max(hi[2] - lo[2], half) * 20.0
    view = (Matrix.Translation(mid + R.to_3x3() @ Vector((0.0, 0.0, far / 2))) @ R).inverted()
    proj = Matrix(((1.0 / half, 0, 0, 0), (0, 1.0 / half, 0, 0), (0, 0, -2.0 / far, -1.0), (0, 0, 0, 1.0)))
    return view, proj


def paint(px, view, proj, bones, joints):
    """the asset's capsules and joints over the captured pixels (rows from the bottom up, RGBA 0..1)"""
    size = px.shape[0]
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) + 0.5

    def at(q):
        v = (proj @ view) @ q.to_4d()
        return ((v.x / v.w + 1.0) * size / 2, (v.y / v.w + 1.0) * size / 2)

    def blend(mask, col, alpha):
        a_ = (mask * alpha)[..., None]
        px[..., :3] = px[..., :3] * (1.0 - a_) + np.array(col, np.float32) * a_
    for h, t in bones:
        a_, b_ = at(h), at(t)
        d = (b_[0] - a_[0], b_[1] - a_[1])
        ln2 = d[0] * d[0] + d[1] * d[1]
        if ln2 < 1.0:
            continue
        k = np.clip(((xx - a_[0]) * d[0] + (yy - a_[1]) * d[1]) / ln2, 0.0, 1.0)
        dist = np.hypot(xx - a_[0] - k * d[0], yy - a_[1] - k * d[1])
        r = max(5.0, min(12.0, 0.11 * ln2 ** 0.5))
        blend(np.clip(r + 0.5 - dist, 0.0, 1.0), (0.45, 0.72, 1.0), 0.45)
        blend(np.clip(1.5 - np.abs(dist - r), 0.0, 1.0), (0.75, 0.88, 1.0), 0.95)
    for q in joints or [b[0] for b in bones] + [b[1] for b in bones]:
        c = at(q)
        dist = np.hypot(xx - c[0], yy - c[1])
        blend(np.clip(8.5 - dist, 0.0, 1.0), (0.05, 0.05, 0.05), 0.9)
        blend(np.clip(6.0 - dist, 0.0, 1.0), (1.0, 0.8, 0.15), 1.0)


class BFA_RIG_OT_picture_capture(bpy.types.Operator):
    """Take the asset's picture: the asset with its bones, seen from where the viewport looks, without overlays"""
    bl_idname = "bfa_rig.picture_capture"
    bl_label = "Capture from Viewport"
    bl_options = {'INTERNAL'}

    def execute(self, context):
        area = context.area if context.area is not None and context.area.type == 'VIEW_3D' else next((a for a in context.screen.areas if a.type == 'VIEW_3D'), None)
        if area is None or bpy.app.background:
            self.report({'WARNING'}, "No 3D View to take the picture from")
            return {'CANCELLED'}
        region = next(r for r in area.regions if r.type == 'WINDOW')
        space = area.spaces.active
        bones, joints = subject(context)
        if not bones:
            self.report({'WARNING'}, "No armature asset to take a picture of")
            return {'CANCELLED'}
        # BFA #7405: framed on the asset (the whole view showed a whole body with a small limb somewhere in it)
        view, proj = framed(space.region_3d, [q for b in bones for q in b])
        keep = (space.overlay.show_overlays, space.show_gizmo)
        off = gpu.types.GPUOffScreen(SIZE, SIZE)
        try:
            space.overlay.show_overlays, space.show_gizmo = False, False
            with off.bind():
                off.draw_view3d(context.scene, context.view_layer, space, region, view, proj, do_color_management=True, draw_background=True)
                buf = gpu.state.active_framebuffer_get().read_color(0, 0, SIZE, SIZE, 4, 0, 'UBYTE')
                buf.dimensions = SIZE * SIZE * 4
                px = np.array(buf, np.float32).reshape(SIZE, SIZE, 4) / 255.0
        finally:
            space.overlay.show_overlays, space.show_gizmo = keep
            off.free()
        paint(px, view, proj, bones, joints)
        px[..., 3] = 1.0
        clear()
        path = os.path.join(tempfile.gettempdir(), "bfa_rig_picture_%d.png" % os.getpid())
        img = bpy.data.images.new("bfa_rig_capture", SIZE, SIZE, alpha=True)
        try:
            img.pixels.foreach_set(px.ravel())
            img.filepath_raw, img.file_format = path, 'PNG'
            img.save()
        finally:
            bpy.data.images.remove(img)
        _set(path)
        _redraw(context)
        self.report({'INFO'}, "Picture taken from the viewport")
        return {'FINISHED'}


class BFA_RIG_OT_picture_load(bpy.types.Operator):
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
    clear()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    if PICKED["preview"] is not None:
        bpy.utils.previews.remove(PICKED["preview"])
        PICKED["preview"] = None
