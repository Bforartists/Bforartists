# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7405: the operators of the two armature asset tools and their panels.

  tool shelf (tab Rig)   one panel per tool with its operators, Armature Edit Mode only
  tool settings bar      the active asset's name and the same operators as shorthand; Snap and the flips by the mirror button; the options in the stock Options popover
  sidebar (tab Rig)      properties only, while the matching tool is active: the selected asset and the next drop; the asset being made and the assets of this armature
  Armature menu          the two tools and the active one's operators (sub-menu Armature Asset)
Nothing is reachable from only one of them. The handles are in editor.py, the drawing in overlay.py, the session in adjust.py.
"""
import json

import bpy
from bpy.props import BoolProperty, EnumProperty

from .heard import Heard
from . import adjust as A
from . import mirror


# --------------------------------------------------------------------------------------------- state
def tool_on(context):
    from . import tool
    return tool.tool_on(context)


def here(context):
    """the build tool is active on the armature whose assets have handles"""
    from . import tool
    return tool.build_on(context) and tool.session_here(context)


def editor_active():
    """the make tool is at work (guided steps or asset details); with the build tool active they are only suspended"""
    from . import tool
    return tool.making(bpy.context)


def parent_line():
    """the question about old parents, with what Keep does to the limb (said before Build, not after)"""
    from . import flat_ui
    q = flat_ui.parent_questions()
    if not q:
        return "Replace the parents? Kept pieces will not follow"
    return "Replace %d parent%s? Kept pieces will not follow" % (len(q), "" if len(q) == 1 else "s")


def _wrapped(layout, text, width=44):
    import textwrap
    for line in textwrap.wrap(text, width):
        layout.label(text=line)


# --------------------------------------------------------------------------------------------- operators
class _Session:
    @classmethod
    def poll(cls, context):
        return A.active() and here(context) and not editor_active()


class BFA_RIG_OT_adjust_apply(Heard, bpy.types.Operator):
    """Build the waiting armature assets, and rebuild the built ones whose handles were moved"""
    bl_idname = "bfa_rig.adjust_apply"
    bl_label = "Build"
    bl_options = {'REGISTER'}          # the undo step is taken by tool.file_step
    # BFA #7394 - flat pieces that have a parent already: asked once per build
    parents: EnumProperty(items=[('ASK', "Ask", ""), ('REPLACE', "Replace", ""), ('KEEP', "Keep", "")], default='ASK', options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return _Session.poll(context) and bool(A.pending())

    def execute(self, context):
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
        from . import tool
        from . import testdrop
        try:          # BFA #7405: Build stays in Edit Mode and hands over to the Tweak tool; a test drop keeps the build tool, its Back button is there
            text = tool.file_step(context, "Build", lambda: A.apply(context), tweak=not testdrop.info(context.edit_object))
        except Exception as ex:
            from . import restore
            self.report({'ERROR'}, "Armature Asset: %s" % restore.plain_error(ex))          # BFA #7382: a sentence; the traceback goes to the console
            return {'CANCELLED'}
        print("BFA_RIG built: %s" % text)
        self.report({'INFO'}, text + ". Ctrl+Z: back to the waiting assets")
        return {'FINISHED'}


class BFA_RIG_OT_adjust_cancel(Heard, bpy.types.Operator):
    """Give up what is not built: waiting assets go, moved handles go back (asks first when more than one waits). Ctrl+Z brings it back"""
    bl_idname = "bfa_rig.adjust_cancel"
    bl_label = "Cancel"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return _Session.poll(context) and (bool(A.pending()) or bool(A.ADJ.get("ask_parent")))

    def invoke(self, context, event):
        n = len(A.pending())
        if n > 1 and not A.ADJ.get("ask_parent"):          # BFA #7405: several assets' worth of work is not dropped by one click
            return context.window_manager.invoke_confirm(self, event, title="Cancel All", message="Give up the %d assets that are not built? Ctrl+Z brings them back" % n,
                                                         confirm_text="Cancel All", icon='WARNING')
        return self.execute(context)

    def execute(self, context):
        if A.ADJ.get("ask_parent"):
            A.ADJ["ask_parent"] = False
            A._redraw()
            return {'FINISHED'}
        n = A.cancel()
        self.report({'INFO'}, "Cancelled: %d not built (Ctrl+Z brings them back)" % n)
        print("BFA_RIG cancelled: %d" % n)
        return {'FINISHED'}


class BFA_RIG_OT_asset_goto(Heard, bpy.types.Operator):
    """Edit the armature whose assets wait for Build"""
    bl_idname = "bfa_rig.asset_goto"
    bl_label = "Go to Armature"
    bl_options = {'REGISTER', 'UNDO'}
    cancel: BoolProperty(options={'SKIP_SAVE'})          # go there and give the waiting assets up

    @classmethod
    def poll(cls, context):
        return bool(A.pending()) and A.rig_of() is not None and A.rig_of().name in context.view_layer.objects

    def invoke(self, context, event):
        if self.cancel:
            return context.window_manager.invoke_confirm(self, event, title="Cancel All", message="Give up the assets that wait on %s?" % A.rig_of().name, confirm_text="Cancel All", icon='WARNING')
        return self.execute(context)

    def execute(self, context):
        from . import tool
        rig = A.rig_of()
        tool.ensure(context, rig)
        tool.sync(force=True)
        if self.cancel:
            A.cancel()
            tool.sync(force=True)
        return {'FINISHED'}


class BFA_RIG_OT_adjust_undo(bpy.types.Operator):
    """Put back the last handle step (the tool keeps its own history while something waits for Build)"""
    bl_idname = "bfa_rig.adjust_undo"
    bl_label = "Undo Handle Step"

    @classmethod
    def poll(cls, context):
        return here(context) and bool(A.ADJ.get("undo"))

    def execute(self, context):
        self.report({'INFO'}, A.history_undo())
        return {'FINISHED'}


class BFA_RIG_OT_adjust_redo(bpy.types.Operator):
    """Redo the handle step that was put back"""
    bl_idname = "bfa_rig.adjust_redo"
    bl_label = "Redo Handle Step"

    @classmethod
    def poll(cls, context):
        return here(context) and bool(A.ADJ.get("redo"))

    def execute(self, context):
        self.report({'INFO'}, A.history_redo())
        return {'FINISHED'}


class BFA_RIG_OT_adjust_flip(bpy.types.Operator):
    """Make the other end of the limb the root: the handles take each other's places in reverse order"""
    bl_idname = "bfa_rig.adjust_flip"
    bl_label = "Flip Root End"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        p = A.current()
        return _Session.poll(context) and p is not None and p["kind"] == "new"

    def execute(self, context):
        p = A.current()
        if p.get("model") is not None:          # BFA #7394 - the pieces turn round with the joints
            from . import flat_ui
            flat_ui.flip()
            return {'FINISHED'}
        A.push_history()
        names = p["joint_names"]
        pts = [p["pos"][n].copy() for n in names][::-1]
        for n, v in zip(names, pts):
            if n not in p["moved"]:          # an anchor the artist moved is never overwritten by a new guess
                p["pos"][n] = v
        A.sync_part(p)
        A._redraw()
        return {'FINISHED'}


