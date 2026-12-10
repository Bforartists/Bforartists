# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""The Layers panel mirror, its pending-edit queue, and the layer buttons / OpenRaster wrapper operators.

The layer operations themselves (new, delete, duplicate, merge down, move, add image as layer, make
layered, and every per-layer setting) are the NATIVE operators image.bfa_layer_* (image_bfa_layer_ops.cc).
Each of them is one undo step with exact pixel restore. This module blends no pixels.

PROTOTYPE SCAFFOLDING: the mirror below exists only because a UIList cannot draw custom-property groups. A native
UI list (or an RNA collection of layers) replaces it, and with it the pending queue and the timers.

The mirror. A custom-property group cannot be drawn in a UIList, so the stack is copied into a
CollectionProperty on the WindowManager (top layer first, as the list is drawn). It is rebuilt by a timer
that watches stack.signature(), and after every layer button and every undo. Every row carries the datablock
name of its layer image (`image_name`): edits are addressed by that name and the stack index is resolved when
the edit is applied, so a row that is stale for a moment (after a Move, after an undo) cannot send an edit
to another layer.

Edits in the mirror go to image.bfa_layer_set (one undo step each):
  * name, visible, locked, reference, blend and the active layer: queued and committed at once;
  * opacity and depth are sliders that fire an update on every mouse move. While dragging, the value is
    written straight into the stack property (no undo step, the editor shows it live on the GPU) and the
    original value is remembered; ONE image.bfa_layer_set call with the final value is made
    COMMIT_DELAY after the last change. That call is the undo step: undo goes back to the value from
    before the drag.
The queue ("pending") holds an edit only while the native operator refuses to run, and that is exactly while an
undo step is being built (a brush stroke or another tool that owns the step): the poll of image.bfa_layer_set
is the one authority, no modal-operator guess. Constraints:
  * a layer button or an Undo while an edit is pending first commits it (wrapper operator BFAPL_OT_layer_action,
    handlers below), so the edit is never applied to a layer the button moved;
  * when the edit cannot be committed before an undo (a stroke is running) it is dropped: the live write is
    reverted and the mirror rebuilt, so the panel and the stack never disagree;
  * remaining window: a stroke that starts less than COMMIT_DELAY after a slider change is recorded as an undo
    step BEFORE that change (the change is committed right after the stroke), so undoing the stroke does not
    undo the slider change. No data is lost and the panel shows what the stack holds.
