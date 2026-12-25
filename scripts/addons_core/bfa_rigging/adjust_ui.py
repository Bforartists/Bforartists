# SPDX-License-Identifier: GPL-2.0-or-later
"""The adjust mode's UI (research prototype, #7288): the block in the centre of the 3D View header, the operators, the sidebar and tool shelf panels, the menu entries and
the keymap. The session, handles and build logic are in adjust.py.

The block (#7382): the state and the confirm buttons of the adjust mode, and the short offer after a drop, are drawn at the end of the tool settings bar (entry.draw_tool_header
appends them to VIEW3D_HT_tool_header). Up to #7324 the block replaced the transform settings in the 3D View header by wrapping a static method of the interface script; that
wrap is gone, the transform settings are always drawn as Bforartists draws them.
"""
import json
import bpy
from . import adjust as A
from . import drop

WIDE_HEADER = 1150        # a 3D View header at least this wide (px) shows the options inline, a narrower one puts them in a popover


def kit_rig(context):
    ob = context.object
    if ob is not None and ob.type == 'ARMATURE' and ob.data.get("bfa_rigging_kit"):
        return ob
    return None


def edit_kit(context):
    return context.mode == 'EDIT_ARMATURE' and kit_rig(context) is not None


def built_part_active(context):
    """Edit Mode with a bone of a built armature asset active: the tool settings bar then offers Adjust"""
    return edit_kit(context) and _part_of_active_bone(context.object) is not None


# --------------------------------------------------------------------------------------------- the block
def _wrapped(layout, text, width=46):
    """a long sentence as several labels (a label does not wrap by itself and the popover is narrow)"""
    import textwrap
    for line in textwrap.wrap(text, width):
        layout.label(text=line)


def draw_options(layout, context, inline=False):
    wm = context.window_manager
    s = A.ADJ
    if s.get("flat_model") is not None:          # BFA #7394 - a flat limb has its own options
        draw_flat_options(layout, context, inline)
        return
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
            _wrapped(layout, "%d pieces already rigged by another armature asset of the kit: left out (click a piece to take it)" % s["rigged"])


# BFA #7394 - flat limbs: the pieces per segment, the question, how to correct, and the question about existing parents
def draw_flat_options(layout, context, inline=False):
    from . import flat_ui
    wm = context.window_manager
    layout.prop(wm, "bfa_rig_adj_parent", text="Attach pieces" if inline else "Attach pieces to bones")
    layout.operator("bfa_rig.adjust_flip", text="" if inline else "Flip root end", icon='ARROW_LEFTRIGHT')
    layout.operator("bfa_rig.adjust_flip_bend", text="" if inline else "Flip bend", icon='UV_SYNC_SELECT')
    many = len(A.ADJ["parts"]) > 1
    if many:
        layout.operator("bfa_rig.adjust_remove_limb", text="" if inline else "Remove %s" % A.ADJ["parts"][A.ADJ["sel"]]["label"], icon='REMOVE')
    if not inline:
        layout.label(text=flat_ui.legend())
        _wrapped(layout, "Click a piece: in or out. Shift+click: next segment. Drag a handle to move a joint. F: flip root end.")
        _wrapped(layout, "Drag another asset to add a limb; one Build builds all." + (" Click a limb to work on it. Shift+click takes a piece of another limb. X: remove." if many else ""))


def draw_confirm(layout, context, apply_text="Build"):
    """Build and Cancel; while the question about old parents is open, Replace, Keep and Cancel"""
    if A.ADJ.get("ask_parent"):
        layout.operator("bfa_rig.adjust_apply", text="Replace", icon='CHECKMARK').parents = 'REPLACE'
        layout.operator("bfa_rig.adjust_apply", text="Keep", icon='PINNED').parents = 'KEEP'
    else:
        sub = layout.column() if layout.direction == 'VERTICAL' else layout.row()
        if A.ADJ.get("flat_model") is not None:
            from . import flat_ui
            sub.enabled = flat_ui.blocked() is None
            if len(A.ADJ["parts"]) > 1:
                apply_text = "Build %d" % len(A.ADJ["parts"])          # BFA #7394
        sub.operator("bfa_rig.adjust_apply", text=apply_text, icon='CHECKMARK').parents = 'ASK'
    layout.operator("bfa_rig.adjust_cancel", text="Cancel", icon='X')          # with several flat limbs: drops them all


