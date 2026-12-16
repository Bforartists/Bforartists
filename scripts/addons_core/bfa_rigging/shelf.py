# SPDX-License-Identifier: GPL-2.0-or-later
"""The asset shelf of the rig kit, the kit switch, and the prototype wrap that makes our shelf the visible one.

Why this file exists (round 3 of #7178): the 3D View already has an asset shelf in Object Mode (VIEW3D_AST_object). The shelf region
shows ONE shelf, the first type whose poll succeeds, and it keeps it while its poll holds (asset_shelf.cc, update_active_shelf).
Rounds 1 and 2 never got their shelf on screen: the maintainer dragged the part out of the object shelf and it landed in the
scene as a plain armature object. The wrap below is a PROTOTYPE MEASURE: with the kit switch on, the built-in object and pose
library shelves answer "not available". The real fix is native (see NATIVE_NEEDS, entry 1).
"""
import bpy
import os
from bpy.props import BoolProperty

PART_TAG = "bfa_rig_part"
ADDON_DIR = os.path.dirname(os.path.abspath(__file__))
LIB_NAME = "Rig Kit Parts"
KEEP_LIBRARY = True       # unregister leaves the library entry in the session: a removed and re-added entry (same or new name) left the shelf empty ("No assets found"), a kept one works (live, FINDINGS)

_saved = {}          # class name -> the original poll / asset_poll descriptor (restored at unregister)


def kit_on(context):
    wm = getattr(context, "window_manager", None)
    return bool(wm is not None and getattr(wm, "bfa_rig_kit", False))


def is_part(asset):
    return any(t.name == PART_TAG for t in asset.metadata.tags)


def _kit_update(self, context):
    """Switch changed: show the shelf region of every 3D View and redraw, so the region re-evaluates which shelf is active."""
    if self.bfa_rig_kit:
        _wrap_builtin_shelves()          # lazily: a shelf class registered after ours (the pose library enabled later) is wrapped now (review round 3)
    for win in self.windows:
        for area in win.screen.areas:
            if area.type == 'VIEW_3D':
                if self.bfa_rig_kit:
                    area.spaces.active.show_region_asset_shelf = True
                area.tag_redraw()
                for r in area.regions:
                    r.tag_redraw()


class VIEW3D_AST_bfa_rig_parts(bpy.types.AssetShelf):
    bl_space_type = 'VIEW_3D'
    bl_options = {'DEFAULT_VISIBLE'}
    bl_activate_operator = "BFA_RIG_OT_drop_part"
    bl_drag_operator = "BFA_RIG_OT_drop_part"
    bl_default_preview_size = 64

    @classmethod
    def poll(cls, context):
        return kit_on(context) and context.mode in {'OBJECT', 'POSE'}

    @classmethod
    def asset_poll(cls, asset):
        return asset.id_type == 'OBJECT' and is_part(asset)

    @classmethod
    def draw_context_menu(cls, context, asset, layout):
        layout.operator("bfa_rig.drop_part", text="Place Part", icon='BONE_DATA')
        from . import partedit_ui          # BFA #7324: Edit Part on a part of the shelf
        partedit_ui.asset_context_menu(layout, context, asset)


def _make_poll(real):
    # a closure, not a default argument: the shelf poll is called by the C side with exactly (cls, context)
    def poll(cls_, context):
        return (not kit_on(context)) and real(cls_, context)
    return classmethod(poll)


def _make_asset_poll(real):
    def asset_poll(cls_, asset):
        return (not is_part(asset)) and real(cls_, asset)      # a part is never dragged as a plain object again
    return classmethod(asset_poll)


