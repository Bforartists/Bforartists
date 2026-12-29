# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
The picture of an armature asset (#7201), chosen before it is saved: Capture Picture or Load Image. Without one the
asset keeps the diagram tile drawn from its joints (tile.py). A picture the artist has put on the asset, by these
buttons or by the program's own preview tools, stays when the asset is saved again; Clear brings the diagram back.

What is chosen belongs to one asset (the armature, and the bones of it) until that asset is saved: it is not handed to
the next one. The file of a capture is temporary and is removed once another takes its place.

Capture Picture draws its square as the program's own preview capture does (ASSET_OT_screenshot_preview) and takes it
as soon as the mouse is let go. That operator writes into an asset that already exists; the one being made does not yet,
so the gesture is made here. For the shot the overlays, the gizmos and the guide are off, and of the tool's own drawing
only the bones and joints of the asset stay (draw_asset): without them the picture of an armature shows no armature.
"""
import math
import os
import zlib

import bpy
import bpy.utils.previews
import gpu
import numpy as np
from bpy.app.translations import pgettext_n as n_, pgettext_rpt as rpt_
from bpy.props import BoolProperty, StringProperty
from gpu_extras.batch import batch_for_shader

from .heard import Heard

# the file picked and not saved yet, whose asset it is (key()), and whether Clear asked for the diagram again
PICKED = dict(path="", preview=None, of=None, clear=False)
SIZE = 256
# on the armature: a print of the diagram the kit put on it, or OWN for a picture the artist chose
TILE = "bfa_rig_tile"
OWN = "own"
CLEAN = dict(on=False, spaces=[], timer=None)          # while a shot is taken: what was switched off for it


def _shot_file():
    """where a captured picture waits for the save: the folder of this session, so one never saved goes with it when the
    program is closed"""
    return os.path.join(bpy.app.tempdir, "bfa_rig_picture_%d.png" % os.getpid())


def clear():
    """forgets what was picked"""
    path = PICKED["path"]
    if path and path == _shot_file() and os.path.isfile(path):          # never a file the artist loaded
        try:
            os.remove(path)
        except OSError:
            pass
    PICKED.update(path="", of=None, clear=False)
    if PICKED["preview"] is not None:
        PICKED["preview"].clear()


# --------------------------------------------------------------------------------------------- whose picture it is
def key(rig, subset=None, coll=None):
    return (rig.session_uid, tuple(sorted(subset or ())), coll or "")


def _current():
    """(armature, bones, collection) of the asset being made or edited now, or None"""
    from . import asset_details as P, guided_steps as W
    if W.active() and W.rig_of() is not None:
        return W.rig_of(), W.WZ.get("subset"), None
    if P.active() and P.rig_of() is not None:
        return P.rig_of(), P.PE.get("subset"), P.PE.get("coll")
    return None


def choice():
    """what was chosen for the current asset: dict(path, clear); a save takes it"""
    cur = _current()
    mine = cur is not None and PICKED["of"] == key(*cur)
    path = PICKED["path"] if mine else ""
    return dict(path=path if path and os.path.isfile(path) else "", clear=mine and PICKED["clear"])


def saved_object():
    """the object that holds the asset being edited, once it has been saved; None before"""
    from . import states
    cur = _current()
    if cur is None:
        return None
    rig, subset, coll = cur
    if coll:
        coll = rig.data.collections_all.get(coll)
        import json
        subset = json.loads(coll["bfa_rigging_bones"]) if coll else None
    if not subset:
        return rig if rig.asset_data is not None else None
    rec = states.record_of(rig, subset)
    ob = states.saved_copy(rec) if rec else None
    return ob if ob is not None and ob.asset_data is not None else None


def print_of(preview):
    return "%08x" % zlib.crc32(np.array(preview.image_pixels[:], np.int32).tobytes())


def own(rig):
    """True when the asset's picture is the artist's and not the diagram the kit drew: a save keeps it"""
    preview = rig.preview if rig is not None and rig.asset_data is not None else None
    if preview is None or not preview.image_size[0]:
        return False
    mark = rig.get(TILE)
    if mark is None:          # no save of the kit's yet: only a picture somebody set counts
        return preview.is_image_custom
    return mark != print_of(preview)


def hand_over(old, new):
    """the artist's picture of the copy saved before goes to the new copy of the same asset"""
    new.preview_ensure()
    was, now = old.preview, new.preview
    now.image_size = was.image_size
    now.image_pixels = was.image_pixels[:]
    if was.icon_size[0]:
        now.icon_size = was.icon_size
        now.icon_pixels = was.icon_pixels[:]
    new[TILE] = OWN


def _set(path, of):
    PICKED.update(path=path, of=of, clear=False)
    if PICKED["preview"] is not None:
        PICKED["preview"].clear()
        PICKED["preview"].load("asset", path, 'IMAGE')


def draw(layout, context):
    """the picture of the asset in the sidebar, beside its name (the buttons are in the tool settings, the Armature
    menu and the tool shelf)"""
    now = choice()
    if now["clear"]:
        layout.label(text="Picture: drawn from the joints at the next save")
        return
    pv = PICKED["preview"]
    if now["path"] and pv is not None and "asset" in pv:
        layout.template_icon(icon_value=pv["asset"].icon_id, scale=5.0)
        return
    rig = saved_object()
    if rig is not None and own(rig):
        layout.template_icon(icon_value=rig.preview.icon_id, scale=5.0)


def can_clear():
    now = choice()
    return bool(now["path"]) or (not now["clear"] and own(saved_object()))


def entries():
    """the picture's operators, for every place that shows the tool's"""
    out = [("bfa_rig.picture_capture", n_("Capture Picture"), 'MAKE_SCREENSHOT', {}),
           ("bfa_rig.picture_load", n_("Load Picture"), 'FILE_FOLDER', {})]
    if can_clear():
        out.append(("bfa_rig.picture_clear", n_("Clear Picture"), 'X', {}))
    return out


def draw_buttons(row, context, words=True):
    for idname, text, icon, _kwargs in entries():
        row.operator(idname, text=text if words else "", icon=icon)


def _redraw(context):
    for a in context.screen.areas if context.screen else ():
        a.tag_redraw()


SPACES = ("SpaceView3D", "SpaceOutliner", "SpaceProperties", "SpaceImageEditor", "SpaceNodeEditor",
          "SpaceDopeSheetEditor", "SpaceGraphEditor", "SpaceNLA",
          "SpaceSequenceEditor", "SpaceTextEditor", "SpaceConsole", "SpaceInfo", "SpaceFileBrowser",
          "SpacePreferences", "SpaceSpreadsheet", "SpaceClipEditor")
REGIONS = ("WINDOW", "HEADER", "TOOL_HEADER", "UI", "TOOLS",
           "ASSET_SHELF", "ASSET_SHELF_HEADER", "NAVIGATION_BAR", "FOOTER")
MIN_SIDE = 16
# rect: (x, y, side) in window pixels; at: the window pointer it is drawn in
CAPTURE = dict(rect=None, handles=[], at=None)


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
        edges = ((x0 - t, y0 - t, x1 + t, y0), (x0 - t, y1, x1 + t, y1 + t), (x0 - t, y0, x0, y1), (x1, y0, x1 + t, y1))
        for ex0, ey0, ex1, ey1 in edges:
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


def taking():
    """True while the window is drawn for a shot: the tool draws nothing but draw_asset() then"""
    return CLEAN["on"]


def draw_asset(region, rv3d):
    """what the asset is, over the model: its bones, its joints, the plug and the sockets, with the marks of the steps
    and of the drawn picture, and no words"""
    import json
    from . import contract as C, overlay as O, asset_details as P, guided_steps as W
    cur = _current()
    if cur is None or P.PE.get("readonly"):
        return
    rig, subset, coll = cur
    if coll:
        coll = rig.data.collections_all.get(coll)
        subset = json.loads(coll["bfa_rigging_bones"]) if coll else ()
    c = W.contract() if W.active() else P.PE["c"]
    at = {n: (O.project(region, rv3d, h), O.project(region, rv3d, t)) for n, h, t, _sel in O._rig_bones(rig)}
    s, col = O.ui(), O.make_colour()
    gpu.state.blend_set('ALPHA')
    for n, (a, b) in at.items():
        if a is None or b is None or subset and n not in subset or not rig.data.bones[n].use_deform:
            continue
        r = max(3.0 * s, min(11.0 * s, 0.11 * math.hypot(b[0] - a[0], b[1] - a[1])))
        O.capsule(a, b, r, (*col, 0.45), (*col, 0.95), 1.5 * s)
    v = C.variant_of(c)
    plug = c["plug"].get("joint")
    marks = [(j, 'plug' if j["id"] == plug else 'joint') for j in v["joints"]]
    marks += [(k, 'socket') for k in v.get("sockets", ())]
    for m, kind in marks:
        q = at.get(m.get("bone"), (None, None))[0 if m.get("end", "head") == "head" else 1]
        if q is not None:
            O.draw_handle(q, kind, O.HANDLE_PX * s, tint=col if kind == 'joint' else None)
    O.flush()
    gpu.state.blend_set('NONE')


def _hide(window):
    CLEAN["on"] = True
    for area in window.screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            CLEAN["spaces"].append((space, space.overlay.show_overlays, space.show_gizmo))
            space.overlay.show_overlays = False
            space.show_gizmo = False
    _redraw_window(window)


def _show():
    for space, overlays, gizmos in CLEAN["spaces"]:
        try:
            space.overlay.show_overlays, space.show_gizmo = overlays, gizmos
        except ReferenceError:          # the screen went with the file
            pass
    CLEAN.update(on=False, spaces=[], timer=None)


def stop():
    """a file opens or the add-on goes in the moment of a shot: the timer goes with it, what it switched off must not"""
    if CLEAN["timer"] is not None and bpy.app.timers.is_registered(CLEAN["timer"]):
        bpy.app.timers.unregister(CLEAN["timer"])
    _show()


def _take(window, rect, of):
    """the square of the window as the picture. Run by a timer, after the mask is off the screen"""
    x, y, side = rect
    whole = os.path.join(bpy.app.tempdir, "bfa_rig_window_%d.png" % os.getpid())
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
    path = _shot_file()
    try:
        out.pixels.foreach_set(cut.ravel())
        out.scale(SIZE, SIZE)
        clear()
        out.filepath_raw, out.file_format = path, 'PNG'
        out.save()
    finally:
        bpy.data.images.remove(out)
    _set(path, of)
    _redraw_window(window)


class BFA_RIG_OT_picture_capture(Heard, bpy.types.Operator):
    """Take the asset's picture: drag a square anywhere in the window, it is taken when you let go (Esc or right click:
    cancel)"""
    bl_idname = "bfa_rig.picture_capture"
    bl_label = "Capture Picture"
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):          # BFA #7405: in the tool shelf it is greyed outside the steps that have a picture
        from . import tool
        return tool.making(context)

    def invoke(self, context, event):
        if bpy.app.background or context.window is None:
            self.report({'WARNING'}, rpt_("No window to take the picture from"))
            return {'CANCELLED'}
        if CAPTURE["handles"] or CLEAN["on"] or _current() is None:
            return {'CANCELLED'}
        self.of = key(*_current())
        self.start = None
        CAPTURE.update(rect=None, at=context.window.as_pointer())
        for name in SPACES:
            space = getattr(bpy.types, name, None)
            if space is None:
                continue
            for region in REGIONS:
                try:
                    CAPTURE["handles"].append(
                        (space, region, space.draw_handler_add(_draw_mask, (), region, 'POST_PIXEL')))
                except (TypeError, ValueError):
                    pass          # that editor has no such region
        context.window.cursor_modal_set('CROSSHAIR')
        context.workspace.status_text_set(
            rpt_("Drag a square anywhere for the picture, let go to take it.    Esc or right click: cancel"))
        context.window_manager.modal_handler_add(self)
        _redraw_window(context.window)
        return {'RUNNING_MODAL'}

    def _done(self, context):
        _mask_off()
        context.window.cursor_modal_restore()
        context.workspace.status_text_set(None)
        _redraw_window(context.window)

    def cancel(self, context):          # ended from outside (a file opens): else the mask stays and no capture starts
        self._done(context)

    def _confirm(self, context):
        rect, window, of = CAPTURE["rect"], context.window, self.of
        self._done(context)
        _hide(window)

        def shoot():
            try:
                _take(window, rect, of)
            finally:
                _show()
                _redraw_window(window)
        CLEAN["timer"] = shoot
        bpy.app.timers.register(shoot, first_interval=0.15)          # after the window is drawn without all that
        return {'FINISHED'}

    def modal(self, context, event):
        mouse = (event.mouse_x, event.mouse_y)
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            self._done(context)
            return {'CANCELLED'}
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            self.start = mouse
        elif event.type == 'LEFTMOUSE' and event.value == 'RELEASE':          # a click without a drag does nothing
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

    @classmethod
    def poll(cls, context):
        from . import tool
        return tool.making(context)

    def execute(self, context):
        if not os.path.isfile(self.filepath) or _current() is None:
            self.report({'WARNING'}, rpt_("No image file chosen"))
            return {'CANCELLED'}
        of = key(*_current())
        clear()
        _set(self.filepath, of)
        _redraw(context)
        return {'FINISHED'}


class BFA_RIG_OT_picture_clear(bpy.types.Operator):
    """Go back to the picture drawn from the joints"""
    bl_idname = "bfa_rig.picture_clear"
    bl_label = "Clear Picture"
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        from . import tool
        return tool.making(context) and can_clear()

    def execute(self, context):
        cur, picked = _current(), choice()["path"]
        clear()
        if not picked and cur is not None:          # the asset has the artist's picture: the next save draws again
            PICKED.update(of=key(*cur), clear=True)
            self.report({'INFO'}, rpt_("The picture drawn from the joints comes back with Save Asset"))
        _redraw(context)
        return {'FINISHED'}


classes = (BFA_RIG_OT_picture_capture, BFA_RIG_OT_picture_load, BFA_RIG_OT_picture_clear)


def register():
    PICKED["preview"] = bpy.utils.previews.new()
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    _mask_off()
    stop()
    clear()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    if PICKED["preview"] is not None:
        bpy.utils.previews.remove(PICKED["preview"])
        PICKED["preview"] = None
