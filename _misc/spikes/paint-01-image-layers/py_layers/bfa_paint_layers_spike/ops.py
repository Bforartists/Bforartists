"""Operators, the UI mirror and the paint-over-active-layer workaround."""
import time
import bpy
from bpy.props import (BoolProperty, CollectionProperty, EnumProperty, FloatProperty, IntProperty,
                       StringProperty)
from bpy.types import Operator, PropertyGroup

from . import stack, ora

# ---------------------------------------------------------------------------------------------
# The mirror. A custom-property group is not drawable in a UIList, so the stack is copied into a
# CollectionProperty on the WindowManager (top layer first, as the list is drawn). Writes cannot happen
# in draw() (the WindowManager is an ID), so the mirror is rebuilt from operators, handlers and a
# timer that watches stack.signature(). Edits in the mirror write back through update callbacks.
# ---------------------------------------------------------------------------------------------

_state = {"syncing": False, "sig": None, "flat": "", "pending_flatten": 0.0, "cache": {},
          "paint_sum": None, "last_tick": 0.0}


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


def _flat_from_wm():
    return bpy.data.images.get(_state["flat"])


def _item_write(self, _ctx):
    """Update callback of the mirror items: write the value to the custom properties."""
    if _state["syncing"]:
        return
    flat = _flat_from_wm()
    if not stack.is_layered(flat):
        return
    if stack.linked_reason(flat):          # linked data: refuse the edit, the next sync restores the old value
        _state["sig"] = None
        return
    try:
        L = stack.layer(flat, self.stack_index)
    except stack.StackError:
        return
    L.set(name=self.name, visible=int(self.visible), locked=int(self.locked), reference=int(self.reference),
          opacity=float(self.opacity), blend=int(self.blend))
    _state["sig"] = stack.signature(flat)
    schedule_flatten()


def _index_update(self, ctx):
    if _state["syncing"]:
        return
    flat = _flat_from_wm()
    if not stack.is_layered(flat):
        return
    n = len(self.bfa_pl_items)
    if stack.linked_reason(flat):
        return
    if 0 <= self.bfa_pl_index < n:
        stack.set_active(flat, self.bfa_pl_items[self.bfa_pl_index].stack_index)
        _state["sig"] = stack.signature(flat)
        if self.bfa_pl_paint:
            _show_active_layer(flat)


class BFAPL_Item(PropertyGroup):
    stack_index: IntProperty()
    name: StringProperty(update=_item_write)
    visible: BoolProperty(default=True, update=_item_write)
    locked: BoolProperty(update=_item_write)
    reference: BoolProperty(update=_item_write, description="Seen in the editor, left out of the flat result")
    opacity: FloatProperty(min=0.0, max=1.0, default=1.0, subtype='FACTOR', update=_item_write)
    blend: EnumProperty(items=stack.BLEND_ITEMS, default=str(stack.MIX), update=_item_write)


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
    if _state["flat"] != flat.name:
        _state["cache"] = {}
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
            if L.index == act:
                pos = len(wm.bfa_pl_items) - 1
        wm.bfa_pl_index = pos
    finally:
        _state["syncing"] = False
    _state.update(sig=sig, flat=flat.name)
    redraw()
    return True


def schedule_flatten(delay=0.15):
    _state["pending_flatten"] = time.time() + delay


def flatten_now(flat):
    stack.flatten(flat, cache=_state["cache"] if _state["flat"] == flat.name else None)
    redraw()


# ---------------------------------------------------------------------------------------------
# Paint Active Layer workaround (no C++ stroke redirect)
# ---------------------------------------------------------------------------------------------

def _show_active_layer(flat):
    L = stack.active_layer(flat)
    for _, area, space in image_spaces():
        if space.image in (flat,) or stack.owner_of(space.image) == flat:
            space.image = L.image
    _state["paint_sum"] = None


def paint_tick(flat):
    """Called from the timer while painting: if the active layer's pixels changed, re-flatten."""
    L = stack.active_layer(flat)
    if L is None or L.image is None:
        return False
    px = stack.get_pixels(L.image)
    import zlib
    s = zlib.adler32(px)
    if s == _state["paint_sum"]:
        return False
    _state["paint_sum"] = s
    cache = _state["cache"]
    cache[L.image.name] = px
    stack.flatten(flat, cache=cache)
    redraw()
    return True


def _tick():
    try:
        now = time.time()
        sync()
        wm = bpy.context.window_manager
        if _state["pending_flatten"] and now >= _state["pending_flatten"]:
            _state["pending_flatten"] = 0.0
            flat = _flat_from_wm()
            if stack.is_layered(flat):
                _state["cache"] = {}
                flatten_now(flat)
        if wm.bfa_pl_paint:
            flat = bpy.data.images.get(wm.bfa_pl_paint)
            if stack.is_layered(flat):
                paint_tick(flat)
    except Exception as e:     # a timer must never raise
        print("bfa_paint_layers_spike timer:", e)
    return 0.4


# ---------------------------------------------------------------------------------------------
# Operators
# ---------------------------------------------------------------------------------------------