class BFA_RIG_OT_adjust_flip_bend(bpy.types.Operator):
    """Bend the chain to the other side (the pink arrow shows the side)"""
    bl_idname = "bfa_rig.adjust_flip_bend"
    bl_label = "Flip Bend"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        p = A.current()
        return _Session.poll(context) and p is not None and len(p["joint_names"]) >= 3

    def execute(self, context):
        A.push_history()
        p = A.current()
        names = p["joint_names"]
        if p.get("armature_builder") or p.get("rest"):
            p["flip_bend"] = not p.get("flip_bend")
        else:
            # BFA #7405 (review): of an arm or a leg only the elbow or knee changes sides, across the line from the root to the wrist or ankle, as the bend arrow shows it. Across the line
            # to the last joint (the toe, the finger tips) the ankle went along and left the foot by its own length
            if p["variant"] in ("arm", "leg"):
                names = names[:3]
            a, b = p["pos"][names[0]].copy(), p["pos"][names[-1]].copy()
            ax = b - a
            if ax.length > 1e-9:
                ax = ax.normalized()
                for n in names[1:-1]:
                    q = p["pos"][n] - a
                    A.move_anchor(p["uid"], n, p["pos"][n] - (q - ax * q.dot(ax)) * 2.0)
        A.sync_part(p)
        q = mirror.twin_of(p)
        if q is not None and mirror.on():
            q["flip_bend"] = p.get("flip_bend")
            A.sync_part(q)
        A._redraw()
        return {'FINISHED'}


def _next_asset():
    """BFA #7405: after a removal the next asset is the active one, so that X goes on working"""
    if A.current() is None and A.parts():
        A.select(A.parts()[-1]["uid"])


