# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
The operators of the two armature asset tools and the places that show them (the operators of the asset details are
in asset_details_ui.py).

  tool shelf (tab Rig)   one panel per tool with its operators, Armature Edit Mode only
  tool settings          each tool's operators in its own group at the left. Build Rig from Assets: the active asset's
                         name, Snap and the flips; Mirror to Other Side joined to the X-Axis Mirror button; the
                         options in the stock Options popover
  sidebar (tab Rig)      properties only, while the matching tool is active: the selected asset and the next drop; the
                         asset being made, with the list of joints, and the assets of this armature
  Armature menu          the two tools and the active one's operators (sub-menu Armature Asset)

Every operator is reachable with the sidebar hidden. The session behind Build is in session.py.
"""
import json

import bpy
from bpy.app.translations import contexts as i18n_contexts, pgettext_iface as iface_, pgettext_n as n_
from bpy.app.translations import pgettext_rpt as rpt_, pgettext_tip as tip_
from bpy.props import BoolProperty, EnumProperty

from .heard import Heard
from . import session as A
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
        return rpt_("Replace the parents? Kept pieces will not follow")
    if len(q) == 1:
        return rpt_("Replace 1 parent? Kept pieces will not follow")
    return rpt_("Replace %d parents? Kept pieces will not follow") % len(q)


def _wrapped(layout, text, width=28):          # what the sidebar shows at its default width
    for line in A.wrapped(text, width):
        layout.label(text=line, translate=False)


# --------------------------------------------------------------------------------------------- operators
class _Session:
    @classmethod
    def poll(cls, context):
        return A.active() and here(context) and not editor_active()


class BFA_RIG_OT_build_apply(Heard, bpy.types.Operator):
    """Build the waiting armature assets, and rebuild the built ones whose handles were moved"""
    bl_idname = "bfa_rig.build_apply"
    bl_label = "Build"
    bl_options = {'REGISTER'}          # the undo step is taken by tool.file_step
    # flat pieces that have a parent already: asked once per build
    parents: EnumProperty(items=[('ASK', "Ask", ""), ('REPLACE', "Replace", ""), ('KEEP', "Keep", "")],
                          default='ASK', options={'HIDDEN', 'SKIP_SAVE'})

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
            self.report({'INFO'}, rpt_("%s: Replace, Keep or Cancel") % parent_line())
            return {'CANCELLED'}
        held = A.held_back()          # read before the build: it goes on without them
        warning = " ".join(A.together_words(p) for p in held)
        if held and len(held) == len(A.pending()):
            self.report({'WARNING'}, warning)
            return {'CANCELLED'}
        A.ADJ["replace_parents"] = self.parents != 'KEEP'
        from . import tool
        from . import testdrop
        try:          # Build stays in Edit Mode and hands over to the Tweak tool; a test drop keeps the build tool
            text = tool.file_step(context, "Build", lambda: A.apply(context),
                                  # with an asset held back the build tool stays, to move its handles
                                  tweak=not held and not testdrop.info(context.edit_object))
        except Exception as ex:
            from . import restore
            # a sentence for the artist; the traceback goes to the console
            self.report({'ERROR'}, rpt_("Armature Asset: %s") % restore.plain_error(ex))
            return {'CANCELLED'}
        self.report({'INFO'}, rpt_("%s. Ctrl+Z: back to the waiting assets") % text)
        if held:          # last, so that it is what the status bar shows
            self.report({'WARNING'}, warning)
        return {'FINISHED'}


class BFA_RIG_OT_build_cancel(Heard, bpy.types.Operator):
    """Give up what is not built: waiting assets go, moved handles go back (asks first when more than one waits)"""
    bl_idname = "bfa_rig.build_cancel"
    bl_label = "Cancel"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return _Session.poll(context) and (bool(A.pending()) or bool(A.ADJ.get("ask_parent")))

    def invoke(self, context, event):
        n = len(A.pending())
        if n > 1 and not A.ADJ.get("ask_parent"):          # several assets' worth of work is not dropped by one click
            message = rpt_("Give up the %d assets that are not built? Ctrl+Z brings them back") % n
            return context.window_manager.invoke_confirm(self, event, title=iface_("Cancel All"), message=message,
                                                         confirm_text=iface_("Cancel All"), icon='WARNING',
                                                         translate=False)
        return self.execute(context)

    def execute(self, context):
        if A.ADJ.get("ask_parent"):
            A.ADJ["ask_parent"] = False
            A._redraw()
            return {'FINISHED'}
        n = A.cancel()
        self.report({'INFO'}, rpt_("Cancelled: %d not built (Ctrl+Z brings them back)") % n)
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
            message = rpt_("Give up the assets that wait on %s?") % A.rig_of().name
            return context.window_manager.invoke_confirm(self, event, title=iface_("Cancel All"), message=message,
                                                         confirm_text=iface_("Cancel All"), icon='WARNING',
                                                         translate=False)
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


class BFA_RIG_OT_build_undo(bpy.types.Operator):
    """Put back the last handle step (the tool keeps its own history while something waits for Build)"""
    bl_idname = "bfa_rig.build_undo"
    bl_label = "Undo Handle Step"

    @classmethod
    def poll(cls, context):
        return here(context) and bool(A.ADJ.get("undo"))

    def execute(self, context):
        self.report({'INFO'}, A.history_undo())
        return {'FINISHED'}


class BFA_RIG_OT_build_redo(bpy.types.Operator):
    """Redo the handle step that was put back"""
    bl_idname = "bfa_rig.build_redo"
    bl_label = "Redo Handle Step"

    @classmethod
    def poll(cls, context):
        return here(context) and bool(A.ADJ.get("redo"))

    def execute(self, context):
        self.report({'INFO'}, A.history_redo())
        return {'FINISHED'}


class BFA_RIG_OT_build_flip(bpy.types.Operator):
    """Make the other end of the limb the root: the handles take each other's places in reverse order"""
    bl_idname = "bfa_rig.build_flip"
    bl_label = "Flip Root End"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        p = A.current()
        return _Session.poll(context) and p is not None and p["kind"] == "new"

    def execute(self, context):
        p = A.current()
        if p.get("model") is not None:          # the pieces of a flat limb turn round with the joints
            from . import flat_ui
            flat_ui.flip()
        else:
            A.flip_root(p)
        q = mirror.twin_of(p) if mirror.on() else None
        if q is not None and q["kind"] == "built":
            self.report({'INFO'}, rpt_("%s is built and keeps its root") % q["label"])
        return {'FINISHED'}