def parent_line():
    """the question about old parents, with what Keep does to the limb (said before Build, not after)"""
    from . import flat_ui
    q = flat_ui.parent_questions()
    if not q:
        return "Replace the parents? Kept pieces will not follow"
    return "Replace %d parent%s? Kept pieces will not follow" % (len(q), "" if len(q) == 1 else "s")


def draw_flat_block(layout, context):
    from . import flat_ui
    w = header_width(context)
    s = A.ADJ
    n, name = len(s["parts"]), s["title"].replace("Adjust: ", "")
    which = "%s (%d of %d)" % (name, s["sel"] + 1, n) if n > 1 else name          # BFA #7394 - the bar names the active limb
    if s.get("ask_parent"):
        layout.label(text=parent_line(), icon='QUESTION')
    else:
        why = flat_ui.blocked()
        m = flat_ui.model()
        if why:
            layout.label(text=why, icon='QUESTION')
        elif m.get("apart") and not set(m["apart"]) & set(m["chosen"]):          # BFA #7394 - said, not left out silently
            layout.label(text=flat_ui.APART[0].upper() + flat_ui.APART[1:], icon='INFO')
        else:
            if w >= 800:
                layout.label(text=which + ":  " + flat_ui.legend())
            else:
                layout.label(text=which if n > 1 and w >= 500 else flat_ui.legend())
    draw_confirm(layout, context)
    if w >= 1150:
        row = layout.row(align=True)
        draw_flat_options(row, context, inline=True)
    layout.popover(panel="BFA_RIG_PT_adjust_options", text="", icon='DOWNARROW_HLT')


SHORT_GUESS = {"tree": "from the object tree", "group": "from the group", "shape": "from the shape: check", "default": "default shape: check", "mesh": "from the mesh",
               "socket": "from a socket", "built": "as built"}


def header_width(context):
    """width of the header region in UI-scale-free units (the layout grows with the UI scale: 1.25 needs 25 % more pixels for the same block)"""
    try:
        return context.region.width / max(0.5, context.preferences.view.ui_scale)
    except Exception:
        return 1000.0


def draw_block(layout, context):
    """the block: the adjust mode's state, how the joints were guessed (plain words), Build / Apply, Cancel and the options; or the offer; or, in Edit Mode with a bone of
    a built asset active, Adjust. #7382: Adjust is offered here AND in the sidebar, tool shelf and menu, so that the two places can be compared by hand; one is to be
    chosen afterwards.
    BFA #7288: Build / Apply and Cancel are always visible. A narrow header gives up things in this order: the options inline, the guess text, the title (short
    form, then none), and the options go into one popover. Tiers by header width: 1150 and over: title, guess, Build, Cancel, checkboxes, popover; 800 to 1150: title,
    guess, Build, Cancel, Options; 640 to 800: short title, Build, Cancel, popover; under 640: Build, Cancel, popover."""
    if A.active() and A.ADJ.get("flat_model") is not None:          # BFA #7394
        draw_flat_block(layout, context)
    elif A.active():
        s = A.ADJ
        w = header_width(context)
        apply_text = "Build" if s["kind"] == "drop" else "Apply"
        short_title = s["title"].replace("Adjust: ", "")
        guess = SHORT_GUESS.get(s.get("guess_kind") or "built", "guessed")
        rigged = s.get("rigged", 0)
        rigged_text = "%d pieces already rigged: left out" % rigged if rigged else ""
        if w >= 640:
            layout.label(text=s["title"] if w >= 800 else short_title)
        note = s.get("bias_note") or ""
        if w >= 800:
            layout.label(text=rigged_text or note or guess)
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
    elif built_part_active(context):
        layout.operator("bfa_rig.adjust_part", text="Adjust", icon='TOOL_SETTINGS')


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
    """Build the armature asset from the handles (a new one), or apply the moved handles to the rig (rebuilds the assets whose handles changed)"""
    bl_idname = "bfa_rig.adjust_apply"
    bl_label = "Build"
    bl_options = {'REGISTER', 'UNDO'}
    # BFA #7394 - flat pieces that have a parent already: asked once per build
    parents: bpy.props.EnumProperty(items=[('ASK', "Ask", ""), ('REPLACE', "Replace", ""), ('KEEP', "Keep", "")], default='ASK', options={'HIDDEN', 'SKIP_SAVE'})

    def execute(self, context):
        if A.ADJ.get("flat_model") is not None:          # BFA #7394
            from . import flat_ui
            why = flat_ui.blocked()
            if why:
                self.report({'WARNING'}, why)
                return {'CANCELLED'}
            if self.parents == 'ASK' and flat_ui.parent_questions():
                A.ADJ["ask_parent"] = True
                A._redraw()
                self.report({'INFO'}, parent_line() + ": Replace, Keep or Cancel")
                return {'CANCELLED'}
            A.ADJ["replace_parents"] = self.parents != 'KEEP'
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
    """the built asset the active bone belongs to (its collection's name), or None. In Edit Mode the active bone is the edit bone: data.bones still holds the one from
    before Edit Mode was entered."""
    b = rig.data.edit_bones.active if rig.mode == 'EDIT' else rig.data.bones.active
    if b is None:
        return None
    for c in rig.data.collections_all:
        if "bfa_rigging_anchors" in c and b.name in json.loads(c.get("bfa_rigging_bones", "[]")):          # every bone the build made, deform bones too
            return c.name
    if "bfa_rig_part" in b:
        for c in rig.data.collections_all:
            if "bfa_rig_id" in c and int(c["bfa_rig_id"]) == int(b["bfa_rig_part"]) and "bfa_rigging_anchors" in c:
                return c.name
    return None


