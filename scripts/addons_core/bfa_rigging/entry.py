# SPDX-License-Identifier: GPL-2.0-or-later
"""How an artist gets to armature assets (#7382, #7405): the way in, the places of the operators and the display options.

  * Add > Armature > "Rig from Assets" makes an armature with one starter bone at the 3D cursor, enters Armature Edit Mode with Build Rig from Assets active and the asset
    shelf showing. The starter bone carries a private tag on the armature data; the first build removes it when it is still exactly as it was made.
  * BFA #7405: the way in is a tool (tool.py). There is no mode of the add-on's own any more: the button joined to the mode dropdown (the interface script's
    VIEW3D_HT_header.mode_hooks) switches the tool on and off, lit while it is active. The mode list, the mode pie and the mode keys are Blender's own.
  * The operators are in the sub-menu "Armature Asset" of the Armature menu, in the tool shelf, the tool settings bar and the sidebar (adjust_ui.py); the display options are a
    block at the end of the Overlays popover (VIEW3D_PT_overlay, public append API).

The interface script hook is optional: with the build's own script (no hook) the add-on still registers; only the button beside the mode dropdown is missing.
"""
import json
import bpy
from mathutils import Vector

from . import adjust as A

STARTER_KEY = "bfa_rigging_starter"      # on the armature data: {"name", "head", "tail", "roll"} of the starter bone as it was made (armature space)
STARTER_LENGTH = 0.12                    # metres; long enough to see and select, short enough to be hidden by what is built over it
DISPLAY = dict(labels=True, dots=True, lines=True, highlight=True, states=True)       # defaults of the display options (window manager properties bfa_rig_disp_*)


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
    wm.bfa_rig_disp_states = bpy.props.BoolProperty(name="Asset states", default=True, options={'SKIP_SAVE'}, description="Tint the bones that are an asset by its state: saved, unsaved changes, being edited (Make Armature Asset)", update=lambda s, c: A._redraw())
    wm.bfa_rig_disp_opacity = bpy.props.FloatProperty(name="Opacity", default=1.0, min=0.1, max=1.0, subtype='FACTOR', options={'SKIP_SAVE'}, description="How strong the highlight is drawn", update=lambda s, c: A._redraw())


def draw_display(self, context):
    """BFA #7394 - appended to the Overlays popover (public API), only where the kit draws something: the header gets no button of its own"""
    if context.mode != 'EDIT_ARMATURE':
        return
    lay = self.layout
    wm = context.window_manager
    lay.separator()
    lay.label(text="Armature Assets")          # both tools draw by these
    lay.prop(wm, "bfa_rig_disp_labels")
    lay.prop(wm, "bfa_rig_disp_dots")
    lay.prop(wm, "bfa_rig_disp_lines")
    lay.prop(wm, "bfa_rig_disp_highlight")
    if wm.bfa_rig_disp_highlight:          # a checkbox that is off collapses its children
        lay.prop(wm, "bfa_rig_disp_opacity", text="Highlight opacity")
    lay.prop(wm, "bfa_rig_disp_states")          # BFA #7405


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


def into(context):
    """BFA #7405 (review): the armature Rig from Assets goes on with, else None: it makes a new one. After a Build the artist is in Pose Mode, where a second armature came as a
    surprise; one made while assets wait elsewhere refused every drop"""
    if A.pending() and A.rig_of() is not None and A.rig_of().name in context.view_layer.objects:
        return A.rig_of()
    if context.mode in {'EDIT_ARMATURE', 'POSE'}:
        return context.edit_object or context.object
    return None


def new_armature(context, name):
    """an armature with the starter bone at the 3D cursor, in Edit Mode (Object Mode before)"""
    for o in context.view_layer.objects:
        o.select_set(False)
    arm = bpy.data.armatures.new(name)
    ob = bpy.data.objects.new(name, arm)
    (context.collection or context.scene.collection).objects.link(ob)
    ob.location = context.scene.cursor.location
    ob.select_set(True)
    context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.edit_bones.new("Bone")
    eb.head, eb.tail, eb.roll = Vector((0, 0, 0)), Vector((0, 0, STARTER_LENGTH)), 0.0
    eb.use_deform = False          # a starter bone must not take weights from the first mesh an asset skins
    arm[STARTER_KEY] = json.dumps(dict(name=eb.name, head=list(eb.head), tail=list(eb.tail), roll=0.0))
    return ob