def poll_flat(cls, context):
    """Shared poll: a layered (or plain, for Make Layered) image, and never linked data."""
    flat = find_flat(context)
    if flat is None:
        return False
    r = stack.linked_reason(flat)
    if r:
        cls.poll_message_set(r)
        return False
    return True


class _Base:
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return poll_flat(cls, context)

    def finish(self, context, flat, flatten=True):
        if flatten:
            _state["cache"] = {}
            flatten_now(flat)
        _state["sig"] = None
        sync(context, force=True)
        return {'FINISHED'}

    def run(self, context, fn, flatten=True):
        flat = find_flat(context)
        try:
            fn(flat)
        except stack.StackError as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}
        return self.finish(context, flat, flatten)


class BFAPL_OT_make_layered(Operator):
    bl_idname = "bfa_pl.make_layered"
    bl_label = "Make Layered"
    bl_description = "Turn this image into a layered image. The current pixels become the Background layer"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        s = getattr(context, "space_data", None)
        if not (s and s.type == 'IMAGE_EDITOR' and s.image and s.image.size[0] and not stack.is_layered(s.image)):
            return False
        if s.image.library is not None:
            cls.poll_message_set("image is linked from a library file, make it local first")
            return False
        return True

    def execute(self, context):
        img = context.space_data.image
        stack.make_layered(img)
        _state["sig"] = None
        sync(context, force=True)
        return {'FINISHED'}


class BFAPL_OT_make_plain(_Base, Operator):
    bl_idname = "bfa_pl.make_plain"
    bl_label = "Make Plain"
    bl_description = "Flatten the stack into the image and delete the layer images"

    def execute(self, context):
        flat = find_flat(context)
        wm = context.window_manager
        if wm.bfa_pl_paint:
            bpy.ops.bfa_pl.paint_toggle()
        for _, _, s in image_spaces():
            if stack.owner_of(s.image) == flat:
                s.image = flat
        stack.make_plain(flat)
        _state["sig"] = None
        sync(context, force=True)
        return {'FINISHED'}


class BFAPL_OT_new(_Base, Operator):
    bl_idname = "bfa_pl.new"
    bl_label = "New Layer"
    bl_description = "Add an empty transparent layer above the active one"

    def execute(self, context):
        return self.run(context, lambda f: stack.add_layer(f), flatten=False)


class BFAPL_OT_duplicate(_Base, Operator):
    bl_idname = "bfa_pl.duplicate"
    bl_label = "Duplicate Layer"
    bl_description = "Copy the active layer, with its pixels, above it"

    def execute(self, context):
        return self.run(context, lambda f: stack.duplicate_layer(f, stack.active_index(f)))


class BFAPL_OT_delete(_Base, Operator):
    bl_idname = "bfa_pl.delete"
    bl_label = "Delete Layer"
    bl_description = "Delete the active layer and its image"

    def execute(self, context):
        return self.run(context, lambda f: stack.remove_layer(f, stack.active_index(f)))


class BFAPL_OT_move(_Base, Operator):
    bl_idname = "bfa_pl.move"
    bl_label = "Move Layer"
    bl_description = "Move the active layer up or down in the stack"
    direction: EnumProperty(items=[('UP', "Up", ""), ('DOWN', "Down", "")])

    def execute(self, context):
        d = 1 if self.direction == 'UP' else -1
        return self.run(context, lambda f: stack.move_layer(f, stack.active_index(f), d))


class BFAPL_OT_merge_down(_Base, Operator):
    bl_idname = "bfa_pl.merge_down"
    bl_label = "Merge Down"
    bl_description = "Blend the active layer into the one below it"

    def execute(self, context):
        return self.run(context, lambda f: stack.merge_down(f, stack.active_index(f)))


class BFAPL_OT_flatten(_Base, Operator):
    bl_idname = "bfa_pl.flatten"
    bl_label = "Flatten"
    bl_description = "Composite all visible layers into the flat image. The layers stay"

    def execute(self, context):
        return self.run(context, lambda f: None)


class BFAPL_OT_add_image(_Base, Operator):
    bl_idname = "bfa_pl.add_image"
    bl_label = "Add Image as Layer"
    bl_description = "Add a picture file as a new layer. It is resampled to the canvas size if it differs"
    filepath: StringProperty(subtype='FILE_PATH')
    filter_image: BoolProperty(default=True, options={'HIDDEN'})
    filter_folder: BoolProperty(default=True, options={'HIDDEN'})
    fit: EnumProperty(name="Resample", items=[('FIT', "Fit", "Keep the aspect ratio, centred, transparent bars"),
                                              ('FILL', "Stretch", "Stretch to the canvas")], default='FIT')

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        return self.run(context, lambda f: stack.add_image_file(f, self.filepath, self.fit))