def _back_at_proposed(p):
    """a joint that the second Flip Bend put back on its proposed place is not a moved one any more: two flips leave
    the asset as it was. A built asset keeps the marks its armature holds"""
    pts = [p["pos"][n] for n in p["joint_names"]]
    # only what the calculation leaves over: on a small character, or a limb that is nearly straight, the bend itself is
    # shorter than any fixed distance and one Flip Bend must not be taken back
    near = 1e-5 * sum((b - a).length for a, b in zip(pts, pts[1:]))
    for n in p["joint_names"][1:-1]:
        if n in p["moved"] and n not in p.get("moved0", ()) and (p["pos"][n] - p["pos0"][n]).length <= near:
            p["pos"][n] = p["pos0"][n].copy()
            p["moved"].discard(n)


class BFA_RIG_OT_build_flip_bend(bpy.types.Operator):
    """Bend the chain to the other side"""
    bl_idname = "bfa_rig.build_flip_bend"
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
        q = mirror.twin_of(p) if mirror.on() else None
        if p.get("armature_builder") or p.get("rest"):
            p["flip_bend"] = not p.get("flip_bend")
        else:
            # of an arm or a leg only the elbow or knee changes sides, across the line from the root to the wrist or
            # ankle: across the line to the last joint (toe, finger tips) the ankle would go along and leave the foot
            if p["variant"] in ("arm", "leg"):
                names = names[:3]
            a, b = p["pos"][names[0]].copy(), p["pos"][names[-1]].copy()
            ax = b - a
            if ax.length > 1e-9:
                ax = ax.normalized()
                for n in names[1:-1]:
                    off = p["pos"][n] - a
                    A.move_anchor(p["uid"], n, p["pos"][n] - (off - ax * off.dot(ax)) * 2.0)
        for x in (p, q):
            if x is not None:
                _back_at_proposed(x)
        A.sync_part(p)
        if q is not None:
            q["flip_bend"] = p.get("flip_bend")
            A.sync_part(q)
        A._redraw()
        return {'FINISHED'}


def _next_asset():
    """after a removal the next asset is the active one, so that removing goes on working"""
    if A.current() is None and A.parts():
        A.select(A.parts()[-1]["uid"])


class BFA_RIG_OT_asset_remove(Heard, bpy.types.Operator):
    """Remove the active armature asset"""
    bl_idname = "bfa_rig.asset_remove"
    bl_label = "Remove"
    bl_options = {'REGISTER'}          # the undo step is taken by tool.file_step

    @classmethod
    def poll(cls, context):
        return _Session.poll(context) and A.current() is not None

    def execute(self, context):
        p = A.current()
        if p["kind"] == "new":
            self.report({'INFO'}, rpt_("%s removed (Ctrl+Z brings it back)") % A.remove_new(p["uid"]))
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
            done = tool.file_step(context, "Remove Armature Asset",
                                  lambda: mirror.remove_built(context, rig, names))
        except Exception as ex:
            from . import restore
            self.report({'ERROR'}, rpt_("Armature Asset: %s") % restore.plain_error(ex))
            return {'CANCELLED'}
        A.ADJ["sel"], A.ADJ["flat_model"] = None, None
        A.ADJ["selected"] = set()
        A.sync_built(context, rig)
        _next_asset()
        self.report({'INFO'}, rpt_("Removed %s") % ", ".join(done))
        return {'FINISHED'}


