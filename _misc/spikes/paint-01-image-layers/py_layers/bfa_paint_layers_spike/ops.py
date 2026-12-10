"""The Layers panel mirror, its change handling, and the OpenRaster / add-image wrapper operators.

The layer operations themselves (new, delete, duplicate, merge down, move, add image as layer, make
layered, and every per-layer setting) are the NATIVE operators image.bfa_layer_* (image_bfa_layer_ops.cc).
Each of them is one undo step with exact pixel restore. Nothing here blends pixels any more.

PROTOTYPE SCAFFOLDING: the mirror below exists only because a UIList cannot draw custom-property groups. A native
UI list (or an RNA collection of layers) replaces it, and with it the debounce and the timer.

The mirror. A custom-property group cannot be drawn in a UIList, so the stack is copied into a
CollectionProperty on the WindowManager (top layer first, as the list is drawn). It is rebuilt by a timer
that watches stack.signature(), and after every operator or undo. Edits in the mirror go to
image.bfa_layer_set:
  * name, visible, locked, reference, blend and the active layer: one operator call each, at once;
  * opacity is a slider that fires an update on every mouse move. While dragging, the value is written
    straight into the stack property (no undo step, the editor shows it live on the GPU), and ONE
    image.bfa_layer_set call with the final value is made 0.25 s after the last change. That call is the
    undo step: undo goes back to the value from before the drag.
"""
import time
import bpy
from bpy.props import (BoolProperty, CollectionProperty, EnumProperty, FloatProperty, IntProperty,
                       StringProperty)
from bpy.types import Operator, PropertyGroup

from . import stack, ora

_state = {"syncing": False, "sig": None, "flat": "", "pending": {}, "pending_t": 0.0}
COMMIT_DELAY = 0.25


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


def _modal_running():
    """True while any window runs a modal operator of the user (a brush stroke, a transform...). The native
    lazy refresh is a modal operator too and does not count. This is only a hint to wait: the native layer
    operators refuse to run while an undo step is being built, and a refused edit stays pending."""
    return any(not op.bl_idname.endswith("bfa_layers_lazy_refresh")
               for w in bpy.context.window_manager.windows for op in w.modal_operators)


def commit_pending(force=False):
    """Send the debounced opacity changes to the native operator."""
    if not _state["pending"]:
        return
    if not force and time.time() - _state["pending_t"] < COMMIT_DELAY:
        return
    if _modal_running():
        return          # a stroke (or any modal operator) is running: a layer operator would replace its undo step; stay pending
    pend, _state["pending"] = _state["pending"], {}
    for (fname, idx), kw in pend.items():
        flat = bpy.data.images.get(fname)
        if stack.is_layered(flat) and not stack.linked_reason(flat):
            if not set_layer(flat, idx, **kw):
                # refused (a stroke or tool owns the undo step): keep the change, the timer retries
                _state["pending"].setdefault((fname, idx), {}).update(kw)
    if _state["pending"]:
        return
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
        idx = self.stack_index
        if prop in ("opacity", "depth"):
            v = float(getattr(self, prop))
            _live_write(flat, idx, prop, v)
            _state["pending"].setdefault((flat.name, idx), {})[prop] = v
            _state["pending_t"] = time.time()
            return
        commit_pending(force=True)             # keep the order of user actions
        if prop == "blend":
            kw = {"blend": int(self.blend)}
        elif prop == "name":
            kw = {"name": self.name}
        else:
            kw = {prop: bool(getattr(self, prop))}
        # One undo step per edit. While a stroke runs the native operator refuses: keep it pending.
        _state["pending"].setdefault((flat.name, idx), {}).update(kw)
        _state["pending_t"] = time.time()
        if not _modal_running():
            commit_pending(force=True)
    return update


def _index_update(self, ctx):
    if _state["syncing"]:
        return
    flat = bpy.data.images.get(_state["flat"])
    if not stack.is_layered(flat) or stack.linked_reason(flat):
        return
    if 0 <= self.bfa_pl_index < len(self.bfa_pl_items):
        idx = self.bfa_pl_items[self.bfa_pl_index].stack_index
        if idx != stack.active_index(flat):
            commit_pending(force=True)
            set_layer(flat, idx, make_active=True)


class BFAPL_Item(PropertyGroup):
    stack_index: IntProperty()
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
        commit_pending(force=True)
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


classes = (BFAPL_Item, BFAPL_OT_add_image, BFAPL_OT_export_ora, BFAPL_OT_import_ora)


# ---------------------------------------------------------------------------------------------
# Handlers
# ---------------------------------------------------------------------------------------------

@bpy.app.handlers.persistent
def _undo_pre(_dummy, *_a):
    """Ctrl+Z right after a slider drag: the drag becomes its own undo step first, so the undo goes back to
    the value from before the drag and not past the previous user action."""
    commit_pending(force=True)


@bpy.app.handlers.persistent
def _load_pre(_dummy, *_a):
    _state["pending"] = {}


@bpy.app.handlers.persistent
def _save_pre(_dummy, *_a):
    """Send a debounced edit before the file is written. The native save-pre callback refreshes the flat pictures and packs the
    generated images (a test checks that an edit committed here is in the saved file)."""
    commit_pending(force=True)


@bpy.app.handlers.persistent
def _load_post(_dummy, *_a):
    _state.update(sig=None, flat="", pending={}, pending_t=0.0)


@bpy.app.handlers.persistent
def _undo_post(_dummy, *_a):
    _state["pending"] = {}     # a drag that was not committed yet is discarded by an undo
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
