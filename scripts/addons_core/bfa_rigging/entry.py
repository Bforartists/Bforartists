# SPDX-License-Identifier: GPL-2.0-or-later
"""How an artist gets to armature assets (#7382): the way in, the mode, the places of the operators and the display options.

Before this round the kit hid behind a switch in the header and the shelf lived in Object and Pose Mode. Now:

  * Add > Armature > "Armature Assets" makes an armature with one starter bone at the 3D cursor, enters Armature Edit Mode and shows the asset shelf (the shelf polls Armature
    Edit Mode only, shelf.py). The starter bone carries a private tag on the armature data; the first build removes it when it is still exactly as it was made.
  * A drop in Armature Edit Mode builds into the armature being edited and ends in Edit Mode again with the new bones selected (drop.build_from_state calls back_to_edit).
  * "Asset Edit Mode" is a mode of the 3D View's mode dropdown for an armature, under Edit Mode (the interface script gives the dropdown two hooks, VIEW3D_MT_object_mode.
    draw_hooks and label_hooks, which are filled here). It is the session of partedit.py; the real mode of the armature stays Object Mode while it is on, so choosing any other
    mode from the dropdown goes through bfa_rig.mode_set, which keeps the draft on the armature (Done) and then switches.
  * The operators are in a sub-menu "Armature Asset" of the Armature, Object and Pose menus and in the Rig tab of the tool shelf; the properties in the Rig tab of the sidebar;
    the state of adjust, Asset Edit Mode and the offer after a drop is drawn at the end of the tool settings bar (VIEW3D_HT_tool_header, public append API); the display
    options are one popover in the Overlays row (a hook of the interface script: VIEW3D_HT_header.overlay_hooks), only in Armature Edit Mode and Asset Edit Mode.

Everything that needs the interface script is optional: with the build's own script (no hooks) the add-on still registers; only the mode entry, the button text and the
display popover are missing, and the Armature Asset sub-menu and the Rig tab give the same operators.
"""
import json
import bpy
from mathutils import Vector

from . import partedit as P
from . import adjust as A
from . import wizard as W

STARTER_KEY = "bfa_rigging_starter"      # on the armature data: {"name", "head", "tail", "roll"} of the starter bone as it was made (armature space)
STARTER_LENGTH = 0.12                    # metres; long enough to see and select, short enough to be hidden by what is built over it
DISPLAY = dict(labels=True, dots=True, lines=True, highlight=True)       # defaults of the display options (window manager properties bfa_rig_disp_*)


# --------------------------------------------------------------------------------------------- display options
def disp(name):
    """a display option of the kit (labels, dots, lines, highlight) or the highlight opacity; read by the drawing code"""
    wm = bpy.context.window_manager
    if name == "opacity":
        return float(getattr(wm, "bfa_rig_disp_opacity", 1.0))
    return bool(getattr(wm, "bfa_rig_disp_" + name, DISPLAY.get(name, True)))


def _wm_props():
    wm = bpy.types.WindowManager
    wm.bfa_rig_disp_labels = bpy.props.BoolProperty(name="Labels", default=True, options={'SKIP_SAVE'}, description="Draw the names next to the handles", update=lambda s, c: A._redraw())
    wm.bfa_rig_disp_dots = bpy.props.BoolProperty(name="Dots", default=True, options={'SKIP_SAVE'}, description="Draw a dot on every bone end that can become a joint", update=lambda s, c: A._redraw())
    wm.bfa_rig_disp_lines = bpy.props.BoolProperty(name="Lines", default=True, options={'SKIP_SAVE'}, description="Draw the lines of the bones the asset will build", update=lambda s, c: A._redraw())
    wm.bfa_rig_disp_highlight = bpy.props.BoolProperty(name="Highlight", default=True, options={'SKIP_SAVE'}, description="Light up the target the asset will be built on", update=lambda s, c: A._redraw())
    wm.bfa_rig_disp_opacity = bpy.props.FloatProperty(name="Opacity", default=1.0, min=0.1, max=1.0, subtype='FACTOR', options={'SKIP_SAVE'}, description="How strong the highlight is drawn", update=lambda s, c: A._redraw())