class BFA_RIG_OT_asset_remove(Heard, bpy.types.Operator):
    """Remove the active armature asset (with X-Axis Mirror on, its other side too)"""
    bl_idname = "bfa_rig.asset_remove"
    bl_label = "Remove"
    bl_options = {'REGISTER'}          # the undo step is taken by tool.file_step

    @classmethod
    def poll(cls, context):
        return _Session.poll(context) and A.current() is not None

    def execute(self, context):
        p = A.current()
        if p["kind"] == "new":
            self.report({'INFO'}, "%s removed (Ctrl+Z brings it back)" % A.remove_new(p["uid"]))
            _next_asset()
            A._redraw()
            return {'FINISHED'}
        names = [p["coll"]]
        q = mirror.twin_of(p)
        if q is not None and q["kind"] == "built" and mirror.on():
            names.append(q["coll"])
        elif q is not None and q["kind"] == "new" and mirror.on():
            A.ADJ["parts"] = [x for x in A.parts() if x is not q]
        from . import tool
        rig = A.rig_of()
        try:
            done = tool.file_step(context, "Remove Armature Asset", lambda: mirror.remove_built(context, rig, names))
        except Exception as ex:
            from . import restore
            self.report({'ERROR'}, "Armature Asset: %s" % restore.plain_error(ex))          # BFA #7405
            return {'CANCELLED'}
        A.ADJ["sel"], A.ADJ["flat_model"] = None, None
        A.ADJ["selected"] = set()
        A.sync_built(context, rig)
        _next_asset()
        self.report({'INFO'}, "Removed %s" % " and ".join(done))
        print("BFA_RIG removed: %s" % ", ".join(done))
        return {'FINISHED'}


class BFA_RIG_OT_asset_mirror(bpy.types.Operator):
    """Put the active armature asset on the other side too: mirrored across the armature's middle, a flat character across its own. It waits for Build like a drop"""
    bl_idname = "bfa_rig.asset_mirror"
    bl_label = "Mirror to Other Side"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        if not (_Session.poll(context) and A.current() is not None):
            return False
        if mirror.twin_of(A.current()) is not None:          # BFA #7405: greyed, with the reason in the tooltip
            cls.poll_message_set("This asset has its other side already")
            return False
        return True

    def execute(self, context):
        p = A.current()
        rig = A.rig_of()
        if mirror.twin_of(p) is not None:
            self.report({'WARNING'}, "%s has its other side already" % p["label"])
            return {'CANCELLED'}
        A.push_history()
        q, note = mirror.partner_for(context, rig, p)
        if q is None:
            A.drop_history()
            self.report({'WARNING'}, note[:1].upper() + note[1:] if note else "%s has no other side" % p["label"])
            print("BFA_RIG mirror: nothing (%s)" % note)
            return {'CANCELLED'}
        A.ADJ["parts"].append(q)
        A.ADJ["snap"] = sorted(set(A.ADJ.get("snap", [])) | set(q.get("objs", {})))
        A.compute_links()
        A._redraw()
        self.report({'INFO'}, "%s: check it, then Build" % note)
        print("BFA_RIG mirror: %s" % note)
        return {'FINISHED'}


class BFA_RIG_OT_asset_adjust(bpy.types.Operator):
    """Pick Build Rig from Assets and work on the asset of the active bone"""
    bl_idname = "bfa_rig.asset_adjust"
    bl_label = "Adjust"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_ARMATURE' and A.has_assets(context.edit_object) and not editor_active()

    def execute(self, context):
        from . import tool
        rig = context.edit_object
        rig.update_from_editmode()
        name = A._asset_of_active_bone(rig)
        if not tool.build_on(context):
            tool.activate(context)
        else:
            tool.sync(force=True)
        p = next((q for q in A.parts() if q.get("coll") == name), None) or A.current() or (A.parts()[0] if A.parts() else None)
        if p is None:
            return {'CANCELLED'}
        A.select(p["uid"])
        return {'FINISHED'}


class BFA_RIG_OT_tool_toggle(bpy.types.Operator):
    """Build Rig from Assets: drag assets from the shelf onto your model, adjust their handles, Build (click again for the Select tool)"""
    bl_idname = "bfa_rig.tool_toggle"
    bl_label = "Build Rig from Assets"

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_ARMATURE'

    def execute(self, context):
        from . import tool, entry
        if tool.build_on(context):
            bpy.ops.wm.tool_set_by_id(name="builtin.select_box")
            tool.sync()
        else:
            tool.activate(context)
            entry.show_shelf(context)
        return {'FINISHED'}


class BFA_RIG_OT_make_toggle(bpy.types.Operator):
    """Make Armature Asset: turn bones of your own into an asset for the shelf (click again for the Select tool)"""
    bl_idname = "bfa_rig.make_toggle"
    bl_label = "Make Armature Asset"

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_ARMATURE'

    def execute(self, context):
        from . import tool
        if tool.make_on(context):
            bpy.ops.wm.tool_set_by_id(name="builtin.select_box")
            tool.sync()
        else:
            tool.activate(context, tool.MAKE_ID)
        return {'FINISHED'}