class BFA_RIG_OT_adjust_remove_limb(bpy.types.Operator):
    """Take the active limb out of the adjust mode; its pieces are free again. The other limbs stay (Ctrl+Z brings it back)"""
    bl_idname = "bfa_rig.adjust_remove_limb"
    bl_label = "Remove Limb"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return A.active() and A.ADJ.get("flat_model") is not None and len(A.ADJ["parts"]) > 1

    def execute(self, context):
        from . import flat_ui
        self.report({'INFO'}, "%s removed from this Build" % flat_ui.remove_limb())
        return {'FINISHED'}


class BFA_RIG_OT_adjust_part(bpy.types.Operator):
    """Show the handles of one armature asset of the kit rig (that of the active bone, else the first) and adjust it"""
    bl_idname = "bfa_rig.adjust_part"
    bl_label = "Adjust Armature Asset"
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
    """Show the handles of every armature asset of the kit rig at once: a shared socket moves both; Apply rebuilds the ones that changed"""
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
    """Adjust the armature asset that was just built"""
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
        if A.ADJ.get("flat_model") is not None:          # BFA #7394 - the pieces turn round with the joints
            from . import flat_ui
            flat_ui.flip()
            return {'FINISHED'}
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
    """Bend the chain to the other side (the pink arrow shows the side). An asset made in Asset Edit Mode turns half way round its chain; a shipped asset has its middle joints put on the other side of the line from root to tip"""
    bl_idname = "bfa_rig.adjust_flip_bend"
    bl_label = "Flip Bend"
    bl_options = {'REGISTER'}

    def execute(self, context):
        A.push_history()
        flat = A.ADJ.get("flat_model") is not None          # BFA #7394 - several flat limbs: the active one
        for p in ([A.ADJ["parts"][A.ADJ["sel"]]] if flat else A.ADJ["parts"]):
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
        return A.active() and bool(A.ADJ.get("objs") or A.ADJ.get("flat_model")) and context.area is not None and context.area.type == 'VIEW_3D'          # BFA #7394

    def invoke(self, context, event):
        win = context.window
        hit = drop.view3d_under_mouse(win, event.mouse_x, event.mouse_y)
        if hit is None:
            return {'PASS_THROUGH'}
        area, region, rv3d = hit
        o, d = drop.RegionView(region, rv3d).ray_at((event.mouse_x - region.x, event.mouse_y - region.y))
        if A.ADJ.get("flat_model") is not None:          # BFA #7394 - flat: in or out of the limb, next segment (Shift), or the place of an unclear joint
            from . import flat_ui
            if flat_ui.click(context, o, d, shift=event.shift) is None:
                return {'PASS_THROUGH'}
            self.released = False
            context.window_manager.modal_handler_add(self)
            return {'RUNNING_MODAL'}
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
            if A.ADJ.get("flat_model") is not None:          # BFA #7394
                from . import flat_ui
                why = parent_line() if A.ADJ.get("ask_parent") else flat_ui.blocked()
                if why:
                    _wrapped(lay, why)
            draw_confirm(lay.column(), context, "Build" if A.ADJ["kind"] == "drop" else "Apply")          # BFA #7394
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
            draw_confirm(col, context, "Build" if A.ADJ["kind"] == "drop" else "Apply")          # BFA #7394
        else:
            col.operator("bfa_rig.adjust_part", text="Asset", icon='BONE_DATA')          # under the "Adjust" heading; longer labels are cut off in the tool shelf
            col.operator("bfa_rig.adjust_rig", text="Rig", icon='ARMATURE_DATA')