class BFA_RIG_OT_asset_mirror(bpy.types.Operator):
    """Put the active armature asset on the other side too: mirrored across the armature's middle, a flat character """ \
        """across its own. It waits for Build like a drop"""
    bl_idname = "bfa_rig.asset_mirror"
    bl_label = "Mirror to Other Side"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        if not (_Session.poll(context) and A.current() is not None):
            return False
        if mirror.twin_of(A.current()) is not None:          # greyed, with the reason in the tooltip
            cls.poll_message_set(rpt_("This asset has its other side already"))
            return False
        return True

    def execute(self, context):
        p = A.current()
        rig = A.rig_of()
        if mirror.twin_of(p) is not None:
            self.report({'WARNING'}, rpt_("%s has its other side already") % p["label"])
            return {'CANCELLED'}
        step = A.snapshot()
        # the search for the other side writes on the limb as it goes: its side and name, its mirror, a note
        was = dict(p)
        q, note = mirror.partner_for(context, rig, p, free_only=True)
        said = note[:1].upper() + note[1:]
        if q is None and mirror.twin_of(p) is None:
            p.clear()
            p.update(was)
            self.report({'WARNING'}, said or rpt_("%s has no other side") % p["label"])
            return {'CANCELLED'}
        A.push_history(step)
        if q is None:          # it was there already: the two are a pair now, nothing is added
            A._redraw()
            self.report({'INFO'}, said)
            return {'FINISHED'}
        A.ADJ["parts"].append(q)
        A.ADJ["snap"] = sorted(set(A.ADJ.get("snap", [])) | set(q.get("objs", {})))
        A.compute_links()
        A._redraw()
        self.report({'INFO'}, rpt_("%s: check it, then Build") % note)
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
        p = next((q for q in A.parts() if q.get("coll") == name), None)
        p = p or A.current() or (A.parts()[0] if A.parts() else None)
        if p is None:
            return {'CANCELLED'}
        A.select(p["uid"])
        return {'FINISHED'}


class BFA_RIG_OT_tool_toggle(bpy.types.Operator):
    """Build Rig from Assets: drag assets from the shelf onto your model, adjust their handles, Build (click again """ \
        """for the Select tool)"""
    bl_idname = "bfa_rig.tool_toggle"
    bl_label = "Build Rig from Assets"

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_ARMATURE'

    def execute(self, context):
        from . import tool
        if tool.build_on(context):
            bpy.ops.wm.tool_set_by_id(name="builtin.select_box")
            tool.sync()
        else:
            tool.activate(context)
            from . import entry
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
        if not any(b.select for b in context.edit_object.data.edit_bones):
            cls.poll_message_set("Select the bones you want to make an asset of")
            return False
        return True

    def execute(self, context):
        from . import restore, tool, guided_steps
        rig = context.edit_object
        if A.pending():
            self.report({'WARNING'}, rpt_("Assets wait for Build on this armature: Build or Cancel them first "
                                          "(Build Rig from Assets)"))
            return {'CANCELLED'}
        subset = [b.name for b in rig.data.edit_bones if b.select]
        if len(subset) == len(rig.data.edit_bones):
            subset = []
        if not tool.make_on(context):
            tool.activate(context, tool.MAKE_ID)
        try:
            guided_steps.begin(context, rig, subset=subset)
        except Exception as ex:          # a sentence in the report, the traceback in the console
            self.report({'ERROR'}, rpt_("Armature Asset: %s") % restore.plain_error(ex))
            return {'CANCELLED'}
        return {'FINISHED'}


class BFA_RIG_OT_snap_toggle(bpy.types.Operator):
    """Snap handles while they are dragged"""
    bl_idname = "bfa_rig.snap_toggle"
    bl_label = "Snap"
    bl_options = {'REGISTER'}

    @classmethod
    def description(cls, context, properties):          # what Ctrl does depends on the toggle
        on = context.scene.bfa_rig_snap
        if context.scene.tool_settings.use_snap:
            what = tip_("the program's own snap targets, its magnet is on")
        else:
            what = tip_("sockets, joints and the middle of the mesh. The program's magnet adds its own snap targets")
        state, other = (tip_("on"), tip_("move freely")) if on else (tip_("off"), tip_("snap"))
        return tip_("Snap dragged handles: %s. Hold Ctrl while dragging to %s.\nSnaps to %s") % (state, other, what)

    @classmethod
    def poll(cls, context):
        from . import tool
        return tool.build_on(context)

    def execute(self, context):
        context.scene.bfa_rig_snap = not context.scene.bfa_rig_snap
        A._redraw()
        return {'FINISHED'}


class BFA_RIG_OT_asset_save(bpy.types.Operator):
    """Save the armature asset: finish the one being made, or open the details of the active built asset (name, """ \
        """joints) to save it to the shelf"""
    bl_idname = "bfa_rig.asset_save"
    bl_label = "Save Asset"
    bl_options = {'REGISTER'}          # asset_mark takes the undo steps

    @classmethod
    def poll(cls, context):
        if editor_active():
            return True
        return context.mode == 'EDIT_ARMATURE' and _asset_of_bone(context) is not None and not A.pending()

    def execute(self, context):
        from . import asset_details, guided_steps
        if guided_steps.active():
            return bpy.ops.bfa_rig.guided_save()
        if asset_details.active():
            return bpy.ops.bfa_rig.asset_mark('INVOKE_DEFAULT')
        rig = context.edit_object
        coll = rig.data.collections_all[_asset_of_bone(context)]
        if "bfa_rigging_contract" not in coll:
            self.report({'WARNING'}, rpt_("%s is built from a shipped recipe: Start New Asset from Selected Bones "
                                          "makes your own") % coll.name)
            return {'CANCELLED'}
        c = json.loads(coll["bfa_rigging_contract"])
        names = json.loads(coll["bfa_rigging_namemap"]) if "bfa_rigging_namemap" in coll else {}
        for v in c["variants"]:
            for j in v["joints"]:
                j["bone"] = names.get(j["bone"], j["bone"])
            for s in v.get("sockets", []):
                s["bone"] = names.get(s.get("bone", ""), s.get("bone", ""))
        rig.update_from_editmode()
        asset_details.begin(context, rig, c, subset=json.loads(coll["bfa_rigging_bones"]), coll=coll.name,
                            notice=rpt_("An asset dropped into a rig: Save copies its bones into a new armature."))
        return {'FINISHED'}