class BFA_RIG_OT_make_asset(Heard, bpy.types.Operator):
    """Make an armature asset of your own from the selected bones: answer where it bends"""
    bl_idname = "bfa_rig.make_asset"
    bl_label = "Start New Asset from Selected Bones"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        if not (context.mode == 'EDIT_ARMATURE' and not editor_active()):
            return False
        if not any(b.select for b in context.edit_object.data.edit_bones):          # BFA #7405: said, not guessed: it took every bone when none was selected
            cls.poll_message_set("Select the bones you want to make an asset of")
            return False
        return True

    def execute(self, context):
        from . import tool, wizard
        rig = context.edit_object
        if A.pending():
            self.report({'WARNING'}, "Assets wait for Build on this armature: Build or Cancel them first (Build Rig from Assets)")
            return {'CANCELLED'}
        subset = [b.name for b in rig.data.edit_bones if b.select]
        if len(subset) == len(rig.data.edit_bones):
            subset = []
        if not tool.make_on(context):
            tool.activate(context, tool.MAKE_ID)
        try:
            wizard.begin(context, rig, subset=subset)
        except Exception as ex:
            from . import restore
            self.report({'ERROR'}, "Armature Asset: %s" % restore.plain_error(ex))          # BFA #7382: a sentence; the traceback goes to the console
            return {'CANCELLED'}
        return {'FINISHED'}


class BFA_RIG_OT_snap_toggle(bpy.types.Operator):
    """Snap handles while they are dragged"""
    bl_idname = "bfa_rig.snap_toggle"
    bl_label = "Snap"
    bl_options = {'REGISTER'}

    @classmethod
    def description(cls, context, properties):          # BFA #7405: what Ctrl does depends on the toggle, so the tooltip is made when asked for
        on = context.scene.bfa_rig_snap
        what = "the program's own snap targets, its magnet is on" if context.scene.tool_settings.use_snap else "sockets, joints and the middle of the mesh. The program's magnet adds its own snap targets"
        return "Snap dragged handles: %s. Hold Ctrl while dragging to %s.\nSnaps to %s" % ("on" if on else "off", "move freely" if on else "snap", what)

    @classmethod
    def poll(cls, context):
        from . import tool
        return tool.build_on(context)

    def execute(self, context):
        context.scene.bfa_rig_snap = not context.scene.bfa_rig_snap
        A._redraw()
        return {'FINISHED'}


class BFA_RIG_OT_asset_save(bpy.types.Operator):
    """Save the armature asset: finish the one being made, or open the active built asset's details (name, joints, picture) to save it to the shelf"""
    bl_idname = "bfa_rig.asset_save"
    bl_label = "Save Asset"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        if editor_active():
            return True
        return context.mode == 'EDIT_ARMATURE' and _asset_of_bone(context) is not None and not A.pending()

    def execute(self, context):
        from . import wizard, partedit
        if wizard.active():
            return bpy.ops.bfa_rig.wizard_save()
        if partedit.active():
            return bpy.ops.bfa_rig.part_mark('INVOKE_DEFAULT')
        rig = context.edit_object
        coll = rig.data.collections_all[_asset_of_bone(context)]
        if "bfa_rigging_contract" not in coll:
            self.report({'WARNING'}, "%s is built from a shipped recipe: Start New Asset from Selected Bones makes your own" % coll.name)
            return {'CANCELLED'}
        c = json.loads(coll["bfa_rigging_contract"])
        names = json.loads(coll["bfa_rigging_namemap"]) if "bfa_rigging_namemap" in coll else {}
        for v in c["variants"]:
            for j in v["joints"]:
                j["bone"] = names.get(j["bone"], j["bone"])
            for s in v.get("sockets", []):
                s["bone"] = names.get(s.get("bone", ""), s.get("bone", ""))
        rig.update_from_editmode()
        partedit.begin(context, rig, c, subset=json.loads(coll["bfa_rigging_bones"]), coll=coll.name, notice="An asset dropped into a rig: Save copies its bones into a new armature.")
        return {'FINISHED'}


def _asset_of_bone(context):
    """the name of the built asset the active bone belongs to, else None"""
    rig = context.edit_object
    return A._asset_of_active_bone(rig) if rig is not None and rig.type == 'ARMATURE' else None


# --------------------------------------------------------------------------------------------- the operators, once, for every place that shows them
def snap_entry(context):
    return ("bfa_rig.snap_toggle", "Snap", 'SNAP_ON' if context.scene.bfa_rig_snap else 'SNAP_OFF', {})


