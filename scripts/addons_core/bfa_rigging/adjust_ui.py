# SPDX-License-Identifier: GPL-2.0-or-later
"""The adjust mode's UI (research prototype, #7288): the block in the centre of the 3D View header, the operators, the sidebar and tool shelf panels, the menu entries and
the keymap. The session, handles and build logic are in adjust.py.

Header block: the 3D View header has the editor menus on the left, a spacer, the transform settings in the middle, a spacer, the view settings on the right
(VIEW3D_HT_header.draw, space_view3d.py). The transform settings are drawn by the static method draw_xform_template: wrapped here, so that while the adjust mode (or the
short offer after a drop, or Edit Mode on a kit rig) is on, the centre of the header shows our block instead of the transform settings. The original comes back at
unregister. A prototype measure: the native version would add an overlay region (NATIVE_NEEDS).
"""
import json
import bpy
from . import adjust as A
from . import drop

WIDE_HEADER = 1150        # a 3D View header at least this wide (px) shows the options inline, a narrower one puts them in a popover
_orig_xform = [None]


def kit_rig(context):
    ob = context.object
    if ob is not None and ob.type == 'ARMATURE' and ob.data.get("bfa_rigging_kit"):
        return ob
    return None


def edit_kit(context):
    return context.mode == 'EDIT_ARMATURE' and kit_rig(context) is not None


def block_wanted(context):
    return A.active() or A.offer_active() or edit_kit(context)


# --------------------------------------------------------------------------------------------- the block
def _wrapped(layout, text, width=46):
    """a long sentence as several labels (a label does not wrap by itself and the popover is narrow)"""
    import textwrap
    for line in textwrap.wrap(text, width):
        layout.label(text=line)


def draw_options(layout, context, inline=False):
    wm = context.window_manager
    s = A.ADJ
    sk = s.get("skin_info") or {}
    multi = len(s.get("objs", {})) >= 2
    if multi:
        layout.prop(wm, "bfa_rig_adj_parent", text="Parent to bones" if inline else "Parent objects to bones")
    row = layout.row()
    row.enabled = bool(sk.get("offered"))
    if sk.get("offered") or s.get("kind") != "drop":
        row.prop(wm, "bfa_rig_adj_skin", text="Skin mesh" if inline else "Skin the mesh")
    layout.prop(wm, "bfa_rig_adj_snap", text="Snap" if inline else "Snap to middle")
    if any(len(p["joint_names"]) >= 3 for p in s.get("parts", [])):
        layout.operator("bfa_rig.adjust_flip_bend", text="" if inline else "Flip bend", icon='ARROW_LEFTRIGHT')          # BFA #7324: the bend side of every chain part (the arrow shows it)
    if not inline:
        layout.operator("bfa_rig.adjust_flip", text="Flip root end", icon='ARROW_LEFTRIGHT')
        if sk.get("warning"):
            _wrapped(layout, sk["warning"])
        if sk.get("default") is False and sk.get("reasons") and not sk.get("warning"):
            _wrapped(layout, "Skin is off: " + "; ".join(sk["reasons"]))
        if s.get("guess_text"):
            _wrapped(layout, "Guess: " + s["guess_text"])
        if s.get("rigged"):
            _wrapped(layout, "%d pieces already rigged by another part of the kit: left out (click a piece to take it)" % s["rigged"])


SHORT_GUESS = {"tree": "from the object tree", "group": "from the group", "shape": "from the shape: check", "default": "default shape: check", "mesh": "from the mesh",
               "socket": "from a socket", "built": "as built"}


def header_width(context):
    """width of the header region in UI-scale-free units (the layout grows with the UI scale: 1.25 needs 25 % more pixels for the same block)"""
    try:
        return context.region.width / max(0.5, context.preferences.view.ui_scale)
    except Exception:
        return 1000.0


