# SPDX-License-Identifier: GPL-2.0-or-later
"""How an artist gets to armature assets (#7382): the way in, the mode, the places of the operators and the display options.

Before this round the kit hid behind a switch in the header and the shelf lived in Object and Pose Mode. Now:

  * Add > Armature > "Armature Assets" makes an armature with one starter bone at the 3D cursor, enters Armature Edit Mode and shows the asset shelf (the shelf polls Armature
    Edit Mode only, shelf.py). The starter bone carries a private tag on the armature data; the first build removes it when it is still exactly as it was made.
  * A drop in Armature Edit Mode builds into the armature being edited and ends in Edit Mode again with the new bones selected (drop.build_from_state calls back_to_edit).
  * "Asset Edit Mode" (#7394, after the first hands-on): the mode dropdown is the stock one. In Armature Edit Mode one button joined to it enters the mode and leaves it (the
    interface script's VIEW3D_HT_header.mode_hooks; the mode pie has the same button through its append API). The real mode of the armature is Object Mode while it is on;
    any other mode chosen elsewhere ends it with the draft kept (_mode_watch).
  * The operators are in a sub-menu "Armature Asset" of the Armature, Object and Pose menus and in the Rig tab of the tool shelf; the properties in the Rig tab of the sidebar;
    the state of adjust, Asset Edit Mode and the offer after a drop is drawn at the end of the tool settings bar (VIEW3D_HT_tool_header, public append API); the display
    options are a block at the end of the Overlays popover (VIEW3D_PT_overlay, public append API).

Everything that needs the interface script is optional: with the build's own script (no hooks) the add-on still registers; only the
button beside the mode dropdown is missing, and the Armature Asset sub-menu and the Rig tab give the same operators.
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


def draw_display(self, context):
    """BFA #7394 - appended to the Overlays popover (public API), only where the kit draws something: the header gets no button of its own"""
    if not (context.mode == 'EDIT_ARMATURE' or in_asset_mode() or A.active()):
        return
    lay = self.layout
    wm = context.window_manager
    lay.separator()
    lay.label(text="Armature Assets")
    lay.prop(wm, "bfa_rig_disp_labels")
    lay.prop(wm, "bfa_rig_disp_dots")
    lay.prop(wm, "bfa_rig_disp_lines")
    lay.prop(wm, "bfa_rig_disp_highlight")
    if wm.bfa_rig_disp_highlight:          # a checkbox that is off collapses its children
        lay.prop(wm, "bfa_rig_disp_opacity", text="Highlight opacity")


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


# --------------------------------------------------------------------------------------------- Asset Edit Mode beside the mode dropdown
def in_asset_mode():
    return P.active() or W.active()


def _mode_button(layout, context):
    """BFA #7394 - hook of the header: the mode dropdown stays Blender's own; in Armature Edit Mode one button joined to it enters Asset Edit Mode, lit while in it"""
    ob = context.object
    if ob is None or ob.type != 'ARMATURE' or not (context.mode == 'EDIT_ARMATURE' or in_asset_mode()):
        return
    # BFA #7394 - lit it says where the artist is: the dropdown beside it reads "Object Mode", the armature's real mode under this one
    layout.operator("bfa_rig.asset_edit_toggle", text="Asset Edit" if in_asset_mode() else "", icon='ASSET_MANAGER', depress=in_asset_mode())


def _mode_pie_entry(self, context):
    """the mode pie, through the public append API: the same button"""
    ob = context.object
    if ob is not None and ob.type == 'ARMATURE' and (context.mode == 'EDIT_ARMATURE' or in_asset_mode()):
        self.layout.menu_pie().operator("bfa_rig.asset_edit_toggle", text="Asset Edit Mode", icon='ASSET_MANAGER', depress=in_asset_mode())


def leave_asset_mode(context):
    """out of the wizard or Asset Edit Mode, the draft kept -> the armature object or None"""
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
    return rig


def _mode_operator(name):
    """the operator behind the mode dropdown and the mode pie (the interface script's VIEW3D_HT_header.mode_operator; a build without it keeps the stock one)"""
    import bl_ui.space_view3d as sv
    header = getattr(sv, "VIEW3D_HT_header", None)
    if header is not None and hasattr(header, "mode_operator"):
        header.mode_operator = name