def _asset_of_bone(context):
    """the name of the built asset the active bone belongs to, else None"""
    rig = context.edit_object
    return A._asset_of_active_bone(rig) if rig is not None and rig.type == 'ARMATURE' else None


# --------------------------------------------------------------------------------------------- the operators, once
def snap_entry(context):
    return ("bfa_rig.snap_toggle", n_("Snap"), 'SNAP_ON' if context.scene.bfa_rig_snap else 'SNAP_OFF', {})


def entries(context):
    """[(operator, text, icon name, properties)] or None for a gap, in the order every place shows them"""
    from . import testdrop, tool
    if tool.make_on(context):
        return make_entries(context)
    if A.pending() and not here(context):          # what waits is on another armature: only the way there works
        return [("bfa_rig.asset_goto", n_("Go to Armature"), 'FORWARD', {})]
    build = n_("Build") if A.pending_new() or not A.pending() else n_("Apply")
    out = [("bfa_rig.build_apply", build, 'RIG_ASSET_BUILD', dict(parents='ASK')),
           ("bfa_rig.build_cancel", n_("Cancel All") if len(A.pending()) > 1 else n_("Cancel"), 'X', {}),
           None,
           ("bfa_rig.build_undo", n_("Undo Handle Step"), 'LOOP_BACK', {}),
           ("bfa_rig.build_redo", n_("Redo Handle Step"), 'LOOP_FORWARDS', {}),
           None,
           ("bfa_rig.asset_adjust", n_("Adjust"), 'TOOL_SETTINGS', {}),
           ("bfa_rig.asset_remove", n_("Remove"), 'RIG_ASSET_REMOVE', {}),
           ("bfa_rig.asset_mirror", n_("Mirror to Other Side"), 'RIG_ASSET_MIRROR_OTHER_SIDE', {})]
    if A.ADJ.get("ask_parent"):
        out[0:2] = [("bfa_rig.build_apply", n_("Replace"), 'RIG_ASSET_BUILD', dict(parents='REPLACE')),
                    ("bfa_rig.build_apply", n_("Keep"), 'PINNED', dict(parents='KEEP')),
                    ("bfa_rig.build_cancel", n_("Cancel"), 'X', {})]
    if testdrop.info(context.edit_object):          # the way back stands first
        again = [] if A.parts() else [("bfa_rig.test_again", n_("Test Drop"), 'PLAY', {})]
        out[0:0] = [("bfa_rig.test_back", n_("Back to Make Asset"), 'LOOP_BACK', {})] + again + [None]
    return out


def make_entries(context):
    """the operators of Make Armature Asset: those of the asset details while one is open, else the ways into one"""
    from . import asset_details, picture, tool
    if tool.guided_on(context):
        return step_entries()
    if tool.details_on(context):
        if asset_details.PE.get("readonly"):
            return [("bfa_rig.asset_duplicate", n_("Duplicate to Edit"), 'DUPLICATE', {}),
                    ("bfa_rig.asset_cancel", n_("Close"), 'X', {})]
        out = [("bfa_rig.asset_save", n_("Save Asset"), 'RIG_ASSET_SAVE', {}),
               ("bfa_rig.asset_test", n_("Test Drop"), 'PLAY', {}), None] + picture.entries() + [None]
        sel = asset_details.selected()
        if sel:          # what works on the selected joint or socket only shows while one is selected
            if sel[0] == "joint":
                out += [("bfa_rig.asset_plug", n_("Set as Plug"), 'PINNED', {}),
                        ("bfa_rig.asset_socket_here", n_("Add Socket"), 'ADD', {})]
            out += [("bfa_rig.asset_remove_joint", n_("Remove"), 'TRASH', {}), None]
        return out + [("bfa_rig.asset_done", n_("Done"), 'CHECKMARK', {}),
                      ("bfa_rig.asset_cancel", n_("Cancel"), 'X', {})]
    out = [("bfa_rig.make_asset", n_("Start New Asset from Selected Bones"), 'RIG_ASSET_START', {}),
           ("bfa_rig.asset_edit", n_("Edit Asset"), 'RIG_ASSET_EDIT', {}), None]
    # these two belong to certain armatures only: they show there, instead of standing greyed out everywhere else
    if BFA_RIG_OT_asset_save.poll(context):
        # opens the details and saves nothing yet, so not the disk of Save Asset
        out.append(("bfa_rig.asset_save", n_("Asset Details"), 'ASSET_MANAGER', {}))
    if bpy.types.BFA_RIG_OT_asset_save_library.poll(context):
        out.append(("bfa_rig.asset_save_library", n_("Save to Library"), 'EXPORT', {}))
    return out