def entries(context):
    """[(operator, text, icon name or number, properties)] or None for a gap, for the active tool only, in the order every place shows them"""
    from . import tool, partedit, testdrop
    if tool.make_on(context):
        return make_entries(context)
    out = [("bfa_rig.adjust_apply", "Build" if A.pending_new() or not A.pending() else "Apply", 'CHECKMARK', dict(parents='ASK')), ("bfa_rig.adjust_cancel", "Cancel All" if len(A.pending()) > 1 else "Cancel", 'X', {}), None,
           ("bfa_rig.asset_adjust", "Adjust", 'TOOL_SETTINGS', {}), ("bfa_rig.asset_remove", "Remove", 'TRASH', {}), ("bfa_rig.asset_mirror", "Mirror to Other Side", 'MOD_MIRROR', {})]
    if A.ADJ.get("ask_parent"):
        out[0:2] = [("bfa_rig.adjust_apply", "Replace", 'CHECKMARK', dict(parents='REPLACE')), ("bfa_rig.adjust_apply", "Keep", 'PINNED', dict(parents='KEEP')),
                    ("bfa_rig.adjust_cancel", "Cancel", 'X', {})]
    if testdrop.info(context.edit_object):          # BFA #7405: the way back stands first
        again = [] if A.parts() else [("bfa_rig.test_again", "Test Drop", 'PLAY', {})]
        out[0:0] = [("bfa_rig.test_back", "Back to Make Asset", 'LOOP_BACK', {})] + again + [None]
    return out


def make_entries(context):
    """the operators of Make Armature Asset at the step it is in"""
    from . import tool, partedit
    picture = [("bfa_rig.picture_capture", "Capture Picture", 'MAKE_SCREENSHOT', {}), ("bfa_rig.picture_load", "Load Picture", 'FILE_FOLDER', {})]
    if tool.wizard_on(context):
        return [("bfa_rig.wizard_step", "Back", 'TRIA_LEFT', dict(action='BACK')), ("bfa_rig.wizard_step", "Next", 'TRIA_RIGHT', dict(action='NEXT')),
                ("bfa_rig.wizard_step", "Skip", 'FORWARD', dict(action='SKIP')), None, ("bfa_rig.asset_save", "Save Asset", 'ASSET_MANAGER', {})] + picture + [
                ("bfa_rig.wizard_leave", "Leave", 'X', {})]
    if tool.details_on(context):
        if partedit.PE.get("readonly"):
            return [("bfa_rig.part_duplicate", "Duplicate to Edit", 'DUPLICATE', {}), ("bfa_rig.part_cancel", "Close", 'X', {})]
        return [("bfa_rig.asset_save", "Save Asset", 'ASSET_MANAGER', {}), ("bfa_rig.part_test", "Test Drop", 'PLAY', {}), None] + picture + [
                None, ("bfa_rig.part_done", "Done", 'CHECKMARK', {}), ("bfa_rig.part_cancel", "Cancel", 'X', {})]
    return [("bfa_rig.make_asset", "Start New Asset from Selected Bones", 'BONE_DATA', {}), ("bfa_rig.part_edit", "Edit Asset", 'GREASEPENCIL', {}), None,
            ("bfa_rig.asset_save", "Asset Details", 'ASSET_MANAGER', {}), ("bfa_rig.part_test", "Test Drop", 'PLAY', {}), ("bfa_rig.part_save_library", "Save to Library", 'EXPORT', {})]


def emphasised(context):
    """BFA #7405: the operators drawn pressed in, as the default of the moment: Edit Asset when the selected bones are an asset"""
    from . import tool, states
    if tool.make_on(context) and not tool.making(context) and states.selected_entry(context):
        return {"bfa_rig.part_edit"}
    return set()


def flip_entries():
    """the actions on the active waiting asset that have their own button by the mirror control"""
    p = A.current()
    if p is None:
        return []
    out = [("bfa_rig.adjust_flip", "Flip Root", 'ARROW_LEFTRIGHT', {})] if p["kind"] == "new" else []
    if len(p["joint_names"]) >= 3:
        out.append(("bfa_rig.adjust_flip_bend", "Flip Bend", 'UV_SYNC_SELECT', {}))
    return out


def put(layout, idname, text, icon, kwargs, depress=False):
    kw = dict(icon_value=icon) if isinstance(icon, int) else dict(icon=icon)          # BFA #7405: a tool's own icon has a number, no name
    o = layout.operator(idname, text=text, depress=depress, **kw)
    for k, v in kwargs.items():
        setattr(o, k, v)


def activator(context, make):
    """the button that picks one of the two tools, with the tool's own icon"""
    from . import tool
    if make:
        return ("bfa_rig.make_toggle", "Make Armature Asset", tool.icon_value(tool.ICON_MAKE), {}), tool.make_on(context)
    return ("bfa_rig.tool_toggle", "Build Rig from Assets", tool.icon_value(tool.ICON), {}), tool.build_on(context)


