# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Helpers and file-dialog operators of the Layers add-on.

The layer operations (new, group, delete, duplicate, merge down, move, move to, add image as layer, make layered,
flatten to image) are the NATIVE operators image.bfa_* (image_bfa_layer_ops.cc), each one undo step with exact
pixel restore. Every per-layer setting (name, visible, locked, reference, blend mode, opacity, depth, expanded, the
active layer) is a property of ``image.bfa_layers.layers[i]`` (rna_image_bfa_layers.inc): the panel and the layer tree
edit them directly, so one edit is one normal property undo step and there is nothing to mirror, queue or commit.
This module blends no pixels and keeps no state about the stack.

Left here: finding the layered image the UI shows, and the dialogs that read or write files (add an image file as a
layer, OpenRaster export and import; the format work is in ora.py).
"""
import bpy
from bpy.props import BoolProperty, EnumProperty, StringProperty
from bpy.types import FileHandler, Operator, OperatorFileListElement
from bpy.props import CollectionProperty

from . import stack, ora

_last = {"flat": ""}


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
            _last["flat"] = img.name
            return img
        own = stack.owner_of(img)
        if own is not None:
            _last["flat"] = own.name
            return own
    return bpy.data.images.get(_last["flat"])


def redraw():
    for _, area, _ in image_spaces():
        area.tag_redraw()


_BLEND_ENUM = {0: 'MIX', 1: 'ADD', 2: 'SUBTRACT', 3: 'MULTIPLY', 4: 'LIGHTEN', 5: 'DARKEN',
               8: 'OVERLAY', 9: 'HARD_LIGHT', 13: 'SCREEN', 18: 'DIFFERENCE', 19: 'EXCLUSION'}


def _add_ora_entries(shown, temp):
    """Add the layers and groups of the imported stack `temp` on top of `shown`, keeping the groups.
    Walks the tree top-down (a group exists before its children) and bottom-first inside each group, with
    native operators only. Layer references (BfaPaintLayer) stay valid while other layers are added, so
    they are what remembers where the previous sibling is."""
    entries = list(stack.layers(temp))
    n = len(entries)
    # Children of every group (storage index), and the top level, each bottom first.
    children = {None: []}
    open_groups = []                      # (level, storage index), walking from the top down
    for i in range(n - 1, -1, -1):
        L = entries[i]
        while open_groups and open_groups[-1][0] >= L.level:
            open_groups.pop()
        parent = open_groups[-1][1] if open_groups else None
        children.setdefault(parent, []).insert(0, i)
        if L.is_group:
            children.setdefault(i, [])
            open_groups.append((L.level, i))
    layers = shown.bfa_layers.layers
    top_anchor = [layers[len(layers) - 1]]           # top entry of the shown stack at the start

    def place(parent_ref, prev_ref):
        """(above_index, sibling) for the next entry of a block."""
        if prev_ref is not None:
            return prev_ref.index, True
        if parent_ref is not None:
            return parent_ref.index, False          # the first child goes inside the group
        return top_anchor[0].index, True

    def walk(idxs, parent_ref):
        prev = None
        for i in idxs:
            L = entries[i]
            above, sibling = place(parent_ref, prev)
            if L.is_group:
                bpy.ops.image.bfa_layer_group_new(image=shown.name, name=L.name, above_index=above, sibling=sibling)
            else:
                if L.image is None:
                    continue
                bpy.ops.image.bfa_layer_new_from_image(
                    image=shown.name, source=L.image.name, name=L.name, above_index=above, sibling=sibling)
            ref = shown.bfa_layers.active
            ref.opacity, ref.visible, ref.locked, ref.reference = L.opacity, bool(L.visible), bool(L.locked), bool(L.reference)
            if not L.is_group:
                ref.blend_mode = _BLEND_ENUM.get(int(L.blend), 'MIX')
            else:
                ref.expanded = bool(L.expanded)
                walk(children.get(i, []), ref)
            prev = ref
        return prev

    last = walk(children[None], None)
    if last is not None:
        shown.bfa_layers.active_index = last.index


class BFAPL_OT_add_image(Operator):
    bl_idname = "bfa_pl.add_image"
    bl_label = "Add Image as Layer"
    bl_description = "Add a picture file as a new layer. It keeps its own size and aspect (centred, scaled down to fit when larger than the canvas; painting on it needs Apply Transform) and is converted to the colour depth of the image"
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
        try:
            r = bpy.ops.image.bfa_layer_new_from_image(image=flat.name, filepath=self.filepath)
        except RuntimeError as e:
            # The native operator already says why in plain words; the report keeps that text.
            self.report({'ERROR'}, str(e).strip().splitlines()[-1])
            return {'CANCELLED'}
        return {'FINISHED'} if 'FINISHED' in r else {'CANCELLED'}


class BFAPL_OT_export_ora(Operator):
    bl_idname = "bfa_pl.export_ora"
    bl_label = "Export OpenRaster"
    bl_description = "Save the stack as an OpenRaster (.ora) file for Krita, GIMP and MyPaint. Groups become nested stacks"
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
        for w in ora.warnings:
            self.report({'WARNING'}, w)
        context.space_data.image = flat
        return {'FINISHED'}


class BFAPL_OT_open_ora(Operator):
    """Dropped .ora files: open as a layered image, or append their layers to the shown layered image."""
    bl_idname = "bfa_pl.open_ora"
    bl_label = "Open OpenRaster"
    bl_description = ("Open an OpenRaster (.ora) file as a layered image, or add its layers to the layered image "
                      "shown in the editor")
    bl_options = {'REGISTER', 'UNDO'}      # the new images go away with one undo; redo of the import is not covered
    directory: StringProperty(subtype='FILE_PATH', options={'SKIP_SAVE', 'HIDDEN'})
    files: CollectionProperty(type=OperatorFileListElement, options={'SKIP_SAVE', 'HIDDEN'})
    as_layers: BoolProperty(default=False, options={'SKIP_SAVE', 'HIDDEN'})

    @classmethod
    def poll(cls, context):
        return context.area and context.area.type == 'IMAGE_EDITOR'

    def invoke(self, context, event):
        img = getattr(context.space_data, "image", None)
        if img is None or self.as_layers or not stack.is_layered(img):
            return self.execute(context)
        directory, names = self.directory, [f.name for f in self.files]

        def draw_menu(menu, _context):
            menu.layout.operator_context = 'EXEC_DEFAULT'
            for text, icon, as_layers in (("Open as Layered Image", 'RENDERLAYERS', False), ("Add as Layers", 'ADD', True)):
                op = menu.layout.operator(BFAPL_OT_open_ora.bl_idname, text=text, icon=icon)
                op.directory, op.as_layers = directory, as_layers
                for n in names:
                    op.files.add().name = n
        context.window_manager.popup_menu(draw_menu, title="Drop OpenRaster")
        return {'FINISHED'}

    def execute(self, context):
        import os
        space = context.space_data
        shown = getattr(space, "image", None)
        for f in self.files:
            path = os.path.join(self.directory, f.name)
            try:
                flat = ora.import_ora(path)
            except Exception as e:
                self.report({'ERROR'}, "%s: %s" % (f.name, e))
                return {'CANCELLED'}
            for w in ora.warnings:
                self.report({'WARNING'}, w)
            if not (self.as_layers and shown is not None and stack.is_layered(shown)):
                space.image = flat
                continue
            # Add as Layers: the layers and groups of the file are added on top of the shown image, resampled to
            # its size and converted to its colour depth, as ONE undo step (the native layer operators are
            # grouped by image.bfa_undo_group_begin/end, which push a single step at the end).
            try:
                bpy.ops.image.bfa_undo_group_begin()
                try:
                    _add_ora_entries(shown, flat)
                finally:
                    bpy.ops.image.bfa_undo_group_end(name="Add OpenRaster Layers")
            except RuntimeError as e:
                self.report({'ERROR'}, "%s: %s" % (f.name, str(e).strip().splitlines()[-1]))
                return {'CANCELLED'}
            finally:
                imgs = [L.image for L in stack.layers(flat) if L.image is not None]
                del flat["bfa_paint"]
                bpy.data.images.remove(flat)
                for im in imgs:
                    if im.users == 0:
                        bpy.data.images.remove(im)
        return {'FINISHED'}


class BFAPL_OT_open_image(Operator):
    """Image > Open when the layers add-on is on: image files as the built-in Open does, and OpenRaster (.ora) files,
    which open as a layered image."""
    bl_idname = "bfa_pl.open_image"
    bl_label = "Open"
    bl_description = ("Open an image from a file. An OpenRaster (.ora) file opens as a layered image, with its "
                      "layers and groups")
    bl_options = {'REGISTER'}
    directory: StringProperty(subtype='DIR_PATH', options={'SKIP_SAVE', 'HIDDEN'})
    files: CollectionProperty(type=OperatorFileListElement, options={'SKIP_SAVE', 'HIDDEN'})
    filepath: StringProperty(subtype='FILE_PATH', options={'SKIP_SAVE', 'HIDDEN'})
    filter_image: BoolProperty(default=True, options={'HIDDEN'})
    filter_movie: BoolProperty(default=True, options={'HIDDEN'})
    filter_folder: BoolProperty(default=True, options={'HIDDEN'})
    filter_glob: StringProperty(default="*.ora", options={'HIDDEN'})     # lists .ora next to the image files

    @classmethod
    def poll(cls, context):
        s = getattr(context, "space_data", None)
        return s is not None and s.type == 'IMAGE_EDITOR'

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        import os
        names = [f.name for f in self.files] or ([os.path.basename(self.filepath)] if self.filepath else [])
        directory = self.directory or os.path.dirname(self.filepath)
        if not names:
            return {'CANCELLED'}
        for n in names:
            path = os.path.join(directory, n)
            if n.lower().endswith(".ora"):
                try:
                    flat = ora.import_ora(path)
                except Exception as e:
                    self.report({'ERROR'}, "%s: %s" % (n, e))
                    return {'CANCELLED'}
                for w in ora.warnings:
                    self.report({'WARNING'}, w)
                context.space_data.image = flat
            else:
                r = bpy.ops.image.open(filepath=path, directory=directory, files=[{"name": n}])
                if 'FINISHED' not in r:
                    return {'CANCELLED'}
        return {'FINISHED'}


class BFAPL_OT_layer_move_extreme(Operator):
    bl_idname = "bfa_pl.layer_move_extreme"
    bl_label = "Move Layer to Top or Bottom"
    bl_description = "Move the active layer or group above or below all the others"
    bl_options = set()          # the native move-to operator pushes the undo step

    where: EnumProperty(items=(('TOP', "Top", ""), ('BOTTOM', "Bottom", "")), options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        f = find_flat(context)
        return f is not None and stack.is_layered(f) and bpy.ops.image.bfa_layer_move_to.poll()

    def execute(self, context):
        flat = find_flat(context)
        layers = flat.bfa_layers.layers
        idx = flat.bfa_layers.active_index
        roots = [L.index for L in layers if L.level == 0]
        if not roots:
            return {'CANCELLED'}
        target = roots[-1] if self.where == 'TOP' else roots[0]
        if idx == target:
            return {'CANCELLED'}
        try:
            bpy.ops.image.bfa_layer_move_to(image=flat.name, index=idx, target=target,
                                            location='ABOVE' if self.where == 'TOP' else 'BELOW')
        except RuntimeError as e:
            self.report({'ERROR'}, str(e).strip().splitlines()[-1])
            return {'CANCELLED'}
        return {'FINISHED'}


class BFAPL_FH_ora_drop(FileHandler):
    bl_idname = "BFAPL_FH_ora_drop"
    bl_label = "Open OpenRaster"
    bl_import_operator = "bfa_pl.open_ora"
    bl_file_extensions = ".ora"

    @classmethod
    def poll_drop(cls, context):
        return (context.area is not None and context.area.type == 'IMAGE_EDITOR' and
                context.region is not None and context.region.type == 'WINDOW')


classes = (BFAPL_OT_add_image, BFAPL_OT_export_ora, BFAPL_OT_import_ora, BFAPL_OT_open_ora, BFAPL_OT_open_image,
           BFAPL_OT_layer_move_extreme, BFAPL_FH_ora_drop)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
