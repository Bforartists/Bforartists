# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7405: the operators of the Armature Asset tool and its one panel family.

  tool shelf (tab Rig)   the operators
  tool settings bar      the active asset's name and the same operators as shorthand
  sidebar (tab Rig)      the armature's assets, the active asset's properties, the tool's settings, and the same operators
  Armature menu          the same operators (sub-menu Armature Asset)
Nothing is reachable from only one of them. The handles are in editor.py, the drawing in overlay.py, the session in adjust.py.
"""
import json

import bpy
from bpy.props import BoolProperty, EnumProperty, IntProperty

from . import adjust as A
from . import mirror


# --------------------------------------------------------------------------------------------- state
def tool_on(context):
    from . import tool
    return tool.tool_on(context)


def here(context):
    from . import tool
    return tool.tool_on(context) and tool.session_here(context)


def editor_active():
    from . import wizard, partedit
    return wizard.active() or partedit.active()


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


class BFA_RIG_OT_adjust_apply(bpy.types.Operator):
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
        try:
            text = tool.file_step(context, "Build", lambda: A.apply(context))
        except Exception as ex:
            from . import restore
            self.report({'ERROR'}, "Armature Asset: %s" % restore.plain_error(ex))          # BFA #7382: a sentence; the traceback goes to the console
            return {'CANCELLED'}
        print("BFA_RIG built: %s" % text)
        self.report({'INFO'}, text)
        return {'FINISHED'}


class BFA_RIG_OT_adjust_cancel(bpy.types.Operator):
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


class BFA_RIG_OT_asset_goto(bpy.types.Operator):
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
            a, b = p["pos"][names[0]], p["pos"][names[-1]]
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


class BFA_RIG_OT_asset_remove(bpy.types.Operator):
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
        return _Session.poll(context) and A.current() is not None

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


class BFA_RIG_OT_asset_select(bpy.types.Operator):
    """Work on this asset (a click on it in the viewport does the same)"""
    bl_idname = "bfa_rig.asset_select"
    bl_label = "Select Asset"
    uid: IntProperty(options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return _Session.poll(context)

    def execute(self, context):
        if A.part(self.uid) is None:
            return {'CANCELLED'}
        A.select(self.uid)
        return {'FINISHED'}


class BFA_RIG_OT_asset_adjust(bpy.types.Operator):
    """Pick the Armature Asset tool and work on the asset of the active bone"""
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
        if not tool.tool_on(context):
            tool.activate(context)
        else:
            tool.sync(force=True)
        p = next((q for q in A.parts() if q.get("coll") == name), None) or A.current() or (A.parts()[0] if A.parts() else None)
        if p is None:
            return {'CANCELLED'}
        A.select(p["uid"])
        return {'FINISHED'}


class BFA_RIG_OT_tool_toggle(bpy.types.Operator):
    """Armature Asset tool: drag assets from the shelf onto your model and adjust them by their handles (click again for the Select tool)"""
    bl_idname = "bfa_rig.tool_toggle"
    bl_label = "Armature Asset Tool"

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_ARMATURE'

    def execute(self, context):
        from . import tool, entry
        if tool.tool_on(context):
            bpy.ops.wm.tool_set_by_id(name="builtin.select_box")
            tool.sync()
        else:
            tool.activate(context)
            entry.show_shelf(context)
        return {'FINISHED'}


class BFA_RIG_OT_make_asset(bpy.types.Operator):
    """Make an armature asset of your own from the selected bones (from the whole armature when none are selected): answer where it bends"""
    bl_idname = "bfa_rig.make_asset"
    bl_label = "Make Asset from Selected Bones"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_ARMATURE' and not editor_active() and len(context.edit_object.data.edit_bones) > 0

    def execute(self, context):
        from . import tool, wizard
        rig = context.edit_object
        if A.pending():
            self.report({'WARNING'}, "Build or Cancel the waiting assets first")
            return {'CANCELLED'}
        subset = [b.name for b in rig.data.edit_bones if b.select and b.select_head and b.select_tail]
        if len(subset) == len(rig.data.edit_bones):
            subset = []
        if not tool.tool_on(context):
            tool.activate(context)
        try:
            wizard.begin(context, rig, subset=subset)
        except Exception as ex:
            from . import restore
            self.report({'ERROR'}, "Armature Asset: %s" % restore.plain_error(ex))          # BFA #7382: a sentence; the traceback goes to the console
            return {'CANCELLED'}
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
        p = A.current()
        return _Session.poll(context) and p is not None and p["kind"] == "built" and not A.pending()

    def execute(self, context):
        from . import wizard, partedit
        if wizard.active():
            return bpy.ops.bfa_rig.wizard_save()
        if partedit.active():
            return bpy.ops.bfa_rig.part_mark('INVOKE_DEFAULT')
        p = A.current()
        rig = A.rig_of()
        coll = rig.data.collections_all[p["coll"]]
        if "bfa_rigging_contract" not in coll:
            self.report({'WARNING'}, "%s is built from a shipped recipe: Make Asset from Selected Bones makes your own" % p["label"])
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


# --------------------------------------------------------------------------------------------- the operators, once, for every place that shows them
def entries(context):
    """[(operator, text, icon, properties)] or None for a gap, in the order every place shows them"""
    from . import wizard, partedit
    if wizard.active():
        return [("bfa_rig.wizard_step", "Back", 'TRIA_LEFT', dict(action='BACK')), ("bfa_rig.wizard_step", "Next", 'TRIA_RIGHT', dict(action='NEXT')),
                ("bfa_rig.wizard_step", "Skip", 'FORWARD', dict(action='SKIP')), None, ("bfa_rig.asset_save", "Save Asset", 'ASSET_MANAGER', {}),
                ("bfa_rig.wizard_leave", "Leave", 'X', {})]
    if partedit.active():
        if partedit.PE.get("readonly"):
            return [("bfa_rig.part_duplicate", "Duplicate to Edit", 'DUPLICATE', {}), ("bfa_rig.part_cancel", "Close", 'X', {})]
        return [("bfa_rig.asset_save", "Save Asset", 'ASSET_MANAGER', {}), ("bfa_rig.part_test", "Test Drop", 'PLAY', {}), None,
                ("bfa_rig.part_done", "Done", 'CHECKMARK', {}), ("bfa_rig.part_cancel", "Cancel", 'X', {})]
    out = [("bfa_rig.adjust_apply", "Build" if A.pending_new() or not A.pending() else "Apply", 'CHECKMARK', dict(parents='ASK')), ("bfa_rig.adjust_cancel", "Cancel All" if len(A.pending()) > 1 else "Cancel", 'X', {}), None,
           ("bfa_rig.asset_adjust", "Adjust", 'TOOL_SETTINGS', {}), ("bfa_rig.asset_remove", "Remove", 'TRASH', {}), ("bfa_rig.asset_mirror", "Mirror to Other Side", 'MOD_MIRROR', {}), None,
           ("bfa_rig.make_asset", "Make Asset from Selected Bones", 'BONE_DATA', {}), ("bfa_rig.asset_save", "Save Asset", 'ASSET_MANAGER', {}),
           ("bfa_rig.part_edit", "Edit Armature Asset", 'GREASEPENCIL', {}), ("bfa_rig.part_save_library", "Save to Library", 'EXPORT', {})]
    if A.ADJ.get("ask_parent"):
        out[0:2] = [("bfa_rig.adjust_apply", "Replace", 'CHECKMARK', dict(parents='REPLACE')), ("bfa_rig.adjust_apply", "Keep", 'PINNED', dict(parents='KEEP')),
                    ("bfa_rig.adjust_cancel", "Cancel", 'X', {})]
    return out


def put(layout, idname, text, icon, kwargs):
    o = layout.operator(idname, text=text, icon=icon)
    for k, v in kwargs.items():
        setattr(o, k, v)


def draw_menu(layout, context):
    layout.operator("bfa_rig.tool_toggle", text="Armature Asset Tool", icon='ASSET_MANAGER')
    for e in entries(context):
        if e is None:
            layout.separator()
        else:
            put(layout, *e)


def draw_settings(layout, context):
    """the tool settings bar: the active asset's name and the operators as shorthand"""
    wm = context.window_manager
    w = context.region.width / max(0.5, context.preferences.view.ui_scale)
    p = A.current() if here(context) else None
    if p is not None and not editor_active() and w >= 800:
        layout.label(text=p["label"] + (" (not built)" if p["kind"] == "new" else " (changed)" if A.changed(p) else ""))
    if p is not None and not editor_active() and p["kind"] == "new" and p.get("guess_kind") == "default" and (p.get("skin_info") or {}).get("offered"):
        layout.prop(wm, "bfa_rig_adj_skin", text="Bind")          # BFA #7405: no limb was found: binding is the artist's call, right where Build is
    if tool_on(context) and not editor_active() and w < 1100:          # BFA #7405: a narrow bar: the popover first, so Tweak / Move Selected is always reachable
        layout.popover(panel="BFA_RIG_PT_tool_options", text="", icon='DOWNARROW_HLT')
    if not tool_on(context):
        return
    from . import wizard
    if wizard.active():          # the wizard's step has controls of its own (what is it, bends, socket, name)
        wizard.draw_header(layout, context)
        return
    row = layout.row(align=True)
    for e in entries(context):
        if e is None:
            row = layout.row(align=True)
            continue
        idname, text, icon, kwargs = e
        if idname == "bfa_rig.asset_mirror":          # BFA #7405: one mirror control in the bar, the stock X-Axis Mirror button; the operator is in the tool shelf, the menu and the sidebar
            continue
        # a narrow bar keeps the answers in words and the rest as icons
        label = text if (w >= 1500 or idname in ("bfa_rig.adjust_apply", "bfa_rig.adjust_cancel") or idname.startswith("bfa_rig.wizard_step")) else ""
        label = {"Make Asset from Selected Bones": "Make Asset", "Mirror to Other Side": "Mirror"}.get(label, label)
        put(row, idname, label, icon, kwargs)
    if editor_active() or context.edit_object is None:
        return
    # BFA #7405: X-Axis Mirror is the armature's own setting: the stock button of the tool header (and the stock Tool tab) shows it, the tool draws none
    if w >= 1100:
        layout.row(align=True).prop(wm, "bfa_rig_adj_mode", expand=True)
        layout.prop(wm, "bfa_rig_adj_gizmo", text="Gizmo")
        layout.popover(panel="BFA_RIG_PT_tool_options", text="Options", icon='DOWNARROW_HLT')


