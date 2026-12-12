# SPDX-FileCopyrightText: 2009-2023 Blender Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

import bpy
from bpy.types import (
    FileHandler,
    Operator,
    OperatorFileListElement,
)
from bpy.props import (
    BoolProperty,
    CollectionProperty,
    StringProperty,
)
from bpy.app.translations import pgettext_rpt as rpt_


class EditExternally(Operator):
    """Image Edit Externally\nEdit image in an external application""" # BFA
    bl_idname = "image.external_edit"
    bl_label = "Image Edit Externally"
    bl_options = {'REGISTER'}

    filepath: StringProperty(
        subtype='FILE_PATH',
    )

    @staticmethod
    def _editor_guess(context):
        import sys

        image_editor = context.preferences.filepaths.image_editor

        # use image editor in the preferences when available.
        if not image_editor:
            if sys.platform[:3] == "win":
                image_editor = ["start"]  # not tested!
            elif sys.platform == "darwin":
                image_editor = ["open"]
            else:
                image_editor = ["gimp"]
        else:
            if sys.platform == "darwin":
                # blender file selector treats .app as a folder
                # and will include a trailing backslash, so we strip it.
                image_editor.rstrip('\\')
                image_editor = ["open", "-a", image_editor]
            else:
                image_editor = [image_editor]

        return image_editor

    def execute(self, context):
        import os
        import subprocess

        filepath = self.filepath

        if not filepath:
            self.report({'ERROR'}, "Image path not set")
            return {'CANCELLED'}

        if not os.path.exists(filepath) or not os.path.isfile(filepath):
            self.report(
                {'ERROR'},
                rpt_("Image path {!r} not found, image may be packed or unsaved").format(filepath),
            )
            return {'CANCELLED'}

        cmd = self._editor_guess(context) + [filepath]

        try:
            subprocess.Popen(cmd)
        except Exception:
            import traceback
            traceback.print_exc()
            self.report(
                {'ERROR'},
                "Image editor could not be launched, ensure that "
                "the path in User Preferences > File Paths > Applications > Image Editor is valid, "
                "and Blender has rights to launch it",
            )

            return {'CANCELLED'}

        return {'FINISHED'}

    def invoke(self, context, _event):
        import os
        sd = context.space_data
        try:
            image = sd.image
        except AttributeError:
            self.report({'ERROR'}, "Context incorrect, image not found")
            return {'CANCELLED'}

        if image.packed_file:
            self.report({'ERROR'}, "Image is packed, unpack before editing")
            return {'CANCELLED'}

        if sd.type == 'IMAGE_EDITOR':
            filepath = image.filepath_from_user(image_user=sd.image_user)
        else:
            filepath = image.filepath

        filepath = bpy.path.abspath(filepath, library=image.library)

        self.filepath = os.path.normpath(filepath)
        self.execute(context)

        return {'FINISHED'}


class ProjectEdit(Operator):
    """Project Edit\nEdit a snapshot of the 3D Viewport in an external image editor""" # BFA
    bl_idname = "image.project_edit"
    bl_label = "Project Edit"
    bl_options = {'REGISTER'}

    _proj_hack = [""]

    def execute(self, context):
        import os

        for image in bpy.data.images:
            image.tag = True

        # opengl buffer may fail, we can't help this, but best report it.
        try:
            bpy.ops.paint.image_from_view()
        except RuntimeError as ex:
            self.report({'ERROR'}, str(ex))
            return {'CANCELLED'}

        image_new = None
        for image in bpy.data.images:
            if not image.tag:
                image_new = image
                break

        if not image_new:
            self.report({'ERROR'}, "Could not make new image")
            return {'CANCELLED'}

        if image_new.is_float:
            file_format, ext = "OPEN_EXR", "exr"
        else:
            file_format, ext = "PNG", "png"

        filepath = os.path.basename(bpy.data.filepath)
        filepath = os.path.splitext(filepath)[0]
        # fixes <memory> rubbish, needs checking
        # filepath = bpy.path.clean_name(filepath)

        if bpy.data.is_saved:
            filepath = "//" + filepath
        else:
            filepath = os.path.join(bpy.app.tempdir, "project_edit")

        obj = context.object

        if obj:
            filepath += "_" + bpy.path.clean_name(obj.name)

        filepath_final = filepath + "." + ext
        i = 0

        while os.path.exists(bpy.path.abspath(filepath_final)):
            filepath_final = filepath + "{:03d}.{:s}".format(i, ext)
            i += 1

        image_new.name = bpy.path.basename(filepath_final)
        ProjectEdit._proj_hack[0] = image_new.name

        image_new.filepath_raw = filepath_final  # TODO, filepath raw is crummy
        image_new.file_format = file_format
        image_new.save()

        filepath_final = bpy.path.abspath(filepath_final)

        try:
            bpy.ops.image.external_edit(filepath=filepath_final)
        except RuntimeError as ex:
            self.report({'ERROR'}, str(ex))

        return {'FINISHED'}