def _mode_keys(on):
    """BFA #7394 - while the mode is on, the keys that switch modes in the artist's own keymap (1 / 2 / 3 in Bforartists, Tab in Blender's) call our operator, so that they
    leave the mode first: "Object Mode" in Object Mode changes nothing, and the wizard hides the armature, so the stock operator refuses to act on it."""
    for km, kmi in _keys:
        try:
            km.keymap_items.remove(kmi)
        except Exception:
            pass
    _keys.clear()
    kcs = bpy.context.window_manager.keyconfigs
    if not on or kcs.addon is None or kcs.user is None:
        return
    source = kcs.user.keymaps.get("Object Non-modal")
    if source is None:
        return
    found = [(i.type, i.value, i.any, i.shift, i.ctrl, i.alt, i.oskey, i.properties.mode, bool(i.properties.toggle)) for i in source.keymap_items
             if i.idname == "object.mode_set" and i.active and i.properties.mode in {'OBJECT', 'EDIT', 'POSE'}]
    km = kcs.addon.keymaps.new(name="Object Non-modal", space_type='EMPTY')
    for type_, value, any_, shift, ctrl, alt, oskey, mode, toggle in found:
        kmi = km.keymap_items.new("bfa_rig.mode_set", type_, value, any=any_, shift=shift, ctrl=ctrl, alt=alt, oskey=oskey)
        kmi.properties.mode = mode
        kmi.properties.toggle = toggle
        _keys.append((km, kmi))


def leave_to(context, mode=None, keep_active=False):
    """leave Asset Edit Mode (draft kept), then the armature in `mode`; keep_active: the object the artist made active stays active and the armature's mode is not touched"""
    rig = W.rig_of() if W.active() else P.rig_of()
    active = context.view_layer.objects.active
    selected = [o for o in context.view_layer.objects if o.select_get()]
    if W.active():
        W.WZ["mode_back"] = None
    elif P.active():
        P.PE["mode_back"] = None
    rig = leave_asset_mode(context)
    _mode_operator("object.mode_set")
    _mode_keys(False)
    if keep_active:
        for o in context.view_layer.objects:
            o.select_set(o in selected)
        context.view_layer.objects.active = active
    elif rig is not None and rig.name in bpy.data.objects:
        context.view_layer.objects.active = rig
        if mode and rig.mode != mode:
            bpy.ops.object.mode_set(mode=mode)
    A._redraw()


class BFA_RIG_OT_say(bpy.types.Operator):
    """One line in the status bar, from code that runs outside an operator"""
    bl_idname = "bfa_rig.say"
    bl_label = "Report"
    bl_options = {'INTERNAL'}

    text: bpy.props.StringProperty(options={'SKIP_SAVE'})

    def invoke(self, context, event):
        self._timer = context.window_manager.event_timer_add(0.05, window=context.window)
        context.window_manager.modal_handler_add(self)          # a report of a running operator reaches the status bar, one of a script call does not
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        if event.type != 'TIMER':
            return {'PASS_THROUGH'}
        context.window_manager.event_timer_remove(self._timer)
        self.report({'INFO'}, self.text)
        return {'FINISHED'}


def _say(text):
    print("BFA_RIG: %s" % text)
    wm = bpy.context.window_manager
    if not bpy.app.background and wm.windows:
        with bpy.context.temp_override(window=wm.windows[0]):
            bpy.ops.bfa_rig.say('INVOKE_DEFAULT', text=text)


def _mode_watch():
    """BFA #7394 - Tab and the pie change the armature's mode without asking us, and a click can make another object active: the session ends with the draft kept, as
    Done does, and what the artist chose stays. (Object Mode from the dropdown changes nothing Blender tells anyone about: the dropdown's operator is ours meanwhile.)"""
    if not in_asset_mode():
        _mode_operator("object.mode_set")
        _mode_keys(False)
        return None
    rig = W.rig_of() if W.active() else P.rig_of()
    if rig is None:          # BFA #7394 - the armature is gone (deleted, undone): nothing to come back to, and the mode dropdown must be the stock one again
        leave_to(bpy.context, keep_active=True)
        return None
    active = bpy.context.view_layer.objects.active
    if active is not None and active != rig:
        name = active.name
        leave_to(bpy.context, keep_active=True)
        _say("Asset Edit Mode closed because %s is the active object now; your draft is kept" % name)
        return None
    if rig is not None and rig.mode != 'OBJECT':
        leave_to(bpy.context, rig.mode)
        return None
    return 0.2


def watch_mode():
    _mode_operator("bfa_rig.mode_set")
    if not _keys:
        _mode_keys(True)
    if not bpy.app.timers.is_registered(_mode_watch):
        bpy.app.timers.register(_mode_watch, first_interval=0.2, persistent=True)


