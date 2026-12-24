# SPDX-License-Identifier: GPL-2.0-or-later
"""The armature asset shelf of the rig kit (#7382: it lives in Armature Edit Mode).

Why Armature Edit Mode and nothing else: the 3D View's asset shelf region shows ONE shelf, the first type whose poll succeeds (asset_shelf.cc, update_active_shelf). Rounds 1 to 4
of #7178 put our shelf in Object and Pose Mode and had to switch the built-in shelves off at run time (a "kit switch"); the maintainer found that undiscoverable. Now the shelf
answers only in Armature Edit Mode, where no built-in shelf exists, so it needs no switch and no wrap: the object and pose shelves are untouched. 'DEFAULT_VISIBLE' makes the
shelf region show the first time the shelf comes up. The one thing the old wrap did that is still needed, keeping an armature asset out of the Object Mode shelf (it would drop in
as a plain object), is a marked hook in space_view3d.py (VIEW3D_AST_object.hidden_tags), filled below.
"""
import bpy
import os

PART_TAG = "bfa_rig_part"
ADDON_DIR = os.path.dirname(os.path.abspath(__file__))
LIB_NAME = "Rig Kit Assets"
KEEP_LIBRARY = True       # unregister leaves the library entry in the session: a removed and re-added entry (same or new name) left the shelf empty ("No assets found"), a kept one works (live, FINDINGS)


def is_part(asset):
    return any(t.name == PART_TAG for t in asset.metadata.tags)


class VIEW3D_AST_bfa_rig_parts(bpy.types.AssetShelf):
    bl_space_type = 'VIEW_3D'
    bl_options = {'DEFAULT_VISIBLE'}
    bl_activate_operator = "BFA_RIG_OT_drop_part"
    bl_drag_operator = "BFA_RIG_OT_drop_part"
    bl_default_preview_size = 64

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_ARMATURE'

    @classmethod
    def asset_poll(cls, asset):
        return asset.id_type == 'OBJECT' and is_part(asset)

    @classmethod
    def draw_context_menu(cls, context, asset, layout):
        layout.operator("bfa_rig.drop_part", text="Place Armature Asset", icon='BONE_DATA')
        from . import partedit_ui          # BFA #7324: Edit Armature Asset on an asset of the shelf
        partedit_ui.asset_context_menu(layout, context, asset)


def register_library():
    """Registers the add-on folder (it holds parts.blend) as an asset library in the session preferences."""
    libs = bpy.context.preferences.filepaths.asset_libraries
    for l in libs:
        if l.name == "Rig Kit Parts" and os.path.normcase(os.path.abspath(l.path)) == os.path.normcase(ADDON_DIR):
            l.name = LIB_NAME          # BFA #7382: the entry an earlier version saved in the preferences is renamed in place, not doubled
    if LIB_NAME not in [l.name for l in libs]:
        libs.new(name=LIB_NAME, directory=ADDON_DIR)


def unregister_library():
    libs = bpy.context.preferences.filepaths.asset_libraries
    for i, l in enumerate(libs):
        if l.name == LIB_NAME:
            bpy.ops.preferences.asset_library_remove(index=i)
            break


class VIEW3D_PT_bfa_rig_kit(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Rig"
    bl_label = "Armature Assets"

    def draw(self, context):
        from . import drop
        layout = self.layout
        wm = context.window_manager
        layout.prop(wm, "bfa_rig_variant", text="Variant")
        layout.prop(wm, "bfa_rig_flip_root", text="Flip root end")
        layout.prop(wm, "bfa_rig_max_radius", text="Limb radius limit")
        socks = drop.find_sockets(context.scene, "limb_root,digit_root,leg_root,head_root")      # hip and neck sockets too
        layout.label(text="Sockets in the scene")
        if not socks:
            layout.label(text="None")
        for s in socks:
            layout.label(text="%s (%s)" % (s["label"], s["kind"]))
        layout.operator("bfa_rig.remove_last", icon='TRASH')


classes = (VIEW3D_AST_bfa_rig_parts, VIEW3D_PT_bfa_rig_kit)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    obj_shelf = getattr(bpy.types, "VIEW3D_AST_object", None)
    if obj_shelf is not None and hasattr(obj_shelf, "hidden_tags"):
        obj_shelf.hidden_tags.add(PART_TAG)          # the hook of space_view3d.py; a build without it simply has no such attribute (the asset would then drag in as an object)
    elif bpy.app.debug_python:
        print("BFA_RIG: VIEW3D_AST_object.hidden_tags is missing: an armature asset is also offered in the Object Mode shelf (the interface script hunk is not in this build)")
    try:
        register_library()
    except Exception as ex:           # no preferences in some contexts (headless factory runs)
        print("BFA_RIG: library not registered:", ex)


def unregister():
    if not KEEP_LIBRARY:
        try:
            unregister_library()
        except Exception as ex:
            print("BFA_RIG: library not removed:", ex)
    obj_shelf = getattr(bpy.types, "VIEW3D_AST_object", None)
    if obj_shelf is not None and hasattr(obj_shelf, "hidden_tags"):
        obj_shelf.hidden_tags.discard(PART_TAG)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