def step_entries():
    """the operators of the guided steps: only those that do something at the step"""
    from . import picture, guided_steps
    st = guided_steps.step()
    step = "bfa_rig.guided_step"
    leave = ("bfa_rig.guided_leave", n_("Leave"), 'X', {})
    if st == "what":
        return [("bfa_rig.guided_template", guided_steps.CARD_LABEL.get(t) or guided_steps.TEMPLATES[t]["label"],
                 guided_steps.CARD_ICON.get(t, 'BONE_DATA'), dict(template=t))
                for t in guided_steps.ORDER] + [None, leave]
    out = [(step, n_("Back"), 'TRIA_LEFT', dict(action='BACK'))]
    if st == "name":
        return out + [None, ("bfa_rig.asset_save", n_("Save Asset"), 'RIG_ASSET_SAVE', {}),
                      None] + picture.entries() + [None, leave]
    out += [(step, n_("Next"), 'TRIA_RIGHT', dict(action='NEXT')),
            (step, n_("Skip"), 'FORWARD', dict(action='SKIP')), None]
    if st == "bend":
        out += [("bfa_rig.guided_bends", n_("Less Bends"), 'REMOVE', dict(delta=-1)),
                ("bfa_rig.guided_bends", n_("More Bends"), 'ADD', dict(delta=1))]
    else:
        at = guided_steps.socket_index()
        # an operator drawn as a checkbox, not the property the sidebar has: the caption names the joint and
        # the answer, and the guide, the menu and the tool shelf only take operators
        out.append(("bfa_rig.guided_socket", n_("Socket Here"),
                    'CHECKBOX_HLT' if at in guided_steps.WZ["sock"] else 'CHECKBOX_DEHLT', dict(index=at)))
    return out + [None, leave]


def emphasised(context):
    """the operators drawn pressed in, as the default of the moment: Edit Asset when the selected bones are an asset"""
    from . import states, tool
    if tool.make_on(context) and not tool.making(context) and states.selected_entry(context):
        return {"bfa_rig.asset_edit"}
    return set()


def flip_entries():
    """the actions on the active asset that depend on what it is"""
    p = A.current()
    if p is None:
        return []
    out = [("bfa_rig.build_flip", n_("Flip Root"), 'RIG_ASSET_FLIP_ROOT', {})] if A.can_flip(p) else []
    if len(p["joint_names"]) >= 3:
        out.append(("bfa_rig.build_flip_bend", n_("Flip Bend"), 'RIG_ASSET_FLIP_BEND', {}))
    return out


def put(layout, idname, text, icon, kwargs, depress=False):
    o = layout.operator(idname, depress=depress, icon=icon, **A.kit_text(text))
    for k, v in kwargs.items():
        setattr(o, k, v)


def activator(context, make):
    """the button that picks one of the two tools, with the picture of the tool's icon"""
    from . import tool
    if make:
        return ("bfa_rig.make_toggle", n_("Make Armature Asset"), 'RIG_MAKE_ASSET', {}), tool.make_on(context)
    return ("bfa_rig.tool_toggle", n_("Build Rig from Assets"), 'RIG_BUILD_FROM_ASSETS', {}), tool.build_on(context)


def draw_menu(layout, context):
    """Armature > Armature Asset: the two tools, then what the active one offers"""
    from . import tool
    for make, words in ((False, n_("Build Rig from Assets Tool")), (True, n_("Make Armature Asset Tool"))):
        (idname, _text, icon, kwargs), _on = activator(context, make)
        put(layout, idname, words, icon, kwargs)
    layout.separator()
    if tool.make_on(context):
        shown = entries(context)
    elif tool.build_on(context):
        shown = entries(context) + [None, snap_entry(context)] + flip_entries()
    else:          # what works without a tool
        shown = [("bfa_rig.asset_adjust", n_("Adjust"), 'TOOL_SETTINGS', {})]
        if A.pending():
            shown.append(("bfa_rig.asset_goto", n_("Go to Armature"), 'FORWARD', {}))
        shown += [None, ("bfa_rig.make_asset", n_("Start New Asset from Selected Bones"), 'RIG_ASSET_START', {}),
                  ("bfa_rig.asset_edit", n_("Edit Asset"), 'RIG_ASSET_EDIT', {})]
    down = emphasised(context)
    for e in shown:
        if e is None:
            layout.separator()
        else:
            put(layout, *e, depress=e[0] in down or (e[0] == "bfa_rig.snap_toggle" and context.scene.bfa_rig_snap))
    if tool.details_on(context):
        draw_menu_details(layout)
    if tool.make_on(context):
        layout.menu("BFA_RIG_MT_made_assets")