def draw_menu(layout, context):
    """Armature > Armature Asset: the two tools, then what the active one offers"""
    from . import tool
    for make in (False, True):
        (idname, text, icon, kwargs), on = activator(context, make)
        put(layout, idname, text + " Tool", icon, kwargs)
    layout.separator()
    if not tool.tool_on(context):
        layout.operator("bfa_rig.make_asset", icon='BONE_DATA')
        return
    down = emphasised(context)
    for e in entries(context) + ([None, snap_entry(context)] + flip_entries() if tool.build_on(context) else []):
        if e is None:
            layout.separator()
        else:
            put(layout, *e, depress=e[0] in down)


def _bar(layout, context):
    """the operators of the active tool as buttons of the tool settings bar"""
    w = context.region.width / max(0.5, context.preferences.view.ui_scale)
    down = emphasised(context)
    row = layout.row(align=True)
    for e in entries(context):
        if e is None:
            row = layout.row(align=True)
            continue
        idname, text, icon, kwargs = e
        if idname == "bfa_rig.asset_mirror":          # BFA #7405: in the bar it stands beside the stock X-Axis Mirror button and the flips (draw_side_header)
            continue
        # a narrow bar keeps the answers in words and the rest as icons
        label = text if (w >= 1500 or idname in ("bfa_rig.adjust_apply", "bfa_rig.adjust_cancel", "bfa_rig.make_asset", "bfa_rig.test_back") or idname in down) else ""
        label = {"Start New Asset from Selected Bones": "Start"}.get(label, label)
        put(row, idname, label, icon, kwargs, depress=idname in down)


def draw_settings(layout, context):
    """the tool settings bar of Build Rig from Assets: the active asset's name and the operators as shorthand. Options are in the stock Options popover (draw_options)"""
    w = context.region.width / max(0.5, context.preferences.view.ui_scale)
    p = A.current() if here(context) else None
    if p is not None and w >= 800:
        layout.label(text=p["label"] + (" (not built)" if p["kind"] == "new" else " (changed)" if A.changed(p) else ""))
    _bar(layout, context)


def draw_make_settings(layout, context):
    """the tool settings bar of Make Armature Asset"""
    from . import tool, wizard
    if tool.wizard_on(context):          # the wizard's step has controls of its own (what is it, bends, socket, name)
        wizard.draw_header(layout, context)
        return
    _bar(layout, context)


def draw_side_header(self, context):
    """appended to the tool header: Snap, the active asset's flips and Mirror to Other Side next to the stock mirror button and Options, at the top level"""
    from . import tool
    if not tool.build_on(context) or context.region.type != 'TOOL_HEADER':
        return
    w = context.region.width / max(0.5, context.preferences.view.ui_scale)
    row = self.layout.row(align=True)
    idname, _text, icon, kwargs = snap_entry(context)
    put(row, idname, "", icon, kwargs, depress=context.scene.bfa_rig_snap)
    if not here(context):
        return
    mirror_entry = [("bfa_rig.asset_mirror", "Mirror to Other Side", 'MOD_MIRROR', {})] if A.current() is not None else []
    for idname, text, icon, kwargs in flip_entries() + mirror_entry:
        put(row, idname, text if w >= 1500 else "", icon, kwargs)


def draw_options(self, context):
    """appended to the stock Options panel of Armature Edit Mode (the popover at the right of the tool settings, and the sidebar tab Tool): the build tool's options"""
    from . import tool
    if not tool.build_on(context):
        return
    lay = self.layout
    lay.separator()
    if here(context):
        draw_asset_properties(lay, context)
        lay.separator()
    draw_tool_properties(lay, context)


def draw_asset_properties(layout, context):
    p = A.current()
    if p is None:
        return
    wm = context.window_manager
    col = layout.column()
    col.label(text=p["label"])
    col.label(text="Kind: %s   Side: %s" % (p["variant"].replace("_", " ").title(), dict(L="Left", R="Right", C="Middle").get(p["side"].split(".")[0], p["side"] or "None")))          # BFA #7405 (review): "L.001" is a left one too
    if p.get("model") is not None:          # BFA #7394 - flat
        from . import flat_ui
        col.prop(wm, "bfa_rig_adj_parent", text="Attach pieces to bones")
        _wrapped(col, flat_ui.legend())
    elif p["kind"] == "new":
        sk = p.get("skin_info") or {}
        if len(p.get("objs", {})) >= 2:
            col.prop(wm, "bfa_rig_adj_parent", text="Parent objects to bones")
        if sk.get("offered"):
            col.prop(wm, "bfa_rig_adj_skin", text="Bind mesh")
            if sk.get("warning"):
                _wrapped(col, sk["warning"])
            elif not sk.get("default") and sk.get("reasons"):
                _wrapped(col, "Binding is off: " + "; ".join(sk["reasons"]))
        if p.get("guess_text"):
            _wrapped(col, "Guess: " + p["guess_text"])


