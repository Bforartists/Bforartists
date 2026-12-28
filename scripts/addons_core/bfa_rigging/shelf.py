# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""The armature assets as an asset library.

The add-on's folder (it holds parts.blend) is registered as an asset library in the preferences. An armature asset
carries the tag PART_TAG, and that tag is listed in VIEW3D_AST_object.hidden_tags (a hook in space_view3d.py): dropped
from the Object Mode shelf an armature asset would come in as a plain object.
"""

import os

import bpy

PART_TAG = "bfa_rig_part"
ADDON_DIR = os.path.dirname(os.path.abspath(__file__))
LIB_NAME = "Rig Kit Assets"
# unregister leaves the library entry in the preferences: an entry that is removed and added again in one session (same
# or new name) leaves the asset shelf empty ("No assets found"), a kept one works
KEEP_LIBRARY = True


def is_part(asset):
    return any(t.name == PART_TAG for t in asset.metadata.tags)


def register_library():
    """Registers the add-on folder as an asset library, or points the entry of an earlier install at it."""
    def norm(path):
        return os.path.normcase(os.path.abspath(path))

    libs = bpy.context.preferences.filepaths.asset_libraries
    if any(norm(lib.path) == norm(ADDON_DIR) for lib in libs):          # also when the artist renamed the entry
        return
    for lib in libs:
        # the entry is saved in the preferences: after an upgrade or a second install it still names the old folder.
        # An artist's own library that happens to have this name is in a folder of another name: it is left alone
        if lib.name == LIB_NAME and os.path.basename(norm(lib.path)) == os.path.basename(norm(ADDON_DIR)):
            lib.path = ADDON_DIR
            return
    libs.new(name=LIB_NAME, directory=ADDON_DIR)


def unregister_library():
    libs = bpy.context.preferences.filepaths.asset_libraries
    for i, lib in enumerate(libs):
        if lib.name == LIB_NAME:
            bpy.ops.preferences.asset_library_remove(index=i)
            break


def register():
    obj_shelf = getattr(bpy.types, "VIEW3D_AST_object", None)
    if obj_shelf is not None and hasattr(obj_shelf, "hidden_tags"):
        obj_shelf.hidden_tags.add(PART_TAG)
    elif bpy.app.debug_python:          # without the hook the assets are also offered in the Object Mode shelf
        print("BFA_RIG: VIEW3D_AST_object.hidden_tags is missing in this build")
    try:
        register_library()
    except Exception as ex:          # the add-on must still turn on where the preferences cannot be changed
        if bpy.app.debug_python:
            print("BFA_RIG: library not registered:", ex)


def unregister():
    if not KEEP_LIBRARY:
        try:
            unregister_library()
        except Exception as ex:          # turning the add-on off must not fail over a preferences entry
            if bpy.app.debug_python:
                print("BFA_RIG: library not removed:", ex)
    obj_shelf = getattr(bpy.types, "VIEW3D_AST_object", None)
    if obj_shelf is not None and hasattr(obj_shelf, "hidden_tags"):
        obj_shelf.hidden_tags.discard(PART_TAG)