class ProjectApply(Operator):
    """Project Apply\nProject edited image back onto the object""" # BFA
    bl_idname = "image.project_apply"
    bl_label = "Project Apply"
    bl_options = {'REGISTER'}

    def execute(self, _context):
        image_name = ProjectEdit._proj_hack[0]  # TODO, deal with this nicer
        image = bpy.data.images.get((image_name, None))
        if image is None:
            self.report({'ERROR'}, rpt_("Could not find image '{:s}'").format(image_name))
            return {'CANCELLED'}

        image.reload()
        bpy.ops.paint.project_image(image=image_name)

        return {'FINISHED'}


bl_file_extensions_image_movie = (*bpy.path.extensions_image, *bpy.path.extensions_movie)


class IMAGE_OT_open_images(Operator):
    bl_idname = "image.open_images"
    bl_label = "Open Images"
    bl_options = {'REGISTER', 'UNDO'}

    directory: StringProperty(
        subtype='FILE_PATH',
        options={'SKIP_SAVE', 'HIDDEN'},
    )
    files: CollectionProperty(
        type=OperatorFileListElement,
        options={'SKIP_SAVE', 'HIDDEN'},
    )
    relative_path: BoolProperty(
        name="Relative Path",
        default=True,
    )
    use_sequence_detection: BoolProperty(
        name="Detect Sequence",
        default=True,
    )
    use_udim_detection: BoolProperty(
        name="Detect UDIM",
        default=True,
    )

    # BFA - paint layers: a dropped file becomes a layer of the shown image, see invoke() and execute().
    as_layer: BoolProperty(
        name="Add as Layer",
        description="Add the files as layers of the image shown in the editor (an image becomes layered)",
        default=False,
        options={'SKIP_SAVE', 'HIDDEN'},
    )
    # BFA - end

    @classmethod
    def poll(cls, context):
        return context.area and context.area.type == 'IMAGE_EDITOR'

    # BFA - paint layers: dropping image files on an Image Editor that shows an image asks "Add as Layer" or
    # "Open Image" (a plain image becomes a layered image when the first one is chosen). Sequences, UDIM
    # groups and movies are not offered as layers, they are always opened as images. Without this hunk a
    # dropped file always replaces the shown image.
    def _bfa_layer_files(self):
        """The dropped files that can become layers: single image files. Empty when any dropped file belongs
        to an image sequence or UDIM group (detected like execute() does) or is a movie."""
        import re
        regex_image = re.compile(
            "(" + "|".join([re.escape(ext) for ext in bl_file_extensions_image_movie]) + ")$",
            re.IGNORECASE,
        )
        regex_movie = re.compile(r"\.(avi|mov|mp4|mkv|mpg|mpeg|webm|m4v|flv|wmv|ogv|mxf)$", re.IGNORECASE)
        regex_sequence = re.compile("(\\d+)(\\.[\\w\\d]+)$")
        names = [f.name for f in self.files if regex_image.search(f.name)]
        if any(regex_movie.search(n) for n in names):
            return []
        if self.use_sequence_detection or self.use_udim_detection:
            groups = {}
            for n in names:
                m = regex_sequence.search(n)
                if m:
                    groups.setdefault((n[:len(n) - len(m.group(0))], m.group(2), len(m.group(1))), []).append(n)
            if any(len(g) > 1 for g in groups.values()):
                return []
        return names

    def _bfa_any_float(self):
        """True when one of the dropped files loads as a float picture (EXR, HDR, 16-bit)."""
        import os
        for name in self._bfa_layer_files():
            probe = None
            try:
                probe = bpy.data.images.load(os.path.join(self.directory, name), check_existing=False)
                if probe.is_float:
                    return True
            except RuntimeError:
                pass
            finally:
                if probe is not None:
                    bpy.data.images.remove(probe)
        return False

    def invoke(self, context, event):
        image = getattr(context.space_data, "image", None)
        if image is None or self.as_layer or not hasattr(image, "bfa_layers") or not self._bfa_layer_files():
            return self.execute(context)
        if image.library is not None or image.source in {'TILED', 'VIEWER', 'SEQUENCE', 'MOVIE'} or \
                image.type in {'RENDER_RESULT', 'COMPOSITING'}:
            self.as_layer = False       # this image cannot get layers: open the files as images
            return self.execute(context)

        directory, names, relative = self.directory, [f.name for f in self.files], self.relative_path
        # A float or 16-bit picture on an 8-bit image is converted with a loss (bright values, fine gradients):
        # the menu says so on its first entry. Scripts call execute() directly and are not asked.
        lossy = (not image.is_float) and self._bfa_any_float()
        add_text = "Add as 8-bit Layer" if lossy else "Add as Layer"

        def draw_menu(menu, _context):
            layout = menu.layout
            layout.operator_context = 'EXEC_DEFAULT'
            for text, icon, as_layer in ((add_text, 'RENDERLAYERS', True), ("Open Image", 'FILE_IMAGE', False)):
                op = layout.operator(IMAGE_OT_open_images.bl_idname, text=text, icon=icon)
                op.directory = directory
                op.relative_path = relative
                for name in names:
                    op.files.add().name = name
                op.as_layer = as_layer

        context.window_manager.popup_menu(draw_menu, title="Drop Image")
        return {'FINISHED'}
    # BFA - end

    def execute(self, context):
        if not self.directory or len(self.files) == 0:
            return {'CANCELLED'}
        # BFA - paint layers: add the files as layers of the shown image (converted to layered first when plain).
        # Everything is checked before anything is changed, and the whole drop is one undo step. Without this
        # hunk "Add as Layer" of the drop menu does nothing.
        image = getattr(context.space_data, "image", None)
        if self.as_layer and image is not None and hasattr(image, "bfa_layers"):
            return self._bfa_add_as_layers(context, image)
        # BFA - end
        # List of files that are not part of an image sequence or UDIM group.
        files = []
        # Groups of files that may be part of an image sequence or a UDIM group.
        sequences = []
        import re
        regex_extension = re.compile(
            "(" + "|".join([re.escape(ext) for ext in bl_file_extensions_image_movie]) + ")$",
            re.IGNORECASE,
        )
        regex_sequence = re.compile("(\\d+)(\\.[\\w\\d]+)$")
        for file in self.files:
            # Filter by extension
            if not regex_extension.search(file.name):
                continue
            match = regex_sequence.search(file.name)
            if not (match and (self.use_sequence_detection or self.use_udim_detection)):
                files.append(file.name)
                continue
            seq = {
                "prefix": file.name[:len(file.name) - len(match.group(0))],
                "ext": match.group(2),
                "frame_size": len(match.group(1)),
                "files": [file.name],
            }
            for test_seq in sequences:
                if (
                    (test_seq["prefix"] == seq["prefix"]) and
                    (test_seq["ext"] == seq["ext"]) and
                    (test_seq["frame_size"] == seq["frame_size"])
                ):
                    test_seq["files"].append(file.name)
                    seq = None
                    break
            if seq:
                sequences.append(seq)

        import os
        for file in files:
            filepath = os.path.join(self.directory, file)
            bpy.ops.image.open(filepath=filepath, relative_path=self.relative_path)
        for seq in sequences:
            seq["files"].sort()
            filepath = os.path.join(self.directory, seq["files"][0])
            files = [{"name": file} for file in seq["files"]]
            bpy.ops.image.open(
                filepath=filepath,
                directory=self.directory,
                files=files,
                use_sequence_detection=self.use_sequence_detection,
                use_udim_detecting=self.use_udim_detection,
                relative_path=self.relative_path,
            )
            is_tiled = context.edit_image.source == 'TILED'
            if len(files) > 1 and self.use_sequence_detection and not is_tiled:
                context.edit_image.name = "{:s}{:s}{:s}".format(seq["prefix"], ("#" * seq["frame_size"]), seq["ext"])

        return {'FINISHED'}


    # BFA - paint layers: the "Add as Layer" path of the drop, see execute().
    def _bfa_add_as_layers(self, context, image):
        import os
        names = self._bfa_layer_files()
        if not names:
            self.report({'ERROR'}, "Image sequences, UDIM images and movies cannot be added as layers")
            return {'CANCELLED'}
        if image.library is not None or image.source in {'TILED', 'VIEWER', 'SEQUENCE', 'MOVIE'} or \
                image.type in {'RENDER_RESULT', 'COMPOSITING'}:
            self.report({'ERROR'}, "This image cannot get layers")
            return {'CANCELLED'}
        paths = [os.path.join(self.directory, n) for n in names]
        # Check every file first, so nothing is half done.
        for path in paths:
            if not os.path.isfile(path):
                self.report({'ERROR'}, "File not found: " + os.path.basename(path))
                return {'CANCELLED'}
            probe = None
            try:
                probe = bpy.data.images.load(path, check_existing=False)
                if probe.source != 'FILE' or probe.size[0] == 0 or probe.size[1] == 0:
                    raise RuntimeError("it has no pixels")
            except RuntimeError as ex:
                self.report({'ERROR'}, "%s cannot be added as a layer: %s" % (os.path.basename(path), str(ex).strip()))
                return {'CANCELLED'}
            finally:
                if probe is not None:
                    bpy.data.images.remove(probe)
        bpy.ops.image.bfa_undo_group_begin()
        failed = None
        try:
            if not image.bfa_layers.is_layered:
                bpy.ops.image.bfa_make_layered(image=image.name)
            for path in paths:
                bpy.ops.image.bfa_layer_new_from_image(image=image.name, filepath=path)
        except RuntimeError as ex:
            failed = str(ex).strip().splitlines()[-1]
        finally:
            pushed = bpy.ops.image.bfa_undo_group_end(name="Add Image as Layer")
        if failed is not None:
            # Never half done: go back to the state before the drop (the conversion to layered included).
            if 'FINISHED' in pushed:
                try:
                    bpy.ops.ed.undo()
                except RuntimeError:
                    pass
            self.report({'ERROR'}, "%s Nothing was changed. Use Open Image to open the file as an image instead." % failed)
            return {'CANCELLED'}
        return {'FINISHED'}
    # BFA - end