_MODE_ITEMS = [('OBJECT', "Object Mode", "", 'OBJECT_DATAMODE', 0), ('EDIT', "Edit Mode", "", 'EDITMODE_HLT', 1), ('POSE', "Pose Mode", "", 'POSE_HLT', 2)]


class BFA_RIG_OT_mode_set(bpy.types.Operator):
    """Sets the object interaction mode"""
    bl_idname = "bfa_rig.mode_set"
    bl_label = "Set Object Mode"
    bl_options = {'UNDO'}

    mode: bpy.props.EnumProperty(name="Mode", items=_MODE_ITEMS, options={'SKIP_SAVE'})
    toggle: bpy.props.BoolProperty(name="Toggle", options={'SKIP_SAVE'})          # a key that toggles (Tab) goes to its mode from Asset Edit Mode

    def execute(self, context):
        if in_asset_mode():
            leave_to(context, self.mode)
        elif context.object is not None and (self.toggle or context.object.mode != self.mode):
            bpy.ops.object.mode_set(mode=self.mode, toggle=self.toggle)
        return {'FINISHED'}


class BFA_RIG_OT_asset_edit_toggle(bpy.types.Operator):
    """Asset Edit Mode: make an armature asset from this armature (click again to go back to Edit Mode; what you made is kept)"""
    bl_idname = "bfa_rig.asset_edit_toggle"
    bl_label = "Asset Edit Mode"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        ob = context.object
        if A.active() and not in_asset_mode():          # BFA #7394 - one click beside the mode dropdown threw away every limb that waited for its Build
            cls.poll_message_set("Build or Cancel the armature asset you are adjusting first")
            return False
        return in_asset_mode() or (ob is not None and ob.type == 'ARMATURE' and context.mode == 'EDIT_ARMATURE')

    def execute(self, context):
        if in_asset_mode():
            rig = leave_asset_mode(context)
            if rig is not None and rig.name in bpy.data.objects:
                context.view_layer.objects.active = rig
                if rig.mode != 'EDIT':
                    bpy.ops.object.mode_set(mode='EDIT')
            return {'FINISHED'}
        return bpy.ops.bfa_rig.asset_edit_mode()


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
            watch_mode()
            return {'FINISHED'}
        try:
            P.begin(context, ob)
        except ValueError as ex:          # a newer or damaged contract is reported, not raised as a Python error
            P.end_session(context, quiet=True)
            self.report({'ERROR'}, "Asset Edit Mode: %s" % ex)
            return {'CANCELLED'}
        watch_mode()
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
classes = (BFA_RIG_OT_say, BFA_RIG_OT_mode_set, BFA_RIG_OT_armature_assets_add, BFA_RIG_OT_asset_edit_mode, BFA_RIG_OT_asset_edit_toggle, BFA_RIG_MT_armature_asset)
_hooked = []
_keys = []


def _hook_lists():
    import bl_ui.space_view3d as sv
    header = getattr(sv, "VIEW3D_HT_header", None)
    return [(getattr(header, "mode_hooks", None), _mode_button)]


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
            print("BFA_RIG: the interface script has no hook for %s: the Asset Edit Mode button is missing in this build (the Armature Asset menu and the Rig tab still work)" % ", ".join(missing))
    for m in _MENUS:
        cls = getattr(bpy.types, m, None)
        if cls is not None:
            cls.append(_armature_menu_entry)
    bpy.types.VIEW3D_MT_armature_add.append(_add_menu_entry)
    bpy.types.VIEW3D_PT_overlay.append(draw_display)          # BFA #7394
    pie = getattr(bpy.types, "VIEW3D_MT_object_mode_pie", None)
    if pie is not None:
        pie.append(_mode_pie_entry)
    bpy.types.VIEW3D_HT_tool_header.append(draw_tool_header)


def unregister():
    _mode_keys(False)
    _mode_operator("object.mode_set")
    for lst, fn in _hooked:
        if fn in lst:
            lst.remove(fn)
    _hooked.clear()
    bpy.types.VIEW3D_HT_tool_header.remove(draw_tool_header)
    bpy.types.VIEW3D_MT_armature_add.remove(_add_menu_entry)
    bpy.types.VIEW3D_PT_overlay.remove(draw_display)
    pie = getattr(bpy.types, "VIEW3D_MT_object_mode_pie", None)
    if pie is not None:
        pie.remove(_mode_pie_entry)
    if bpy.app.timers.is_registered(_mode_watch):
        bpy.app.timers.unregister(_mode_watch)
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