def draw_block(layout, context):
    """the block: the adjust mode's state, how the joints were guessed (plain words), Build / Apply, Cancel and the options; or the offer; or the Edit Mode entry.
    BFA #7288 (review): Build / Apply and Cancel are always visible. A narrow header gives up things in this order: the options inline, the guess text, the title (short
    form, then none), and the options go into one popover. Tiers by header width: 1150 and over: title, guess, Build, Cancel, checkboxes, popover; 800 to 1150: title,
    guess, Build, Cancel, Options; 640 to 800: short title, Build, Cancel, popover; under 640: Build, Cancel, popover."""
    if A.active():
        s = A.ADJ
        w = header_width(context)
        apply_text = "Build" if s["kind"] == "drop" else "Apply"
        short_title = s["title"].replace("Adjust: ", "")
        guess = SHORT_GUESS.get(s.get("guess_kind") or "built", "guessed")
        rigged = s.get("rigged", 0)
        rigged_text = "%d pieces already rigged: left out" % rigged if rigged else ""
        if w >= 640:
            layout.label(text=s["title"] if w >= 800 else short_title)
        if w >= 800:
            layout.label(text=rigged_text or guess)
        sub = layout.row(align=True)
        sub.scale_x = 1.25 if w >= 800 else 1.0
        sub.operator("bfa_rig.adjust_apply", text=apply_text, icon='CHECKMARK')
        layout.operator("bfa_rig.adjust_cancel", text="Cancel", icon='X')
        if w >= 1150:
            if rigged_text:
                layout.label(text=guess)
            row = layout.row(align=True)
            draw_options(row, context, inline=True)
            layout.popover(panel="BFA_RIG_PT_adjust_options", text="", icon='DOWNARROW_HLT')
        elif w >= 800:
            layout.popover(panel="BFA_RIG_PT_adjust_options", text="Options")
        else:
            layout.popover(panel="BFA_RIG_PT_adjust_options", text="", icon='DOWNARROW_HLT')
    elif A.offer_active():
        layout.label(text="%s built" % A.OFFER["label"])
        layout.operator("bfa_rig.adjust_offer", text="Adjust", icon='TOOL_SETTINGS')
    elif edit_kit(context):
        layout.label(text="Kit rig")
        layout.operator("bfa_rig.adjust_rig", text="Adjust Rig", icon='TOOL_SETTINGS')


def _xform_wrapper(layout, context):
    # review patch: only the adjust mode itself replaces the transform settings. The short offer and the Edit Mode entry are drawn AFTER them, so an artist in
    # Edit Mode on a kit rig keeps orientation, pivot and snapping for the whole Edit Mode session.
    from . import partedit_ui          # BFA #7324: Part Edit mode takes the same place in the header
    if partedit_ui.draw_header(layout, context):
        return
    if A.active():
        draw_block(layout, context)
        return
    _orig_xform[0](layout, context)
    if block_wanted(context):
        layout.separator()
        draw_block(layout, context)