class BFA_RIG_OT_armature_assets_add(bpy.types.Operator):
    """Build a rig from armature assets, dragged from the asset shelf onto your model: adds an armature at the 3D cursor, or goes on with the one you edit, pose or left assets waiting on"""
    bl_idname = "bfa_rig.armature_assets_add"
    bl_label = "Rig from Assets"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        # BFA #7405: there is an armature to go on with: the one being edited or posed, or the one whose assets wait. A second armature would block the drops
        rig = into(context)
        if rig is not None:
            from . import tool
            waits = len(A.pending()) if A.rig_of() == rig else 0
            tool.ensure(context, rig)
            show_shelf(context)
            self.report({'INFO'}, "Build Rig from Assets on %s%s" % (rig.name, ": %d waiting for Build" % waits if waits else ""))
            return {'FINISHED'}
        if context.object is not None and context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        new_armature(context, "Armature")
        show_shelf(context)
        if not bpy.app.background:
            from . import tool
            tool.activate(context)
        self.report({'INFO'}, "Build Rig from Assets: drag an armature asset from the shelf onto your model")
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


# --------------------------------------------------------------------------------------------- the button beside the mode dropdown
def _mode_button(layout, context):
    """BFA #7405 - hook of the header: in Armature Edit Mode one button joined to the mode dropdown switches Build Rig from Assets on and off, lit while it is active"""
    if context.mode != 'EDIT_ARMATURE':
        return
    from . import tool
    layout.operator("bfa_rig.tool_toggle", text="", icon='ASSET_MANAGER', depress=tool.build_on(context))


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


# --------------------------------------------------------------------------------------------- menus
class BFA_RIG_MT_armature_asset(bpy.types.Menu):
    bl_label = "Armature Asset"          # a sub-menu folder: no icon

    def draw(self, context):
        from . import adjust_ui
        adjust_ui.draw_menu(self.layout, context)


def _armature_menu_entry(self, context):
    ob = context.object
    if ob is not None and ob.type == 'ARMATURE':
        self.layout.separator()
        self.layout.menu("BFA_RIG_MT_armature_asset")


def _add_menu_entry(self, context):
    self.layout.operator("bfa_rig.armature_assets_add", text="Rig from Assets", icon='ASSET_MANAGER')


_MENUS = ("VIEW3D_MT_edit_armature",)
classes = (BFA_RIG_OT_say, BFA_RIG_OT_armature_assets_add, BFA_RIG_MT_armature_asset)
_hooked = []


def _hook_lists():
    import bl_ui.space_view3d as sv
    header = getattr(sv, "VIEW3D_HT_header", None)
    return [(getattr(header, "mode_hooks", None), _mode_button)]


def register():
    _wm_props()
    for c in classes:
        bpy.utils.register_class(c)
    for lst, fn in _hook_lists():
        if lst is None:
            if bpy.app.debug_python:          # registering stays silent: a build without the hook is told only when asked
                print("BFA_RIG: the interface script has no header hook: the button beside the mode dropdown is missing in this build (the tool shelf has the tool)")
        elif fn not in lst:
            lst.append(fn)
            _hooked.append((lst, fn))
    for m in _MENUS:
        cls = getattr(bpy.types, m, None)
        if cls is not None:
            cls.append(_armature_menu_entry)
    bpy.types.VIEW3D_MT_armature_add.append(_add_menu_entry)
    bpy.types.VIEW3D_PT_overlay.append(draw_display)          # BFA #7394


def unregister():
    for lst, fn in _hooked:
        if fn in lst:
            lst.remove(fn)
    _hooked.clear()
    bpy.types.VIEW3D_MT_armature_add.remove(_add_menu_entry)
    bpy.types.VIEW3D_PT_overlay.remove(draw_display)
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
    for n in ("labels", "dots", "lines", "highlight", "states", "opacity"):
        if hasattr(wm, "bfa_rig_disp_" + n):
            delattr(wm, "bfa_rig_disp_" + n)