def draw_tool_properties(layout, context):
    wm = context.window_manager
    col = layout.column()
    col.prop(context.scene, "bfa_rig_snap")
    if context.scene.bfa_rig_snap:          # a checkbox that is off collapses its child
        col.prop(wm, "bfa_rig_adj_snap")
    col.prop(wm, "bfa_rig_adj_gizmo")
    col.row(align=True).prop(wm, "bfa_rig_adj_mode", expand=True)


def draw_drop_properties(layout, context):
    wm = context.window_manager
    col = layout.column()
    col.prop(wm, "bfa_rig_variant", text="Variant")
    col.prop(wm, "bfa_rig_flip_root", text="Flip root end")
    col.prop(wm, "bfa_rig_max_radius", text="Limb radius limit")


class VIEW3D_PT_bfa_rig_asset(bpy.types.Panel):
    """BFA #7405: properties only, and only while the tool is at work in Armature Edit Mode: the operators are in the tool shelf"""
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Rig"
    bl_label = "Build Rig from Assets"

    @classmethod
    def poll(cls, context):
        from . import tool
        return tool.build_on(context)

    def draw(self, context):
        lay = self.layout
        if here(context) and A.current() is not None:
            draw_asset_properties(lay, context)
            lay.separator()
        draw_tool_properties(lay, context)
        lay.separator()
        lay.label(text="For the next asset dropped")
        draw_drop_properties(lay, context)