def draw_menu_details(layout):
    """what the list of the sidebar does with the selected joint, for a hidden sidebar: its order and its name"""
    from . import asset_details, asset_details_ui
    sel = asset_details.selected()
    if not sel or sel[0] != "joint" or asset_details.PE.get("readonly"):
        return
    layout.separator()
    for words, icon, delta in ((n_("Move Joint Up"), 'TRIA_UP', -1), (n_("Move Joint Down"), 'TRIA_DOWN', 1)):
        o = layout.operator("bfa_rig.asset_move", text=words, icon=icon)
        o.index, o.delta = sel[1], delta
    layout.menu("BFA_RIG_MT_asset_names", text=asset_details_ui.names_title(asset_details.PE["c"]), translate=False)


class BFA_RIG_MT_made_assets(bpy.types.Menu):
    """the assets of the armature being edited: picking one selects its bones"""
    bl_label = "Select Asset Bones"

    def draw(self, context):
        from . import states
        for i, e in enumerate(states.entries(context.edit_object)):
            self.layout.operator("bfa_rig.asset_bones", text=states.words(e), translate=False,
                                 icon=states.ICONS[e["state"]]).index = i


# buttons that keep their words in a narrow tool settings bar
_WORDS = ("bfa_rig.build_apply", "bfa_rig.build_cancel", "bfa_rig.test_back", "bfa_rig.asset_goto",
          "bfa_rig.make_asset")


def _bar(layout, context):
    """the operators as buttons of the tool settings bar. Snap and the flips follow the handle steps; Remove is last
    and apart, as it is destructive"""
    from . import overlay
    w = context.region.width / max(0.5, context.preferences.view.ui_scale)
    shown = entries(context)
    own = [snap_entry(context)] + (flip_entries() if here(context) else [])
    ids = [e[0] if e else None for e in shown]
    if "bfa_rig.asset_remove" in ids:
        shown.insert(ids.index("bfa_rig.asset_remove"), None)
        i = ids.index("bfa_rig.asset_adjust")
        shown[i:i] = own + [None]
    else:          # what waits is on another armature
        shown += [None] + own
    row = layout.row(align=True)
    for e in shown:
        if e is None:
            row = layout.row(align=True)
            continue
        idname, text, icon, kwargs = e
        if idname == "bfa_rig.asset_mirror":          # beside the X-Axis Mirror button: draw_mirror_beside_x
            continue
        snap = idname == "bfa_rig.snap_toggle"
        # a narrow bar keeps the answers in words and the rest as icons; Snap is an icon everywhere, as a magnet is
        if snap or (w < 1500 and idname not in _WORDS):
            text = ""
        where = row
        # a word that grows to "Cancel All" would push the buttons after it away from under the pointer: a second click
        # on undo would land on redo. The button keeps the room of the longer word, as in the guide; a bar with no room
        # to spare keeps the shorter word
        if idname == "bfa_rig.build_cancel":
            if w < 800:
                text = n_("Cancel")
            else:
                where = row.row(align=True)
                where.ui_units_x = overlay.width_of(iface_("Cancel All", i18n_contexts.operator_default),
                                                    overlay.font()) / overlay.unit() + 1.8
        put(where, idname, text, icon, kwargs, depress=snap and context.scene.bfa_rig_snap)


def draw_settings(layout, context):
    """the tool settings of Build Rig from Assets: the active asset's name and the operators as shorthand. Options are
    in the stock Options popover (draw_options)"""
    # the sidebar's Tool tab and the Properties editor call this too: they hold properties, and their Options panel
    # has those
    if context.region.type != 'TOOL_HEADER':
        return
    w = context.region.width / max(0.5, context.preferences.view.ui_scale)
    p = A.current() if here(context) else None
    if p is not None and w >= 800:
        if p["kind"] == "new":
            words = iface_("%s (not built)") % p["label"]
        else:
            words = iface_("%s (changed)") % p["label"] if A.changed(p) else p["label"]
        layout.label(text=words, translate=False)
    _bar(layout, context)


def draw_make_settings(layout, context):
    """the tool settings of Make Armature Asset: its operators in the tool's own group, nothing after Options"""
    from . import tool, guided_steps
    # the sidebar's Tool tab and the Properties editor call this too: they hold properties
    if context.region.type != 'TOOL_HEADER':
        return
    if tool.guided_on(context):          # a step has controls of its own (what is it, bends, socket, name)
        guided_steps.draw_header(layout, context)
        return
    w = context.region.width / max(0.5, context.preferences.view.ui_scale)
    down = emphasised(context)
    row = layout.row(align=True)
    for e in entries(context):
        if e is None:
            row = layout.row(align=True)
            continue
        idname, text, icon, kwargs = e
        # a narrow bar keeps the start and the default of the moment in words and the rest as icons
        if w < 1500 and idname not in _WORDS and idname not in down:
            text = ""
        put(row, idname, SHORT.get(text, text) if idname == "bfa_rig.make_asset" else text, icon, kwargs,
            depress=idname in down)


def draw_mirror_beside_x(layout, context):
    """Mirror to Other Side in the row of the stock X-Axis Mirror button. space_view3d.py calls this: an add-on can
    only append to the tool header, which lands after Options"""
    from . import tool
    if context.region.type != 'TOOL_HEADER' or not tool.build_on(context):
        return
    if here(context) and A.current() is not None:
        put(layout, "bfa_rig.asset_mirror", "", 'RIG_ASSET_MIRROR_OTHER_SIDE', {})