def draw_asset_properties(layout, context):
    p = A.current()
    if p is None:
        return
    wm = context.window_manager
    col = layout.column()
    col.label(text=p["label"])
    col.label(text="Kind: %s   Side: %s" % (p["variant"].replace("_", " ").title(), dict(L="Left", R="Right", C="Middle").get(p["side"].split(".")[0], p["side"] or "None")))          # BFA #7405: "L.001" is a left one too
    if p["kind"] == "new":
        col.operator("bfa_rig.adjust_flip", icon='ARROW_LEFTRIGHT')
    if len(p["joint_names"]) >= 3:
        col.operator("bfa_rig.adjust_flip_bend", icon='UV_SYNC_SELECT')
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
    col.prop(wm, "bfa_rig_adj_snap")
    col.prop(wm, "bfa_rig_adj_gizmo")
    col.row(align=True).prop(wm, "bfa_rig_adj_mode", expand=True)


def draw_drop_properties(layout, context):
    wm = context.window_manager
    col = layout.column()
    col.prop(wm, "bfa_rig_variant", text="Variant")
    col.prop(wm, "bfa_rig_flip_root", text="Flip root end")
    col.prop(wm, "bfa_rig_max_radius", text="Limb radius limit")


class BFA_RIG_PT_tool_options(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'HEADER'
    bl_label = "Armature Asset options"

    def draw(self, context):
        self.layout.ui_units_x = 16
        if not here(context) or editor_active():
            self.layout.label(text="Nothing to set here")
            return
        draw_asset_properties(self.layout, context)
        self.layout.separator()
        draw_tool_properties(self.layout, context)


class VIEW3D_PT_bfa_rig_asset(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Rig"
    bl_label = "Armature Asset"

    @classmethod
    def poll(cls, context):
        return context.mode in {'EDIT_ARMATURE', 'OBJECT', 'POSE'}

    def draw(self, context):
        from . import wizard, partedit, partedit_ui, picture
        lay = self.layout
        wm = context.window_manager
        if context.mode != 'EDIT_ARMATURE':
            lay.operator("bfa_rig.armature_assets_add", icon='ASSET_MANAGER')
            return
        if not tool_on(context):
            lay.operator("bfa_rig.tool_toggle", icon='ASSET_MANAGER')
        if wizard.active():
            if wizard.step() == "name":
                picture.draw(lay, context)
            wizard.draw_sidebar(lay.column(), context)          # BFA #7405: properties only: the buttons are in the guide strip and the tool settings
            return
        if partedit.active():
            picture.draw(lay, context)
            partedit_ui.draw_settings(lay, context, compact=True)
            return
        if here(context):
            col = lay.column(align=True)
            col.label(text="Assets of this armature (%d)" % len(A.parts()))
            for p in A.parts():
                mark = "  (not built)" if p["kind"] == "new" else "  (changed)" if A.changed(p) else ""
                col.operator("bfa_rig.asset_select", text=p["label"] + mark, icon='RADIOBUT_ON' if p["uid"] == A.ADJ.get("sel") else 'RADIOBUT_OFF').uid = p["uid"]
            if not A.parts():
                col.label(text="None yet: drag one from the shelf")
            if A.current() is not None:
                lay.separator()
                draw_asset_properties(lay, context)
            lay.separator()
        draw_tool_properties(lay, context)
        lay.separator()
        lay.label(text="For the next asset dropped")
        draw_drop_properties(lay, context)
        try:
            lay.prop(context.preferences.addons[__package__].preferences, "library_folder", text="Asset library")
        except Exception:
            lay.prop(wm, "bfa_rig_library_folder", text="Asset library")


class VIEW3D_PT_bfa_rig_asset_operators(bpy.types.Panel):
    """BFA #7405: the operators live in the tool shelf and the tool settings; here they are folded away, only so they are reachable when those are hidden"""
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Rig"
    bl_parent_id = "VIEW3D_PT_bfa_rig_asset"
    bl_label = "Operators"
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        from . import wizard
        return context.mode == 'EDIT_ARMATURE' and not wizard.active()

    def draw(self, context):
        col = self.layout.column(align=True)
        for e in entries(context):
            if e is None:
                col.separator()
            else:
                put(col, *e)


class VIEW3D_PT_bfa_rig_asset_tools(bpy.types.Panel):
    """the Bforartists tool shelf tab "Rig": text buttons when wide, icons when narrow, as the other tool shelf panels"""
    bl_idname = "VIEW3D_PT_bfa_rig_asset_tools"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'TOOLS'
    bl_category = "Rig"
    bl_label = "Armature Asset"
    bl_context = "armature_edit"

    @classmethod
    def poll(cls, context):
        return bool(getattr(context.space_data, "show_toolshelf_tabs", False))

    def draw(self, context):
        from bl_ui.space_toolsystem_common import draw_entries, OperatorEntry, Separator
        items = [OperatorEntry("bfa_rig.tool_toggle", text="Asset Tool", icon='ASSET_MANAGER'), Separator]
        for e in entries(context):
            if e is None:
                items.append(Separator)
                continue
            idname, text, icon, kwargs = e
            text = {"Make Asset from Selected Bones": "Make Asset", "Mirror to Other Side": "Mirror", "Duplicate to Edit": "Duplicate", "Edit Armature Asset": "Edit Asset",
                    "Save to Library": "To Library"}.get(text, text)
            items.append(OperatorEntry(idname, text=text, icon=icon, props=kwargs or None))
        p = A.current()
        if p is not None and not editor_active():
            items.append(Separator)
            if p["kind"] == "new":
                items.append(OperatorEntry("bfa_rig.adjust_flip", text="Flip Root", icon='ARROW_LEFTRIGHT'))
            items.append(OperatorEntry("bfa_rig.adjust_flip_bend", text="Flip Bend", icon='UV_SYNC_SELECT'))
        draw_entries(self.layout, context, items)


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
           BFA_RIG_OT_asset_remove, BFA_RIG_OT_asset_mirror, BFA_RIG_OT_asset_select, BFA_RIG_OT_asset_adjust, BFA_RIG_OT_tool_toggle, BFA_RIG_OT_make_asset, BFA_RIG_OT_asset_save,
           BFA_RIG_PT_tool_options, VIEW3D_PT_bfa_rig_asset, VIEW3D_PT_bfa_rig_asset_operators, VIEW3D_PT_bfa_rig_asset_tools, BFA_RIG_OT_asset_goto)


def register():
    wm = bpy.types.WindowManager
    wm.bfa_rig_adj_parent = BoolProperty(name="Parent to bones", description="Parent the objects (or the flat pieces) to the new bones", get=_get_parent, set=_set_parent)
    wm.bfa_rig_adj_skin = BoolProperty(name="Bind mesh", description="Bind the mesh to the new bones with automatic weights", get=_get_skin, set=_set_skin)
    wm.bfa_rig_adj_snap = BoolProperty(name="Snap to middle", description="A new asset's handle dragged over the mesh goes to the middle of it", default=True, options={'SKIP_SAVE'})
    wm.bfa_rig_adj_gizmo = BoolProperty(name="Gizmo", description="Show move arrows on the selected handles", default=False, options={'SKIP_SAVE'}, update=lambda s, c: A._redraw())
    wm.bfa_rig_adj_mode = EnumProperty(name="Drag", default='TWEAK', options={'SKIP_SAVE'}, update=lambda s, c: A._redraw(),
                                       items=[('TWEAK', "Tweak", "A click-drag selects the handle under the cursor and moves it"),
                                              ('MOVE', "Move Selected", "A drag anywhere moves the selected handles and never changes the selection")])
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        try:
            bpy.utils.unregister_class(c)
        except RuntimeError:
            pass
    wm = bpy.types.WindowManager
    for n in ("bfa_rig_adj_parent", "bfa_rig_adj_skin", "bfa_rig_adj_snap", "bfa_rig_adj_gizmo", "bfa_rig_adj_mode"):
        if hasattr(wm, n):
            delattr(wm, n)