class IMAGE_FH_drop_handler(FileHandler):
    bl_idname = "IMAGE_FH_drop_handler"
    bl_label = "Open images"
    bl_import_operator = "image.open_images"
    bl_file_extensions = ";".join(bl_file_extensions_image_movie)

    @classmethod
    def poll_drop(cls, context):
        return (
            (context.area is not None) and
            (context.area.type == 'IMAGE_EDITOR') and
            (context.region is not None) and
            (context.region.type == 'WINDOW')
        )


# BFA - paint layers: W / E / R pick Move / Rotate / Scale for the active layer of a LAYERED image in View and Paint mode.
# An operator of its own with a poll, so on a plain image, in UV editing, mask editing and with a paint curve brush the key
# is not used by this (the poll fails and the key goes on). Lost: no tool keys for layers.
class IMAGE_OT_bfa_layer_tool_set(Operator):
    """Select the Move, Rotate or Scale tool for the active layer"""
    bl_idname = "image.bfa_layer_tool_set"
    bl_label = "Select Layer Tool"
    bl_options = {'INTERNAL'}

    name: StringProperty(name="Name", default="")

    @classmethod
    def poll(cls, context):
        sima = context.space_data
        if sima is None or sima.type != 'IMAGE_EDITOR' or sima.mode not in {'VIEW', 'PAINT'}:
            return False
        layers = getattr(sima.image, "bfa_layers", None)
        if layers is None or not layers.is_layered:
            return False
        if sima.mode == 'PAINT':
            brush = context.tool_settings.image_paint.brush
            if brush is not None and brush.stroke_method == 'CURVE':
                return False
        return True

    def execute(self, context):
        return bpy.ops.wm.tool_set_by_id(name=self.name)
# BFA - end


classes = (
    IMAGE_OT_bfa_layer_tool_set,
    EditExternally,
    ProjectApply,
    IMAGE_OT_open_images,
    IMAGE_FH_drop_handler,
    ProjectEdit,
)