def draw_options(self, context):
    """appended to the stock Options panel of Armature Edit Mode: the tool's options"""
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
    col.label(text=p["label"], translate=False)
    end = p["side"].split(".")[0]          # "L.001" is a left one too
    side = dict(L=n_("Left"), R=n_("Right"), C=n_("Middle")).get(end, p["side"] or n_("None"))
    from . import contract
    kind = p["variant"]
    if kind not in contract.SHIPPED_IDS and kind in contract.REG:          # an own asset's variant is its name
        kind = contract.REG[kind]["contract"]["kind"]
    # the two shipped chains keep their variant id as kind: show the name the Variant list gives them
    from . import drop
    variants = {vid: label for vid, label, _d in drop._VARIANT_ITEMS}
    kind = variants[kind] if kind in ("chain2", "chain3") else kind.replace("_", " ").title()
    _wrapped(col, iface_("Kind: %s   Side: %s") % (A.kit_(kind), iface_(side)))
    if p.get("model") is not None:          # flat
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
                _wrapped(col, iface_("Binding is off: %s") % "; ".join(sk["reasons"]))
        elif sk.get("refused"):
            _wrapped(col, iface_("The mesh is not bound: %s") % sk["refused"])
        if p.get("guess_text"):
            _wrapped(col, iface_("Guess: %s") % p["guess_text"])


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
    p = A.current() if here(context) else None
    if p is None or p.get("model") is None:          # a flat cutout is not read by thickness: no limit to set
        col.prop(wm, "bfa_rig_max_radius", text="Limb radius limit")


class VIEW3D_PT_bfa_rig_asset(bpy.types.Panel):
    """properties only, and only while the tool is at work: the operators are in the tool shelf"""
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
    """properties only: the asset being made with its list of joints, and the assets of this armature"""
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Rig"
    bl_label = "Make Armature Asset"

    @classmethod
    def poll(cls, context):
        from . import tool
        return tool.make_on(context)

    def draw(self, context):
        from . import asset_details_ui, picture, states, tool, guided_steps
        lay = self.layout
        if tool.guided_on(context):
            if guided_steps.step() == "name":
                picture.draw(lay, context)
            guided_steps.draw_sidebar(lay.column(), context)          # properties only: the buttons are elsewhere
        elif tool.details_on(context):
            picture.draw(lay, context)
            asset_details_ui.draw_settings(lay, context)
            lay.separator()
        states.draw_list(lay, context)
        lay.separator()
        addon = context.preferences.addons.get(__package__)          # none in a script run without the add-on enabled
        lay.label(text="Asset library folder")          # above the field: beside it the words are cut off
        if addon is not None:
            lay.prop(addon.preferences, "library_folder", text="")
        else:
            lay.prop(context.window_manager, "bfa_rig_library_folder", text="")


class _ShelfEntry:
    """an entry of draw_entries that can be drawn pressed in and can carry a tool's icon"""
    poll = True

    def __init__(self, e, depress=False):
        self.e, self.depress = e, depress

    def draw(self, layout, *, as_icon):
        idname, text, icon, kwargs = self.e
        put(layout, idname, "" if as_icon else text, icon, kwargs, depress=self.depress)


SHORT = {
    "Start New Asset from Selected Bones": n_("Start"),
    "Mirror to Other Side": n_("Mirror"),
    "Duplicate to Edit": n_("Duplicate"),
    "Save to Library": n_("To Library"),
    "Build Rig from Assets": n_("Build Rig"),
    "Make Armature Asset": n_("Make Asset"),
    "Back to Make Asset": n_("Back"),
    "Undo Handle Step": n_("Undo"),
    "Redo Handle Step": n_("Redo"),
    "Go to Armature": n_("Go to"),
    "Set as Plug": n_("Plug"),
    "Add Socket": n_("Socket"),
    "Capture Picture": n_("Capture"),
    "Load Picture": n_("Load"),
    "Clear Picture": n_("Clear"),
    "Less Bends": n_("Less"),
    "More Bends": n_("More"),
    "Socket Here": n_("Socket")}


class _ShelfPanel:
    """the tool shelf tab "Rig": text buttons when wide, icons when narrow, as the other tool shelf panels"""
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'TOOLS'
    bl_category = "Rig"
    bl_context = "armature_edit"
    make = False

    @classmethod
    def poll(cls, context):
        return bool(getattr(context.space_data, "show_toolshelf_tabs", False))

    def shown(self, context):
        """the panel's operators: what the tool shows elsewhere while it is active, else only those that work from
        here and pick the tool themselves"""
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
            items.append(_ShelfEntry((e[0], SHORT.get(e[1], e[1]), e[2], e[3]),
                                     e[0] in down or (e[0] == "bfa_rig.snap_toggle" and context.scene.bfa_rig_snap)))
        draw_entries(self.layout, context, items)