class BFAPL_OT_paste(_Base, Operator):
    bl_idname = "bfa_pl.paste"
    bl_label = "Paste as Layer"
    bl_description = "Paste the picture on the clipboard as a new layer"

    def execute(self, context):
        flat = find_flat(context)
        space = context.space_data
        before = set(bpy.data.images.keys())
        shown = space.image
        try:
            r = bpy.ops.image.clipboard_paste()
        except RuntimeError as e:
            self.report({'WARNING'}, "Nothing to paste: %s" % str(e).strip().splitlines()[-1])
            return {'CANCELLED'}
        if 'FINISHED' not in r:
            return {'CANCELLED'}
        new = [bpy.data.images[n] for n in bpy.data.images.keys() if n not in before]
        space.image = shown                 # the operator switched the editor to the new image
        if not new:
            return {'CANCELLED'}
        return self.run(context, lambda f: stack.layer_from_image(f, new[0], "Pasted", remove_src=True))


class BFAPL_OT_paint_toggle(Operator):
    bl_idname = "bfa_pl.paint_toggle"
    bl_label = "Paint Active Layer"
    bl_description = ("Show the active layer's image in the editor and paint on it. The other layers are not "
                      "visible while painting. The flat image is updated about twice a second")
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return poll_flat(cls, context)

    def execute(self, context):
        wm = context.window_manager
        flat = find_flat(context)
        if wm.bfa_pl_paint:                  # stop
            name = wm.bfa_pl_paint
            wm.bfa_pl_paint = ""
            f = bpy.data.images.get(name)
            if stack.is_layered(f):
                flatten_now(f)
                for _, _, s in image_spaces():
                    if stack.owner_of(s.image) == f:
                        s.image = f
            return {'FINISHED'}
        L = stack.active_layer(flat)
        if L.locked or L.reference:
            self.report({'ERROR'}, "Active layer is locked or a reference layer")
            return {'CANCELLED'}
        wm.bfa_pl_paint = flat.name
        _show_active_layer(flat)
        for _, _, s in image_spaces():
            if s.image == L.image:
                try:
                    s.ui_mode = 'PAINT'
                except Exception:
                    pass
        return {'FINISHED'}


class BFAPL_OT_export_ora(_Base, Operator):
    bl_idname = "bfa_pl.export_ora"
    bl_label = "Export OpenRaster"
    bl_description = "Save the stack as an OpenRaster (.ora) file for Krita, GIMP and MyPaint"
    filepath: StringProperty(subtype='FILE_PATH')
    filter_glob: StringProperty(default="*.ora", options={'HIDDEN'})

    def invoke(self, context, event):
        flat = find_flat(context)
        self.filepath = flat.name + ".ora"
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        try:
            ora.export_ora(find_flat(context), bpy.path.ensure_ext(self.filepath, ".ora"))
        except stack.StackError as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}
        return {'FINISHED'}


class BFAPL_OT_import_ora(Operator):
    bl_idname = "bfa_pl.import_ora"
    bl_label = "Import OpenRaster"
    bl_description = "Open an OpenRaster (.ora) file as a new layered image"
    bl_options = {'REGISTER', 'UNDO'}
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


classes = (BFAPL_Item, BFAPL_OT_make_layered, BFAPL_OT_make_plain, BFAPL_OT_new, BFAPL_OT_duplicate,
           BFAPL_OT_delete, BFAPL_OT_move, BFAPL_OT_merge_down, BFAPL_OT_flatten, BFAPL_OT_add_image,
           BFAPL_OT_paste, BFAPL_OT_paint_toggle, BFAPL_OT_export_ora, BFAPL_OT_import_ora)


# ---------------------------------------------------------------------------------------------
# Handlers
# ---------------------------------------------------------------------------------------------

@bpy.app.handlers.persistent
def _save_pre(_dummy):
    """Rule found in test_datamodel: unpacked generated images lose painted pixels on save."""
    for img in bpy.data.images:
        if stack.is_layered(img):
            stack.pack_all(img)


@bpy.app.handlers.persistent
def _load_post(_dummy):
    _state.update(sig=None, flat="", cache={}, paint_sum=None, pending_flatten=0.0)
    try:
        bpy.context.window_manager.bfa_pl_paint = ""
    except Exception:
        pass


@bpy.app.handlers.persistent
def _undo_post(_dummy, *_a):
    _state["sig"] = None      # the timer rebuilds the mirror within 0.4 s
    _state["cache"] = {}


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.WindowManager.bfa_pl_items = CollectionProperty(type=BFAPL_Item)
    bpy.types.WindowManager.bfa_pl_index = IntProperty(update=_index_update)
    bpy.types.WindowManager.bfa_pl_paint = StringProperty(description="Name of the flat image being painted layer-wise")
    bpy.app.handlers.save_pre.append(_save_pre)
    bpy.app.handlers.load_post.append(_load_post)
    bpy.app.handlers.undo_post.append(_undo_post)
    bpy.app.handlers.redo_post.append(_undo_post)
    if not bpy.app.timers.is_registered(_tick):
        bpy.app.timers.register(_tick, first_interval=0.5, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    for lst, f in ((bpy.app.handlers.save_pre, _save_pre), (bpy.app.handlers.load_post, _load_post),
                   (bpy.app.handlers.undo_post, _undo_post), (bpy.app.handlers.redo_post, _undo_post)):
        if f in lst:
            lst.remove(f)
    del bpy.types.WindowManager.bfa_pl_items
    del bpy.types.WindowManager.bfa_pl_index
    del bpy.types.WindowManager.bfa_pl_paint
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