def _wrap_builtin_shelves():
    """PROTOTYPE MEASURE: replace poll (and the object shelf's asset_poll) of the built-in shelves; the originals come back at unregister."""
    for name in ("VIEW3D_AST_object", "VIEW3D_AST_pose_library"):
        cls = getattr(bpy.types, name, None)
        if cls is None or name in _saved:
            continue
        try:
            real = cls.poll.__func__
        except AttributeError:
            print("BFA_RIG: %s.poll is not a classmethod here: that built-in shelf is not wrapped" % name)      # a merge changed the shelf class: the add-on still registers
            continue
        _saved[name] = (cls, "poll", cls.__dict__.get("poll"))
        cls.poll = _make_poll(real)
    cls = getattr(bpy.types, "VIEW3D_AST_object", None)
    if cls is not None and "VIEW3D_AST_object.asset_poll" not in _saved:
        try:
            real_ap = cls.asset_poll.__func__
            _saved["VIEW3D_AST_object.asset_poll"] = (cls, "asset_poll", cls.__dict__.get("asset_poll"))
            cls.asset_poll = _make_asset_poll(real_ap)
        except AttributeError:
            print("BFA_RIG: VIEW3D_AST_object.asset_poll is not a classmethod here: not wrapped")


def _unwrap_builtin_shelves():
    for key, (cls, attr, orig) in list(_saved.items()):
        if orig is not None:
            setattr(cls, attr, orig)
        else:
            try:
                delattr(cls, attr)
            except AttributeError:
                pass
        del _saved[key]


def register_library():
    """Registers the add-on folder (it holds parts.blend) as an asset library in the session preferences."""
    libs = bpy.context.preferences.filepaths.asset_libraries
    if LIB_NAME not in [l.name for l in libs]:
        libs.new(name=LIB_NAME, directory=ADDON_DIR)


def unregister_library():
    libs = bpy.context.preferences.filepaths.asset_libraries
    for i, l in enumerate(libs):
        if l.name == LIB_NAME:
            bpy.ops.preferences.asset_library_remove(index=i)
            break


def draw_header_toggle(self, context):
    """Appended to the 3D View header, right side: the kit switch as an icon toggle."""
    self.layout.prop(context.window_manager, "bfa_rig_kit", text="", icon='BONE_DATA', toggle=True)


def draw_shelf_settings_toggle(self, context):
    """Appended to the asset shelf's display popover (the settings button in the shelf header): Python cannot draw into the shelf header itself."""
    if context.space_data is not None and context.space_data.type == 'VIEW_3D':
        self.layout.separator()
        self.layout.prop(context.window_manager, "bfa_rig_kit", text="Rigging Kit", icon='BONE_DATA')


class VIEW3D_PT_bfa_rig_kit(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Rig"
    bl_label = "Rigging Kit"

    def draw(self, context):
        from . import drop
        layout = self.layout
        wm = context.window_manager
        layout.prop(wm, "bfa_rig_kit", text="Rigging Kit", icon='BONE_DATA', toggle=True)
        layout.prop(wm, "bfa_rig_variant", text="Variant")
        layout.prop(wm, "bfa_rig_flip_root", text="Flip root end")
        layout.prop(wm, "bfa_rig_max_radius", text="Limb radius limit")
        socks = drop.find_sockets(context.scene, "limb_root,digit_root,leg_root,head_root")      # review patch: hip and neck sockets too
        layout.label(text="Sockets in the scene")
        if not socks:
            layout.label(text="None")
        for s in socks:
            layout.label(text="%s (%s)" % (s["label"], s["kind"]))
        layout.operator("bfa_rig.remove_last", icon='TRASH')


classes = (VIEW3D_AST_bfa_rig_parts, VIEW3D_PT_bfa_rig_kit)


def register():
    bpy.types.WindowManager.bfa_rig_kit = BoolProperty(
        name="Rigging Kit", default=False, update=_kit_update, options={'SKIP_SAVE'},
        description="Show the rig parts shelf instead of the object shelf, so a part can be dragged onto a socket or a limb")
    for c in classes:
        bpy.utils.register_class(c)
    _wrap_builtin_shelves()
    bpy.types.VIEW3D_HT_header.append(draw_header_toggle)
    bpy.types.ASSETSHELF_PT_display.append(draw_shelf_settings_toggle)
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
    bpy.types.VIEW3D_HT_header.remove(draw_header_toggle)
    bpy.types.ASSETSHELF_PT_display.remove(draw_shelf_settings_toggle)
    _unwrap_builtin_shelves()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    del bpy.types.WindowManager.bfa_rig_kit