class VIEW3D_PT_bfa_rig_adjust_tool_object(_ToolShelfAdjust):
    bl_context = "objectmode"
    bl_idname = "VIEW3D_PT_bfa_rig_adjust_tool_object"


class VIEW3D_PT_bfa_rig_adjust_tool_pose(_ToolShelfAdjust):
    bl_context = "posemode"
    bl_idname = "VIEW3D_PT_bfa_rig_adjust_tool_pose"


class VIEW3D_PT_bfa_rig_adjust_tool_edit(_ToolShelfAdjust):
    bl_context = "armature_edit"
    bl_idname = "VIEW3D_PT_bfa_rig_adjust_tool_edit"


_keymaps = []

classes = (BFA_RIG_PT_adjust_options, BFA_RIG_OT_adjust_apply, BFA_RIG_OT_adjust_cancel, BFA_RIG_OT_adjust_part, BFA_RIG_OT_adjust_rig, BFA_RIG_OT_adjust_offer,
           BFA_RIG_OT_adjust_remove_limb, BFA_RIG_OT_adjust_flip, BFA_RIG_OT_adjust_flip_bend, BFA_RIG_OT_adjust_undo, BFA_RIG_OT_adjust_redo, BFA_RIG_OT_adjust_toggle_object, VIEW3D_PT_bfa_rig_adjust, VIEW3D_PT_bfa_rig_adjust_tool_object, VIEW3D_PT_bfa_rig_adjust_tool_pose,
           VIEW3D_PT_bfa_rig_adjust_tool_edit)


@bpy.app.handlers.persistent
def _alive_handler(*_a):
    A.check_alive()


@bpy.app.handlers.persistent
def _leave_handler(*_a):
    """BFA #7394 - another file is opened, or this one again: the session belongs to the data that is going away (objects of the same names kept it on screen)"""
    A.end_session(quiet=True)


@bpy.app.handlers.persistent
def _save_handler(*_a):
    """BFA #7394 - the header menus the session collapsed are the artist's setting and are saved with the file: put them back for the save (the timer collapses them again)"""
    A._menus_restore_all()


def register():
    A.register()
    for h in (bpy.app.handlers.undo_post, bpy.app.handlers.redo_post, bpy.app.handlers.load_post):
        if _alive_handler not in h:
            h.append(_alive_handler)
    for h, fn in ((bpy.app.handlers.load_pre, _leave_handler), (bpy.app.handlers.save_pre, _save_handler)):          # BFA #7394
        if fn not in h:
            h.append(fn)
    for c in classes:
        bpy.utils.register_class(c)
    wm = bpy.context.window_manager
    kc = wm.keyconfigs.addon if wm is not None and wm.keyconfigs else None
    if kc is not None:
        km = kc.keymaps.new(name="3D View", space_type='VIEW_3D')
        kmi = km.keymap_items.new("bfa_rig.adjust_toggle_object", 'LEFTMOUSE', 'PRESS')
        _keymaps.append((km, kmi))
        kmi = km.keymap_items.new("bfa_rig.adjust_toggle_object", 'LEFTMOUSE', 'PRESS', shift=True)          # BFA #7394 - next segment
        _keymaps.append((km, kmi))
        kmi = km.keymap_items.new("bfa_rig.adjust_flip", 'F', 'PRESS')          # BFA #7394 - flip the root end (only while adjusting)
        _keymaps.append((km, kmi))
        kmi = km.keymap_items.new("bfa_rig.adjust_remove_limb", 'X', 'PRESS')          # BFA #7394 - only with several flat limbs, else X goes on to Blender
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
    for h, fn in ((bpy.app.handlers.load_pre, _leave_handler), (bpy.app.handlers.save_pre, _save_handler)):          # BFA #7394
        if fn in h:
            h.remove(fn)
    for km, kmi in _keymaps:
        try:
            km.keymap_items.remove(kmi)
        except Exception:
            pass
    _keymaps.clear()
    for c in reversed(classes):
        try:
            bpy.utils.unregister_class(c)
        except RuntimeError:
            pass
    A.unregister()