class BFA_RIG_PT_display(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'HEADER'
    bl_label = "Armature asset display"

    def draw(self, context):
        lay = self.layout
        wm = context.window_manager
        lay.prop(wm, "bfa_rig_disp_labels")
        lay.prop(wm, "bfa_rig_disp_dots")
        lay.prop(wm, "bfa_rig_disp_lines")
        lay.prop(wm, "bfa_rig_disp_highlight")
        if wm.bfa_rig_disp_highlight:          # a checkbox that is off collapses its children
            lay.prop(wm, "bfa_rig_disp_opacity", text="Highlight opacity")


def _overlay_hook(layout, context):
    if context.mode == 'EDIT_ARMATURE' or P.active() or W.active():
        layout.popover(panel="BFA_RIG_PT_display", text="", icon='ASSET_MANAGER')


# --------------------------------------------------------------------------------------------- the starter armature
def show_shelf(context):
    """the asset shelf region of the 3D View the artist is in (the shelf shows itself the first time by 'DEFAULT_VISIBLE'; after the artist hid it, a way in shows it again)"""
    sp = context.space_data
    if sp is not None and getattr(sp, "type", "") == 'VIEW_3D' and hasattr(sp, "show_region_asset_shelf"):
        sp.show_region_asset_shelf = True
        return True
    for w in context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D':
                a.spaces.active.show_region_asset_shelf = True
                a.tag_redraw()
                return True
    return False


class BFA_RIG_OT_armature_assets_add(bpy.types.Operator):
    """Add an armature with one starter bone at the 3D cursor and enter Edit Mode with the armature asset shelf: drag an asset from the shelf onto your model"""
    bl_idname = "bfa_rig.armature_assets_add"
    bl_label = "Armature Assets"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        if context.object is not None and context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        for o in context.view_layer.objects:
            o.select_set(False)
        arm = bpy.data.armatures.new("Armature")
        ob = bpy.data.objects.new("Armature", arm)
        (context.collection or context.scene.collection).objects.link(ob)
        ob.location = context.scene.cursor.location
        ob.select_set(True)
        context.view_layer.objects.active = ob
        bpy.ops.object.mode_set(mode='EDIT')
        eb = arm.edit_bones.new("Bone")
        eb.head, eb.tail, eb.roll = Vector((0, 0, 0)), Vector((0, 0, STARTER_LENGTH)), 0.0
        eb.use_deform = False          # a starter bone must not take weights from the first mesh an asset skins
        arm[STARTER_KEY] = json.dumps(dict(name=eb.name, head=list(eb.head), tail=list(eb.tail), roll=0.0))
        show_shelf(context)
        self.report({'INFO'}, "Armature Edit Mode: drag an armature asset from the shelf onto your model")
        return {'FINISHED'}


def starter_untouched(arm):
    """True when the armature's starter bone (data tag) is still exactly as made: same name, same place, no parent, no children"""
    raw = arm.get(STARTER_KEY)
    if not raw:
        return False
    try:
        st = json.loads(raw)
    except ValueError:
        return False
    eb = arm.edit_bones.get(st["name"])
    if eb is None or eb.parent is not None or len(eb.children) != 0:
        return False
    return ((eb.head - Vector(st["head"])).length < 1e-5 and (eb.tail - Vector(st["tail"])).length < 1e-5 and abs(eb.roll - st["roll"]) < 1e-4)


def back_to_edit(context, rig, new_bones, first_build=False, others=()):
    """Edit Mode on the rig again after a build (the builders work in Object Mode), the new bones selected and the first of them active. With first_build the starter bone is
    removed when it is untouched, and its tag is dropped either way (a later build never removes a bone). -> names of the removed bones"""
    for o in context.view_layer.objects:
        o.select_set(o == rig or o.name in others)          # `others` = the armatures that were in Edit Mode together with this one; they go back too
    context.view_layer.objects.active = rig
    if rig.mode != 'EDIT':
        bpy.ops.object.mode_set(mode='EDIT')
    arm = rig.data
    removed = []
    if first_build and STARTER_KEY in arm:
        if starter_untouched(arm):
            name = json.loads(arm[STARTER_KEY])["name"]
            arm.edit_bones.remove(arm.edit_bones[name])
            removed.append(name)
        del arm[STARTER_KEY]
    new = set(new_bones)
    for eb in arm.edit_bones:
        s = eb.name in new
        eb.select = eb.select_head = eb.select_tail = s
    first = next((arm.edit_bones[n] for n in new_bones if n in arm.edit_bones and arm.edit_bones[n].use_deform), None) or next((arm.edit_bones[n] for n in new_bones if n in arm.edit_bones), None)
    if first is not None:
        arm.edit_bones.active = first
    A._redraw()
    return removed


# --------------------------------------------------------------------------------------------- Asset Edit Mode in the mode dropdown
def _mode_entries(layout, context):
    """draw hook of VIEW3D_MT_object_mode (and the mode pie): the modes of an armature with Asset Edit Mode under Edit Mode. -> True when it drew the entries"""
    ob = context.object
    if ob is None or ob.type != 'ARMATURE':
        return False
    items = {i.identifier: i for i in bpy.types.Object.bl_rna.properties["mode"].enum_items}
    inside = P.active() or W.active()
    for ident in ('OBJECT', 'EDIT', 'ASSET', 'POSE'):
        if ident == 'ASSET':
            layout.operator("bfa_rig.asset_edit_mode", text="Asset Edit Mode", icon='ASSET_MANAGER', depress=inside)
            continue
        it = items[ident]
        if inside:
            layout.operator("bfa_rig.mode_set", text=it.name, icon=it.icon).mode = ident          # leaves Asset Edit Mode first, keeping the draft
        else:
            layout.operator("object.mode_set", text=it.name, icon=it.icon).mode = ident
    return True


def _mode_label(context):
    """label hook of the header's mode button: "Asset Edit Mode" while it is on"""
    if P.active() or W.active():
        return "Asset Edit Mode", 'ASSET_MANAGER'
    return None


class BFA_RIG_OT_asset_edit_mode(bpy.types.Operator):
    """Enter Asset Edit Mode on the active armature: its bones become joints of an armature asset (the wizard opens it on an armature that is not an asset yet)"""
    bl_idname = "bfa_rig.asset_edit_mode"
    bl_label = "Asset Edit Mode"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        ob = context.object
        return ob is not None and ob.type == 'ARMATURE' and context.mode in {'OBJECT', 'POSE', 'EDIT_ARMATURE'} and not P.active() and not W.active()

    def execute(self, context):
        ob = context.object
        if W.wanted(ob):          # an armature that is not an asset yet: the wizard asks where it bends
            W.begin(context, ob)
            return {'FINISHED'}
        try:
            P.begin(context, ob)
        except ValueError as ex:          # a newer or damaged contract is reported, not raised as a Python error
            P.end_session(context, quiet=True)
            self.report({'ERROR'}, "Asset Edit Mode: %s" % ex)
            return {'CANCELLED'}
        return {'FINISHED'}


class BFA_RIG_OT_mode_set(bpy.types.Operator):
    """Leave Asset Edit Mode (the draft stays on the armature) and go to this mode"""
    bl_idname = "bfa_rig.mode_set"
    bl_label = "Set Mode"
    bl_options = {'REGISTER', 'UNDO'}
    mode: bpy.props.EnumProperty(items=[('OBJECT', "Object Mode", ""), ('EDIT', "Edit Mode", ""), ('POSE', "Pose Mode", "")], default='OBJECT', options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return P.active() or W.active()

    def execute(self, context):
        if W.active():
            if "template" in W.WZ:
                W.leave(context)          # the answers go on to the draft
                rig = P.rig_of()
                P.done(context)
            else:
                rig = W.rig_of()
                W.end(context)
        else:
            rig = P.rig_of()
            P.done(context)
        clear_status(context)
        if rig is not None and rig.name in bpy.data.objects:
            context.view_layer.objects.active = rig
            if rig.mode != self.mode:
                bpy.ops.object.mode_set(mode=self.mode)
        return {'FINISHED'}


# --------------------------------------------------------------------------------------------- status text, tool settings bar
def tool_header_visible(context):
    sp = context.space_data
    return bool(sp is not None and getattr(sp, "show_region_tool_header", True))


def set_status(context, what):
    """the status bar says how to finish when the tool settings bar (where the buttons are) is hidden"""
    ws = getattr(context, "workspace", None)
    if ws is None:
        return
    hidden = not tool_header_visible(context)
    ws.status_text_set("%s: Enter confirms, Esc cancels%s" % (what, ("  (the tool settings bar is hidden: the buttons are in the Rig tab of the tool shelf)" if hidden else "")))


def clear_status(context=None):
    ws = getattr(context or bpy.context, "workspace", None)
    if ws is not None:
        ws.status_text_set(None)


def draw_tool_header(self, context):
    """appended to VIEW3D_HT_tool_header: the state of the adjust mode, Asset Edit Mode or the offer after a drop, with their confirm buttons"""
    from . import adjust_ui, partedit_ui
    layout = self.layout
    if W.active():
        W.draw_header(layout, context)
    elif P.active():
        partedit_ui.draw_header(layout, context)
    elif A.active():
        adjust_ui.draw_block(layout, context)
    elif A.offer_active():
        adjust_ui.draw_block(layout, context)
    elif adjust_ui.built_part_active(context):
        adjust_ui.draw_block(layout, context)


# --------------------------------------------------------------------------------------------- menus
class BFA_RIG_MT_armature_asset(bpy.types.Menu):
    bl_label = "Armature Asset"          # a sub-menu folder: no icon

    def draw(self, context):
        lay = self.layout
        ob = context.object
        if W.active():
            W.draw_shelf(lay, context)
            return
        if P.active():
            lay.operator("bfa_rig.part_mark", text="Save Armature Asset", icon='ASSET_MANAGER')
            lay.operator("bfa_rig.part_test", text="Test Drop", icon='PLAY')
            lay.operator("bfa_rig.part_done", text="Done", icon='CHECKMARK')
            lay.operator("bfa_rig.part_cancel", text="Cancel", icon='X')
            return
        lay.operator("bfa_rig.part_make", text="Armature Asset Wizard", icon='BONE_DATA')
        lay.operator("bfa_rig.part_edit", text="Edit Armature Asset", icon='GREASEPENCIL')
        lay.separator()
        lay.operator("bfa_rig.adjust_part", icon='BONE_DATA')
        lay.operator("bfa_rig.adjust_rig", icon='ARMATURE_DATA')
        if context.mode == 'EDIT_ARMATURE':
            lay.separator()
            lay.operator("bfa_rig.remove_last", icon='TRASH')


def _armature_menu_entry(self, context):
    ob = context.object
    if ob is not None and ob.type == 'ARMATURE':
        self.layout.separator()
        self.layout.menu("BFA_RIG_MT_armature_asset")


def _add_menu_entry(self, context):
    self.layout.operator("bfa_rig.armature_assets_add", text="Armature Assets", icon='ASSET_MANAGER')


_MENUS = ("VIEW3D_MT_object", "VIEW3D_MT_pose", "VIEW3D_MT_edit_armature")
classes = (BFA_RIG_PT_display, BFA_RIG_OT_armature_assets_add, BFA_RIG_OT_asset_edit_mode, BFA_RIG_OT_mode_set, BFA_RIG_MT_armature_asset)
_hooked = []


def _hook_lists():
    import bl_ui.space_view3d as sv
    mode_menu = getattr(sv, "VIEW3D_MT_object_mode", None)
    header = getattr(sv, "VIEW3D_HT_header", None)
    return [(getattr(mode_menu, "draw_hooks", None), _mode_entries), (getattr(mode_menu, "label_hooks", None), _mode_label),
            (getattr(header, "overlay_hooks", None), _overlay_hook)]


def register():
    _wm_props()
    for c in classes:
        bpy.utils.register_class(c)
    missing = []
    for lst, fn in _hook_lists():
        if lst is None:
            missing.append(fn.__name__)
        elif fn not in lst:
            lst.append(fn)
            _hooked.append((lst, fn))
    if missing:
        if bpy.app.debug_python:          # registering stays silent (tests/test_register.py): a build without the hooks is told only when asked
            print("BFA_RIG: the interface script has no hook for %s: the mode entry, the mode button text or the display popover is missing in this build (the Armature Asset menu and the Rig tab still work)" % ", ".join(missing))
    for m in _MENUS:
        cls = getattr(bpy.types, m, None)
        if cls is not None:
            cls.append(_armature_menu_entry)
    bpy.types.VIEW3D_MT_armature_add.append(_add_menu_entry)
    bpy.types.VIEW3D_HT_tool_header.append(draw_tool_header)


def unregister():
    for lst, fn in _hooked:
        if fn in lst:
            lst.remove(fn)
    _hooked.clear()
    bpy.types.VIEW3D_HT_tool_header.remove(draw_tool_header)
    bpy.types.VIEW3D_MT_armature_add.remove(_add_menu_entry)
    for m in _MENUS:
        cls = getattr(bpy.types, m, None)
        if cls is not None:
            try:
                cls.remove(_armature_menu_entry)
            except Exception:
                pass
    for c in reversed(classes):
        try:
            bpy.utils.unregister_class(c)
        except RuntimeError:
            pass
    wm = bpy.types.WindowManager
    for n in ("labels", "dots", "lines", "highlight", "opacity"):
        if hasattr(wm, "bfa_rig_disp_" + n):
            delattr(wm, "bfa_rig_disp_" + n)