class VIEW3D_PT_bfa_rig_make(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Rig"
    bl_label = "Make Armature Asset"

    @classmethod
    def poll(cls, context):
        from . import tool
        return tool.make_on(context)

    def draw(self, context):
        from . import tool, wizard, partedit_ui, picture, states
        lay = self.layout
        wm = context.window_manager
        if tool.wizard_on(context):
            if wizard.step() == "name":
                picture.draw(lay, context)
            wizard.draw_sidebar(lay.column(), context)          # BFA #7405: properties only: the buttons are in the guide strip, the tool settings and the tool shelf
        elif tool.details_on(context):
            picture.draw(lay, context)
            partedit_ui.draw_settings(lay, context, compact=True)
        states.draw_list(lay, context)
        lay.separator()
        try:
            lay.prop(context.preferences.addons[__package__].preferences, "library_folder", text="Asset library")
        except Exception:
            lay.prop(wm, "bfa_rig_library_folder", text="Asset library")


class _ShelfEntry:
    """an entry of draw_entries that can be drawn pressed in and can carry a tool's icon"""
    poll = True

    def __init__(self, e, depress=False):
        self.e, self.depress = e, depress

    def draw(self, layout, *, as_icon):
        idname, text, icon, kwargs = self.e
        put(layout, idname, "" if as_icon else text, icon, kwargs, depress=self.depress)


SHORT = {"Start New Asset from Selected Bones": "Start", "Mirror to Other Side": "Mirror", "Duplicate to Edit": "Duplicate", "Save to Library": "To Library",
         "Build Rig from Assets": "Build Rig", "Make Armature Asset": "Make Asset", "Back to Make Asset": "Back"}


class _ShelfPanel:
    """the Bforartists tool shelf tab "Rig": text buttons when wide, icons when narrow, as the other tool shelf panels. One panel per tool, Armature Edit Mode only"""
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'TOOLS'
    bl_category = "Rig"
    bl_context = "armature_edit"
    make = False

    @classmethod
    def poll(cls, context):
        return bool(getattr(context.space_data, "show_toolshelf_tabs", False))

    def shown(self, context):
        """the panel's operators: the same as the tool shows elsewhere while it is active, else only those that work from here and pick the tool themselves"""
        raise NotImplementedError

    def draw(self, context):
        from bl_ui.space_toolsystem_common import draw_entries, Separator
        e, on = activator(context, self.make)
        down = emphasised(context)
        items = [_ShelfEntry((e[0], SHORT.get(e[1], e[1]), e[2], e[3]), on), Separator]
        for e in self.shown(context):
            if e is None:
                items.append(Separator)
                continue
            items.append(_ShelfEntry((e[0], SHORT.get(e[1], e[1]), e[2], e[3]), e[0] in down or (e[0] == "bfa_rig.snap_toggle" and context.scene.bfa_rig_snap)))
        draw_entries(self.layout, context, items)


class VIEW3D_PT_bfa_rig_tools_build(_ShelfPanel, bpy.types.Panel):
    bl_idname = "VIEW3D_PT_bfa_rig_tools_build"
    bl_label = "Build Rig"          # short: a narrow tool shelf cuts a longer title

    def shown(self, context):
        from . import tool
        if tool.build_on(context):
            return entries(context) + [None, snap_entry(context)] + flip_entries()
        return [("bfa_rig.asset_adjust", "Adjust", 'TOOL_SETTINGS', {})]


class VIEW3D_PT_bfa_rig_tools_make(_ShelfPanel, bpy.types.Panel):
    bl_idname = "VIEW3D_PT_bfa_rig_tools_make"
    bl_label = "Asset"          # "Make Asset" is cut in the middle of the word
    make = True

    def shown(self, context):
        from . import tool
        if tool.make_on(context):
            return make_entries(context)
        return [("bfa_rig.make_asset", "Start New Asset from Selected Bones", 'BONE_DATA', {}), ("bfa_rig.part_edit", "Edit Asset", 'GREASEPENCIL', {})]


# --------------------------------------------------------------------------------------------- properties of the active asset
def _get_parent(wm):
    p = A.current()
    return bool(p and p.get("parent"))


def _set_parent(wm, v):
    p = A.current()
    if p is not None and p["kind"] == "new":
        p["parent"] = v
        A._redraw()


def _get_skin(wm):
    p = A.current()
    return bool(p and p.get("skin"))


def _set_skin(wm, v):
    p = A.current()
    if p is not None and p["kind"] == "new":
        p["skin"] = v
        A._redraw()


classes = (BFA_RIG_OT_adjust_apply, BFA_RIG_OT_adjust_cancel, BFA_RIG_OT_adjust_undo, BFA_RIG_OT_adjust_redo, BFA_RIG_OT_adjust_flip, BFA_RIG_OT_adjust_flip_bend,
           BFA_RIG_OT_asset_remove, BFA_RIG_OT_asset_mirror, BFA_RIG_OT_asset_adjust, BFA_RIG_OT_tool_toggle, BFA_RIG_OT_make_toggle, BFA_RIG_OT_make_asset, BFA_RIG_OT_asset_save,
           BFA_RIG_OT_snap_toggle, VIEW3D_PT_bfa_rig_asset, VIEW3D_PT_bfa_rig_make, VIEW3D_PT_bfa_rig_tools_build, VIEW3D_PT_bfa_rig_tools_make, BFA_RIG_OT_asset_goto)


def register():
    wm = bpy.types.WindowManager
    wm.bfa_rig_adj_parent = BoolProperty(name="Parent to bones", description="Parent the objects (or the flat pieces) to the new bones", get=_get_parent, set=_set_parent)
    wm.bfa_rig_adj_skin = BoolProperty(name="Bind mesh", description="Bind the mesh to the new bones with automatic weights", get=_get_skin, set=_set_skin)
    # BFA #7405: kept in the file beside the program's own tool settings (an add-on cannot add to ToolSettings itself)
    bpy.types.Scene.bfa_rig_snap = BoolProperty(name="Snap", description="Snap dragged handles to sockets, joints and the middle of the mesh. Ctrl while dragging inverts it", default=True)
    wm.bfa_rig_adj_snap = BoolProperty(name="To the middle of the mesh", description="A new asset's handle dragged over the mesh goes to the middle of it", default=True, options={'SKIP_SAVE'})
    wm.bfa_rig_adj_gizmo = BoolProperty(name="Gizmo", description="Show move arrows on the selected handles", default=False, options={'SKIP_SAVE'}, update=lambda s, c: A._redraw())
    from bl_ui.space_toolsystem_common import ToolSelectPanelHelper
    # BFA #7405: the Tweak tool's own icon. It is one of the tool icons, which have no name a property could ask for: the tool shelf's way of loading them gives its number
    tweak = ToolSelectPanelHelper._icon_value_from_icon_handle("ops.generic.select")
    wm.bfa_rig_adj_mode = EnumProperty(name="Drag", default='TWEAK', options={'SKIP_SAVE'}, update=lambda s, c: A._redraw(),
                                       items=[('TWEAK', "Tweak", "A click-drag selects the handle under the cursor and moves it", tweak, 0),
                                              ('MOVE', "Move Selected", "A drag anywhere moves the selected handles and never changes the selection", 'TRANSFORM_MOVE', 1)])
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.VIEW3D_HT_tool_header.append(draw_side_header)
    bpy.types.VIEW3D_PT_tools_armatureedit_options.append(draw_options)


def unregister():
    bpy.types.VIEW3D_HT_tool_header.remove(draw_side_header)
    bpy.types.VIEW3D_PT_tools_armatureedit_options.remove(draw_options)
    for c in reversed(classes):
        try:
            bpy.utils.unregister_class(c)
        except RuntimeError:
            pass
    wm = bpy.types.WindowManager
    for n in ("bfa_rig_adj_parent", "bfa_rig_adj_skin", "bfa_rig_adj_snap", "bfa_rig_adj_gizmo", "bfa_rig_adj_mode"):
        if hasattr(wm, n):
            delattr(wm, n)
    if hasattr(bpy.types.Scene, "bfa_rig_snap"):
        del bpy.types.Scene.bfa_rig_snap