class VIEW3D_PT_bfa_rig_tools_build(_ShelfPanel, bpy.types.Panel):
    bl_idname = "VIEW3D_PT_bfa_rig_tools_build"
    bl_label = "Build Rig"          # short: a narrow tool shelf cuts a longer title

    def shown(self, context):
        from . import tool
        if tool.build_on(context):
            return entries(context) + [None, snap_entry(context)] + flip_entries()
        out = []
        if A.has_assets(context.edit_object):
            out.append(("bfa_rig.asset_adjust", n_("Adjust"), 'TOOL_SETTINGS', {}))
        if A.pending():
            out.append(("bfa_rig.asset_goto", n_("Go to Armature"), 'FORWARD', {}))
        return out


class VIEW3D_PT_bfa_rig_tools_make(_ShelfPanel, bpy.types.Panel):
    bl_idname = "VIEW3D_PT_bfa_rig_tools_make"
    bl_label = "Asset"          # "Make Asset" is cut in the middle of the word
    make = True

    def shown(self, context):
        from . import tool
        if tool.make_on(context):
            return make_entries(context)
        return [("bfa_rig.make_asset", n_("Start New Asset from Selected Bones"), 'RIG_ASSET_START', {}),
                ("bfa_rig.asset_edit", n_("Edit Asset"), 'RIG_ASSET_EDIT', {})]


# --------------------------------------------------------------------------------------------- properties of the asset
def _get_parent(_wm):
    p = A.current()
    return bool(p and p.get("parent"))


def _set_parent(_wm, v):
    p = A.current()
    if p is not None and p["kind"] == "new":
        p["parent"] = v
        A._redraw()


def _get_skin(_wm):
    p = A.current()
    return bool(p and p.get("skin"))


def _set_skin(_wm, v):
    p = A.current()
    if p is not None and p["kind"] == "new":
        p["skin"] = v
        A._redraw()


classes = (BFA_RIG_OT_build_apply, BFA_RIG_OT_build_cancel, BFA_RIG_OT_build_undo, BFA_RIG_OT_build_redo,
           BFA_RIG_OT_build_flip, BFA_RIG_OT_build_flip_bend, BFA_RIG_OT_asset_remove,
           BFA_RIG_OT_asset_mirror, BFA_RIG_OT_asset_adjust, BFA_RIG_OT_tool_toggle, BFA_RIG_OT_snap_toggle,
           BFA_RIG_OT_make_toggle, BFA_RIG_OT_make_asset, BFA_RIG_OT_asset_save, BFA_RIG_MT_made_assets,
           VIEW3D_PT_bfa_rig_asset, VIEW3D_PT_bfa_rig_make, VIEW3D_PT_bfa_rig_tools_build,
           VIEW3D_PT_bfa_rig_tools_make, BFA_RIG_OT_asset_goto)


def register():
    wm = bpy.types.WindowManager
    wm.bfa_rig_adj_parent = BoolProperty(
        name="Parent to bones", description="Parent the objects (or the flat pieces) to the new bones",
        get=_get_parent, set=_set_parent)
    wm.bfa_rig_adj_skin = BoolProperty(
        name="Bind mesh", description="Bind the mesh to the new bones with automatic weights",
        get=_get_skin, set=_set_skin)
    # kept in the file beside the program's own tool settings (an add-on cannot add to ToolSettings itself)
    bpy.types.Scene.bfa_rig_snap = BoolProperty(
        name="Snap", default=True,
        description="Snap dragged handles to sockets, joints and the middle of the mesh. "
                    "Ctrl while dragging inverts it")
    wm.bfa_rig_adj_snap = BoolProperty(
        name="To the middle of the mesh", default=True, options={'SKIP_SAVE'},
        description="A new asset's handle dragged over the mesh goes to the middle of it")
    wm.bfa_rig_adj_gizmo = BoolProperty(
        name="Gizmo", description="Show move arrows on the selected handles", default=False, options={'SKIP_SAVE'},
        update=lambda _self, _context: A._redraw())
    from bl_ui.space_toolsystem_common import ToolSelectPanelHelper
    # the Tweak tool's own icon: tool icons have no name a property could ask for, only the number they load to
    tweak = ToolSelectPanelHelper._icon_value_from_icon_handle("ops.generic.select")
    wm.bfa_rig_adj_mode = EnumProperty(
        name="Drag", default='TWEAK', options={'SKIP_SAVE'}, update=lambda _self, _context: A._redraw(),
        translation_context=A.KIT_CTX,          # not the drag of air resistance
        items=[('TWEAK', "Tweak", "A click-drag selects the handle under the cursor and moves it", tweak, 0),
               ('MOVE', "Move Selected", "A drag anywhere moves the selected handles and never changes the selection",
                'RIG_HANDLE_MOVE_SELECTED', 1)])
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.VIEW3D_PT_tools_armatureedit_options.append(draw_options)


def unregister():
    bpy.types.VIEW3D_PT_tools_armatureedit_options.remove(draw_options)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    wm = bpy.types.WindowManager
    for n in ("bfa_rig_adj_parent", "bfa_rig_adj_skin", "bfa_rig_adj_snap", "bfa_rig_adj_gizmo", "bfa_rig_adj_mode"):
        delattr(wm, n)
    del bpy.types.Scene.bfa_rig_snap