The group `bfa_paint` is written by two Python paths: `_live_write` below (opacity / depth while dragging) and
stack._write for the OpenRaster import (ora.py). Everything else goes through the native operators.
"""
import time
import bpy
from bpy.props import (BoolProperty, CollectionProperty, EnumProperty, FloatProperty, IntProperty,
                       StringProperty)
from bpy.types import Operator, PropertyGroup

from . import stack, ora

_state = {"syncing": False, "sig": None, "flat": "", "pending": {}, "pending_t": 0.0}
COMMIT_DELAY = 0.1          # seconds between the last slider change and the undo step
NATIVE_BUSY = "Finish the running stroke or tool first"


def image_spaces():
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type == 'IMAGE_EDITOR':
                yield win, area, area.spaces.active


def find_flat(context=None):
    """The layered image the UI should show: from the active Image Editor, or any editor, or last used."""
    cands = []
    if context is not None and getattr(context, "space_data", None) and context.space_data.type == 'IMAGE_EDITOR':
        cands.append(context.space_data)
    cands += [s for _, _, s in image_spaces()]
    for s in cands:
        img = s.image
        if stack.is_layered(img):
            return img
        own = stack.owner_of(img)
        if own is not None:
            return own
    return bpy.data.images.get(_state["flat"])


def redraw():
    for _, area, _ in image_spaces():
        area.tag_redraw()


def _override():
    """Context for operator calls made from a timer: any Image Editor."""
    for win, area, _ in image_spaces():
        region = next((r for r in area.regions if r.type == 'WINDOW'), None)
        if region:
            return bpy.context.temp_override(window=win, area=area, region=region)
    return None


def native_ready():
    """True when the native layer operators accept a call now. Their poll refuses only while an undo step
    is being built (a stroke or tool is running); any other modal operator does not matter to them."""
    ov = _override()
    try:
        if ov is not None:
            with ov:
                return bool(bpy.ops.image.bfa_layer_set.poll())
        return bool(bpy.ops.image.bfa_layer_set.poll())
    except Exception:
        return False


def set_layer(flat, index, **kw):
    """One undo step: image.bfa_layer_set. Returns True when it finished."""
    ov = _override()
    try:
        if ov is not None:
            with ov:
                r = bpy.ops.image.bfa_layer_set(image=flat.name, index=index, **kw)
        else:
            r = bpy.ops.image.bfa_layer_set(image=flat.name, index=index, **kw)
    except RuntimeError as e:
        print("bfa_paint_layers_spike: layer_set refused:", str(e).strip().splitlines()[-1])
        return False
    _state["sig"] = None
    return 'FINISHED' in r


# ---------------------------------------------------------------------------------------------
# Pending edits. Key: (flat name, layer key) with the layer key = datablock name of the layer image
# ("#<index>" for an empty slot); the stack index is looked up when the edit is applied.
# ---------------------------------------------------------------------------------------------

def _layer_key(L):
    return L.image.name if L.image is not None else "#%d" % L.index


def _resolve(flat, key):
    """Stack index of the layer with this key, or None when the layer is gone."""
    if not stack.is_layered(flat):
        return None
    if key.startswith("#"):
        i = int(key[1:])
        return i if 0 <= i < stack.count(flat) else None
    for L in stack.layers(flat):
        if L.image is not None and L.image.name == key:
            return L.index
    return None


def _queue(flat, key, **kw):
    ent = _state["pending"].setdefault((flat.name, key), {"kw": {}, "orig": {}})
    ent["kw"].update(kw)
    _state["pending_t"] = time.time()
    _schedule()
    return ent


def _schedule():
    if not bpy.app.timers.is_registered(_commit_timer):
        bpy.app.timers.register(_commit_timer, first_interval=COMMIT_DELAY, persistent=True)


def _commit_timer():
    if not _state["pending"]:
        return None
    wait = COMMIT_DELAY - (time.time() - _state["pending_t"])
    if wait > 0:
        return wait
    commit_pending()
    return 0.1 if _state["pending"] else None


def commit_pending(force=False):
    """Send the queued edits to the native operator. Returns True when nothing is pending afterwards.
    Edits stay queued while the native poll refuses (a stroke runs); an edit whose layer is gone is dropped."""
    if not _state["pending"]:
        return True
    if not force and time.time() - _state["pending_t"] < COMMIT_DELAY:
        return False
    if not native_ready():
        return False
    pend, _state["pending"] = _state["pending"], {}
    for (fname, key), ent in pend.items():
        flat = bpy.data.images.get(fname)
        idx = _resolve(flat, key) if flat is not None and not stack.linked_reason(flat) else None
        if idx is None:
            continue
        if not set_layer(flat, idx, **ent["kw"]):
            _state["pending"].setdefault((fname, key), ent)
    if _state["pending"]:
        return False
    sync(force=True)
    return True


def discard_pending():
    """Drop the queued edits: undo the live writes and rebuild the mirror from the stack, so the panel shows
    what the stack holds."""
    pend, _state["pending"] = _state["pending"], {}
    for (fname, key), ent in pend.items():
        flat = bpy.data.images.get(fname)
        idx = _resolve(flat, key) if flat is not None else None
        if idx is None:
            continue
        for prop, v in ent["orig"].items():
            _live_write(flat, idx, prop, v)
    _state["sig"] = None
    sync(force=True)


def _live_write(flat, idx, key, value):
    """Write a value into the stack property without an undo step (editor shows it on the next redraw)."""
    try:
        stack.layer(flat, idx).set(**{key: value})
    except stack.StackError:
        return
    redraw()


def _item_update(prop):
    def update(self, context):
        if _state["syncing"]:
            return
        flat = bpy.data.images.get(_state["flat"])
        if not stack.is_layered(flat):
            return
        if stack.linked_reason(flat):          # linked data: refuse, the next sync restores the old value
            _state["sig"] = None
            return
        key = self.image_name
        idx = _resolve(flat, key)
        if idx is None:                        # the row is out of date (layer gone): rebuild it
            _state["sig"] = None
            return
        if prop in ("opacity", "depth"):
            v = float(getattr(self, prop))
            ent = _queue(flat, key)
            ent["orig"].setdefault(prop, getattr(stack.layer(flat, idx), prop))
            _live_write(flat, idx, prop, v)
            ent["kw"][prop] = v
            return
        commit_pending(force=True)             # keep the order of user actions
        if prop == "blend":
            kw = {"blend": int(self.blend)}
        elif prop == "name":
            kw = {"name": self.name}
        else:
            kw = {prop: bool(getattr(self, prop))}
        # One undo step per edit. While a stroke runs the native operator refuses: it stays queued.
        _queue(flat, key, **kw)
        commit_pending(force=True)
    return update


def _index_update(self, ctx):
    if _state["syncing"]:
        return
    flat = bpy.data.images.get(_state["flat"])
    if not stack.is_layered(flat) or stack.linked_reason(flat):
        return
    if 0 <= self.bfa_pl_index < len(self.bfa_pl_items):
        key = self.bfa_pl_items[self.bfa_pl_index].image_name
        idx = _resolve(flat, key)
        if idx is not None and idx != stack.active_index(flat):
            commit_pending(force=True)
            _queue(flat, key, make_active=True)
            commit_pending(force=True)


class BFAPL_Item(PropertyGroup):
    stack_index: IntProperty()
    image_name: StringProperty(description="Datablock name of the layer image: what an edit is addressed by")
    name: StringProperty(update=_item_update("name"))
    visible: BoolProperty(default=True, update=_item_update("visible"))
    locked: BoolProperty(update=_item_update("locked"))
    reference: BoolProperty(update=_item_update("reference"),
                            description="Seen in the editor, left out of the flat result")
    opacity: FloatProperty(min=0.0, max=1.0, default=1.0, subtype='FACTOR', update=_item_update("opacity"))
    blend: EnumProperty(items=stack.BLEND_ITEMS, default=str(stack.MIX), update=_item_update("blend"))
    depth: FloatProperty(min=0.0, soft_max=1000.0, default=0.0, update=_item_update("depth"),
                         description="Distance from the camera for 3D views of the stack, 0 = automatic")


def sync(context=None, force=False):
    """Rebuild the mirror from the stack of the current flat image."""
    wm = bpy.context.window_manager
    flat = find_flat(context)
    sig = stack.signature(flat) if flat else None
    if not force and sig == _state["sig"] and (flat.name if flat else "") == _state["flat"]:
        return False
    if flat is None or sig is None:
        _state["syncing"] = True
        try:
            wm.bfa_pl_items.clear()
        finally:
            _state["syncing"] = False
        _state.update(sig=None, flat=flat.name if flat else "")
        redraw()
        return True
    _state["syncing"] = True
    try:
        wm.bfa_pl_items.clear()
        act = stack.active_index(flat)
        pos = 0
        for L in reversed(list(stack.layers(flat))):
            it = wm.bfa_pl_items.add()
            it.stack_index = L.index
            it.image_name = _layer_key(L)
            it.name, it.visible, it.locked = L.name, bool(L.visible), bool(L.locked)
            it.reference, it.opacity, it.blend = bool(L.reference), L.opacity, str(L.blend)
            it.depth = float(L.depth)
            if L.index == act:
                pos = len(wm.bfa_pl_items) - 1
        wm.bfa_pl_index = pos
    finally:
        _state["syncing"] = False
    _state.update(sig=sig, flat=flat.name)
    redraw()
    return True


def _tick():
    try:
        commit_pending()
        if not _state["pending"]:        # do not rebuild the mirror under a slider that is being dragged
            sync()
    except Exception as e:               # a timer must never raise
        print("bfa_paint_layers_spike timer:", e)
    return 0.2


# ---------------------------------------------------------------------------------------------
# Layer buttons. Each one commits the queued edits first, then calls the native operator, so an edit
# made a moment before is applied to the layer it was made on and sits before the button's undo step.
# ---------------------------------------------------------------------------------------------

_ACTIONS = {
    "NEW": ("bfa_layer_new", {}, "New Layer", "Add an empty layer above the active one"),
    "DELETE": ("bfa_layer_delete", {}, "Delete Layer", "Delete the active layer"),
    "MOVE_UP": ("bfa_layer_move", {"direction": 1}, "Move Layer Up", "Move the active layer up"),
    "MOVE_DOWN": ("bfa_layer_move", {"direction": -1}, "Move Layer Down", "Move the active layer down"),
    "DUPLICATE": ("bfa_layer_duplicate", {}, "Duplicate Layer", "Duplicate the active layer"),
    "MERGE_DOWN": ("bfa_layer_merge_down", {}, "Merge Down", "Merge the active layer into the one below"),
    "REFRESH": ("bfa_layers_refresh", {"force": True}, "Update Flat Picture",
                "Re-blend the stored flat picture from the layers now"),
}


class BFAPL_OT_layer_action(Operator):
    bl_idname = "bfa_pl.layer_action"
    bl_label = "Layer Action"
    bl_options = {'REGISTER'}       # no UNDO: the native operator pushes its own step
    action: EnumProperty(items=[(k, v[2], v[3]) for k, v in _ACTIONS.items()])
    image: StringProperty()

    @classmethod
    def description(cls, context, properties):
        return _ACTIONS[properties.action][3]

    @classmethod
    def poll(cls, context):
        if not native_ready():
            cls.poll_message_set(NATIVE_BUSY)
            return False
        return True

    def execute(self, context):
        native, kw, label, _d = _ACTIONS[self.action]
        flat = bpy.data.images.get(self.image) or find_flat(context)
        if flat is None:
            return {'CANCELLED'}
        if not commit_pending(force=True):
            self.report({'WARNING'}, NATIVE_BUSY)
            return {'CANCELLED'}
        try:
            r = getattr(bpy.ops.image, native)(image=flat.name, **kw)
        except RuntimeError as e:
            self.report({'ERROR'}, str(e).strip().splitlines()[-1])
            return {'CANCELLED'}
        _state["sig"] = None
        sync(context, force=True)
        return {'FINISHED'} if 'FINISHED' in r else {'CANCELLED'}


# ---------------------------------------------------------------------------------------------
# Wrapper operators (file dialogs). The work is done by native operators or is a file conversion.
# They have no UNDO flag: the native operator they call pushes the undo step.
# ---------------------------------------------------------------------------------------------

class BFAPL_OT_add_image(Operator):
    bl_idname = "bfa_pl.add_image"
    bl_label = "Add Image as Layer"
    bl_description = "Add a picture file as a new layer (image.bfa_layer_new_from_image). It is resampled to the canvas size if it differs"
    bl_options = {'REGISTER'}
    filepath: StringProperty(subtype='FILE_PATH')
    filter_image: BoolProperty(default=True, options={'HIDDEN'})
    filter_folder: BoolProperty(default=True, options={'HIDDEN'})

    @classmethod
    def poll(cls, context):
        f = find_flat(context)
        return f is not None and not stack.linked_reason(f)

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        flat = find_flat(context)
        commit_pending(force=True)             # an edit queued a moment ago goes first, to its own layer
        try:
            r = bpy.ops.image.bfa_layer_new_from_image(image=flat.name, filepath=self.filepath)
        except RuntimeError as e:
            self.report({'ERROR'}, str(e).strip().splitlines()[-1])
            return {'CANCELLED'}
        _state["sig"] = None
        sync(context, force=True)
        return {'FINISHED'} if 'FINISHED' in r else {'CANCELLED'}


class BFAPL_OT_export_ora(Operator):
    bl_idname = "bfa_pl.export_ora"
    bl_label = "Export OpenRaster"
    bl_description = "Save the stack as an OpenRaster (.ora) file for Krita, GIMP and MyPaint"
    filepath: StringProperty(subtype='FILE_PATH')
    filter_glob: StringProperty(default="*.ora", options={'HIDDEN'})

    @classmethod
    def poll(cls, context):
        return find_flat(context) is not None

    def invoke(self, context, event):
        flat = find_flat(context)
        self.filepath = flat.name + ".ora"
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        commit_pending(force=True)
        try:
            ora.export_ora(find_flat(context), bpy.path.ensure_ext(self.filepath, ".ora"))
        except stack.StackError as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}
        return {'FINISHED'}


class BFAPL_OT_import_ora(Operator):
    bl_idname = "bfa_pl.import_ora"
    bl_label = "Import OpenRaster"
    bl_description = ("Open an OpenRaster (.ora) file as a new layered image. The import itself is not an undo "
                      "step (the new layers are made from a file, not by a layer operator): delete the image "
                      "to undo it")
    bl_options = {'REGISTER'}
    filepath: StringProperty(subtype='FILE_PATH')
    filter_glob: StringProperty(default="*.ora", options={'HIDDEN'})

    @classmethod
    def poll(cls, context):
        s = getattr(context, "space_data", None)
        return s and s.type == 'IMAGE_EDITOR'

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        try:
            flat = ora.import_ora(self.filepath)
        except Exception as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}
        context.space_data.image = flat
        _state["sig"] = None
        sync(context, force=True)
        return {'FINISHED'}


classes = (BFAPL_Item, BFAPL_OT_layer_action, BFAPL_OT_add_image, BFAPL_OT_export_ora, BFAPL_OT_import_ora)


# ---------------------------------------------------------------------------------------------
# Handlers
# ---------------------------------------------------------------------------------------------

@bpy.app.handlers.persistent
def _undo_pre(_dummy, *_a):
    """Ctrl+Z right after a slider drag: the drag becomes its own undo step first, so the undo goes back to
    the value from before the drag and not past the previous user action. When it cannot be committed (a
    stroke owns the undo step) the edit is dropped and the panel rebuilt: the undo would discard it anyway."""
    if _state["pending"] and not commit_pending(force=True):
        discard_pending()


@bpy.app.handlers.persistent
def _load_pre(_dummy, *_a):
    _state["pending"] = {}


@bpy.app.handlers.persistent
def _save_pre(_dummy, *_a):
    """Send a queued edit before the file is written. The native save-pre callback refreshes the flat pictures and
    packs the generated images (a test checks that an edit committed here is in the saved file)."""
    commit_pending(force=True)


@bpy.app.handlers.persistent
def _load_post(_dummy, *_a):
    _state.update(sig=None, flat="", pending={}, pending_t=0.0)


@bpy.app.handlers.persistent
def _undo_post(_dummy, *_a):
    _state["pending"] = {}     # nothing is queued after _undo_pre; a redo lands here with an empty queue
    _state["sig"] = None       # the timer rebuilds the mirror within 0.2 s


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.WindowManager.bfa_pl_items = CollectionProperty(type=BFAPL_Item)
    bpy.types.WindowManager.bfa_pl_index = IntProperty(update=_index_update)
    bpy.app.handlers.save_pre.append(_save_pre)
    bpy.app.handlers.load_post.append(_load_post)
    bpy.app.handlers.undo_post.append(_undo_post)
    bpy.app.handlers.redo_post.append(_undo_post)
    bpy.app.handlers.undo_pre.append(_undo_pre)
    bpy.app.handlers.redo_pre.append(_undo_pre)
    bpy.app.handlers.load_pre.append(_load_pre)
    if not bpy.app.timers.is_registered(_tick):
        bpy.app.timers.register(_tick, first_interval=0.5, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    for lst, f in ((bpy.app.handlers.save_pre, _save_pre), (bpy.app.handlers.load_post, _load_post),
                   (bpy.app.handlers.undo_post, _undo_post), (bpy.app.handlers.redo_post, _undo_post),
                   (bpy.app.handlers.undo_pre, _undo_pre), (bpy.app.handlers.redo_pre, _undo_pre),
                   (bpy.app.handlers.load_pre, _load_pre)):
        if f in lst:
            lst.remove(f)
    del bpy.types.WindowManager.bfa_pl_items
    del bpy.types.WindowManager.bfa_pl_index
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