class BFA_RIG_PT_adjust_options(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'HEADER'
    bl_label = "Adjust options"

    def draw(self, context):
        self.layout.ui_units_x = 22
        if not A.active():
            self.layout.label(text="Not adjusting")
            return
        self.layout.label(text=A.ADJ["title"])
        draw_options(self.layout, context)


# --------------------------------------------------------------------------------------------- operators
class _Active:
    @classmethod
    def poll(cls, context):
        return A.active()


class BFA_RIG_OT_adjust_apply(_Active, bpy.types.Operator):
    """Build the part from the handles (a new part), or apply the moved handles to the rig (rebuilds the parts whose handles changed)"""
    bl_idname = "bfa_rig.adjust_apply"
    bl_label = "Build"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        try:
            text = A.apply_session(context)
        except Exception as ex:
            import traceback
            traceback.print_exc()
            self.report({'ERROR'}, "Adjust: %s" % ex)
            return {'CANCELLED'}
        rep = A.ADJ.get("last_report")
        kind = A.ADJ.get("kind")
        label = A.ADJ["parts"][0]["label"] if A.ADJ.get("parts") else ""
        A.end_session(context)
        print("BFA_RIG adjust applied: %s" % text)
        self.report({'INFO'}, text)
        return {'FINISHED'}


class BFA_RIG_OT_adjust_cancel(_Active, bpy.types.Operator):
    """Leave the adjust mode: the scene stays as it was before the drop (or before the re-adjust)"""
    bl_idname = "bfa_rig.adjust_cancel"
    bl_label = "Cancel Adjust"
    bl_options = {'REGISTER'}

    def execute(self, context):
        A.end_session(context)
        self.report({'INFO'}, "Adjust cancelled: nothing changed")
        return {'FINISHED'}


def _part_of_active_bone(rig):
    b = rig.data.bones.active
    if b is not None and "bfa_rig_part" in b:
        for c in rig.data.collections_all:
            if "bfa_rig_id" in c and int(c["bfa_rig_id"]) == int(b["bfa_rig_part"]) and "bfa_rigging_anchors" in c:
                return c.name
    return None


class BFA_RIG_OT_adjust_part(bpy.types.Operator):
    """Show the handles of one part of the kit rig (the part of the active bone, else the first part) and adjust it"""
    bl_idname = "bfa_rig.adjust_part"
    bl_label = "Adjust Part"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return kit_rig(context) is not None and context.mode in {'OBJECT', 'POSE', 'EDIT_ARMATURE'}

    def execute(self, context):
        rig = kit_rig(context)
        name = _part_of_active_bone(rig)
        try:
            parts = A.begin_rig(context, rig, name or next((c.name for c in rig.data.collections_all if "bfa_rigging_anchors" in c), None))
        except Exception as ex:
            self.report({'ERROR'}, "Adjust: %s" % ex)
            return {'CANCELLED'}
        return {'FINISHED'}


class BFA_RIG_OT_adjust_rig(bpy.types.Operator):
    """Show the handles of every part of the kit rig at once: a shared socket moves both parts; Apply rebuilds the parts that changed"""
    bl_idname = "bfa_rig.adjust_rig"
    bl_label = "Adjust Rig"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return kit_rig(context) is not None and context.mode in {'OBJECT', 'POSE', 'EDIT_ARMATURE'}

    def execute(self, context):
        try:
            A.begin_rig(context, kit_rig(context))
        except Exception as ex:
            self.report({'ERROR'}, "Adjust: %s" % ex)
            return {'CANCELLED'}
        return {'FINISHED'}


class BFA_RIG_OT_adjust_offer(bpy.types.Operator):
    """Adjust the part that was just built"""
    bl_idname = "bfa_rig.adjust_offer"
    bl_label = "Adjust"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return A.offer_active()

    def execute(self, context):
        o = dict(A.OFFER)
        rig = bpy.data.objects.get(o.get("rig", ""))
        if rig is None:
            self.report({'WARNING'}, "The rig is gone")
            A.clear_offer()
            return {'CANCELLED'}
        context.view_layer.objects.active = rig
        try:
            A.begin_rig(context, rig, o.get("coll"))
        except Exception as ex:
            self.report({'ERROR'}, "Adjust: %s" % ex)
            return {'CANCELLED'}
        return {'FINISHED'}


class BFA_RIG_OT_adjust_undo(_Active, bpy.types.Operator):
    """Put back the last handle move (the adjust mode keeps its own history; the build underneath is never undone while the mode is on)"""
    bl_idname = "bfa_rig.adjust_undo"
    bl_label = "Undo Handle Move"
    bl_options = set()

    def execute(self, context):
        msg = A.history_undo()
        A.ADJ["last_message"] = msg
        self.report({'INFO'}, msg)
        return {'FINISHED'}


class BFA_RIG_OT_adjust_redo(_Active, bpy.types.Operator):
    """Redo the handle move that Ctrl+Z put back"""
    bl_idname = "bfa_rig.adjust_redo"
    bl_label = "Redo Handle Move"
    bl_options = set()

    def execute(self, context):
        msg = A.history_redo()
        A.ADJ["last_message"] = msg
        self.report({'INFO'}, msg)
        return {'FINISHED'}


class BFA_RIG_OT_adjust_flip(_Active, bpy.types.Operator):
    """Make the other end of the limb the root: the handles take each other's places in reverse order"""
    bl_idname = "bfa_rig.adjust_flip"
    bl_label = "Flip Root End"
    bl_options = {'REGISTER'}

    def execute(self, context):
        A.push_history()
        for p in A.ADJ["parts"]:
            names = p["joint_names"]
            pts = [p["pos"][n].copy() for n in names][::-1]
            for n, v in zip(names, pts):
                if n in p["moved"]:
                    continue                    # an anchor the artist moved is never overwritten by a new guess
                p["pos"][n] = v
            A.sync_part(p)
        A._redraw()
        return {'FINISHED'}


class BFA_RIG_OT_adjust_flip_bend(_Active, bpy.types.Operator):
    """Bend the chain to the other side (the pink arrow shows the side). A part made in Part Edit turns half way round its chain; a shipped part has its middle joints put on the other side of the line from root to tip"""
    bl_idname = "bfa_rig.adjust_flip_bend"
    bl_label = "Flip Bend"
    bl_options = {'REGISTER'}

    def execute(self, context):
        A.push_history()
        for p in A.ADJ["parts"]:
            names = p["joint_names"]
            if len(names) < 3:
                continue
            if p.get("armature_builder") or p.get("rest"):
                p["flip_bend"] = not p.get("flip_bend")
            else:
                a, b = p["pos"][names[0]], p["pos"][names[-1]]
                ax = (b - a)
                if ax.length < 1e-9:
                    continue
                ax = ax.normalized()
                for n in names[1:-1]:
                    if n in p["moved"]:
                        continue
                    q = p["pos"][n] - a
                    perp = q - ax * q.dot(ax)
                    p["pos"][n] = p["pos"][n] - perp * 2.0
            A.sync_part(p)
        A._redraw()
        return {'FINISHED'}


class BFA_RIG_OT_adjust_toggle_object(_Active, bpy.types.Operator):
    """Click an object of the target to take it out of (or put it back into) the objects that get parented to the bones"""
    bl_idname = "bfa_rig.adjust_toggle_object"
    bl_label = "Toggle Object In Adjust"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return A.active() and bool(A.ADJ.get("objs")) and context.area is not None and context.area.type == 'VIEW_3D'

    def invoke(self, context, event):
        win = context.window
        hit = drop.view3d_under_mouse(win, event.mouse_x, event.mouse_y)
        if hit is None:
            return {'PASS_THROUGH'}
        area, region, rv3d = hit
        o, d = drop.RegionView(region, rv3d).ray_at((event.mouse_x - region.x, event.mouse_y - region.y))
        hits = A.placement_hits(context.evaluated_depsgraph_get(), o, d, list(A.ADJ["objs"]))
        if not hits:
            return {'PASS_THROUGH'}
        n = hits[0]["obj"].name
        A.push_history()
        A.ADJ["objs"][n] = not A.ADJ["objs"][n]
        A.ADJ["toggled"] = (n, A.ADJ["objs"][n])
        print("BFA_RIG adjust: object %s %s" % (n, "taken" if A.ADJ["objs"][n] else "left out"))
        A._redraw()
        self.released = False
        context.window_manager.modal_handler_add(self)       # the release and the click that follow the press are eaten too: the click must not also select the object
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        if self.released:
            return {'FINISHED'} if (event.type == 'LEFTMOUSE' and event.value in {'CLICK', 'DOUBLE_CLICK'}) else {'FINISHED', 'PASS_THROUGH'}
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            self.released = True
        return {'RUNNING_MODAL'}


# --------------------------------------------------------------------------------------------- sidebar, tool shelf, menus
class VIEW3D_PT_bfa_rig_adjust(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Rig"
    bl_label = "Adjust"

    def draw(self, context):
        lay = self.layout
        if A.active():
            lay.label(text=A.ADJ["title"])
            lay.operator("bfa_rig.adjust_apply", text="Build" if A.ADJ["kind"] == "drop" else "Apply", icon='CHECKMARK')
            lay.operator("bfa_rig.adjust_cancel", text="Cancel", icon='X')
            draw_options(lay, context)
        else:
            col = lay.column(align=True)
            col.operator("bfa_rig.adjust_part", icon='BONE_DATA')
            col.operator("bfa_rig.adjust_rig", icon='ARMATURE_DATA')
            if kit_rig(context) is None:
                lay.label(text="Select a rig built by the kit")


class _ToolShelfAdjust(bpy.types.Panel):
    """the Bforartists tool shelf (the toolbar tabs): a tab "Rig" with the two adjust operators"""
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'TOOLS'
    bl_category = "Rig"
    bl_label = "Adjust"

    @classmethod
    def poll(cls, context):
        return bool(getattr(context.space_data, "show_toolshelf_tabs", False))

    def draw(self, context):
        col = self.layout.column(align=True)
        if A.active():
            col.operator("bfa_rig.adjust_apply", text="Build" if A.ADJ["kind"] == "drop" else "Apply", icon='CHECKMARK')
            col.operator("bfa_rig.adjust_cancel", text="Cancel", icon='X')
        else:
            col.operator("bfa_rig.adjust_part", icon='BONE_DATA')
            col.operator("bfa_rig.adjust_rig", icon='ARMATURE_DATA')


class VIEW3D_PT_bfa_rig_adjust_tool_object(_ToolShelfAdjust):
    bl_context = "objectmode"
    bl_idname = "VIEW3D_PT_bfa_rig_adjust_tool_object"


class VIEW3D_PT_bfa_rig_adjust_tool_pose(_ToolShelfAdjust):
    bl_context = "posemode"
    bl_idname = "VIEW3D_PT_bfa_rig_adjust_tool_pose"


class VIEW3D_PT_bfa_rig_adjust_tool_edit(_ToolShelfAdjust):
    bl_context = "armature_edit"
    bl_idname = "VIEW3D_PT_bfa_rig_adjust_tool_edit"


def _menu_entries(self, context):
    if kit_rig(context) is not None or A.active():
        self.layout.separator()
        self.layout.operator("bfa_rig.adjust_part", icon='BONE_DATA')
        self.layout.operator("bfa_rig.adjust_rig", icon='ARMATURE_DATA')


_MENUS = ("VIEW3D_MT_object", "VIEW3D_MT_pose", "VIEW3D_MT_edit_armature")
_keymaps = []

classes = (BFA_RIG_PT_adjust_options, BFA_RIG_OT_adjust_apply, BFA_RIG_OT_adjust_cancel, BFA_RIG_OT_adjust_part, BFA_RIG_OT_adjust_rig, BFA_RIG_OT_adjust_offer,
           BFA_RIG_OT_adjust_flip, BFA_RIG_OT_adjust_flip_bend, BFA_RIG_OT_adjust_undo, BFA_RIG_OT_adjust_redo, BFA_RIG_OT_adjust_toggle_object, VIEW3D_PT_bfa_rig_adjust, VIEW3D_PT_bfa_rig_adjust_tool_object, VIEW3D_PT_bfa_rig_adjust_tool_pose,
           VIEW3D_PT_bfa_rig_adjust_tool_edit)


@bpy.app.handlers.persistent
def _alive_handler(*_a):
    A.check_alive()


def register():
    A.register()
    for h in (bpy.app.handlers.undo_post, bpy.app.handlers.redo_post, bpy.app.handlers.load_post):
        if _alive_handler not in h:
            h.append(_alive_handler)
    for c in classes:
        bpy.utils.register_class(c)
    hdr = bpy.types.VIEW3D_HT_header
    orig = getattr(hdr, "draw_xform_template", None)
    if _orig_xform[0] is None and orig is not None:
        _orig_xform[0] = orig
        hdr.draw_xform_template = staticmethod(_xform_wrapper)
    elif orig is None:
        # a weekly merge may rename the method: the add-on still registers; the header block is missing, the sidebar and tool shelf panels and the menus stay
        print("BFA_RIG: VIEW3D_HT_header.draw_xform_template is missing: no header block, use the Adjust panel of the Rig tab (sidebar mode only)")
    for m in _MENUS:
        cls = getattr(bpy.types, m, None)
        if cls is not None:
            cls.append(_menu_entries)
    wm = bpy.context.window_manager
    kc = wm.keyconfigs.addon if wm is not None and wm.keyconfigs else None
    if kc is not None:
        km = kc.keymaps.new(name="3D View", space_type='VIEW_3D')
        kmi = km.keymap_items.new("bfa_rig.adjust_toggle_object", 'LEFTMOUSE', 'PRESS')
        _keymaps.append((km, kmi))
        kmi = km.keymap_items.new("bfa_rig.adjust_cancel", 'ESC', 'PRESS')
        _keymaps.append((km, kmi))
        kmi = km.keymap_items.new("bfa_rig.adjust_apply", 'RET', 'PRESS')
        _keymaps.append((km, kmi))
        # Ctrl+Z while the mode is on puts back the last handle move, in the viewport and everywhere else in the window (the Screen keymap holds the file's undo)
        for kmap in (km, kc.keymaps.new(name="Screen", space_type='EMPTY')):
            _keymaps.append((kmap, kmap.keymap_items.new("bfa_rig.adjust_undo", 'Z', 'PRESS', ctrl=True)))
            _keymaps.append((kmap, kmap.keymap_items.new("bfa_rig.adjust_redo", 'Z', 'PRESS', ctrl=True, shift=True)))


def unregister():
    for h in (bpy.app.handlers.undo_post, bpy.app.handlers.redo_post, bpy.app.handlers.load_post):
        if _alive_handler in h:
            h.remove(_alive_handler)
    for km, kmi in _keymaps:
        try:
            km.keymap_items.remove(kmi)
        except Exception:
            pass
    _keymaps.clear()
    for m in _MENUS:
        cls = getattr(bpy.types, m, None)
        if cls is not None:
            try:
                cls.remove(_menu_entries)
            except Exception:
                pass
    if _orig_xform[0] is not None:
        bpy.types.VIEW3D_HT_header.draw_xform_template = staticmethod(_orig_xform[0])
        _orig_xform[0] = None
    for c in reversed(classes):
        try:
            bpy.utils.unregister_class(c)
        except RuntimeError:
            pass
    A.unregister()
