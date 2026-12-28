# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
The operators of Build Rig from Assets and the places that show them.

  tool shelf (tab Rig)   the panel "Build Rig" with the operators, Armature Edit Mode only
  tool settings          the active asset's name and the same operators as shorthand, the flips beside the mirror
                         button, the options in the stock Options popover
  sidebar (tab Rig)      properties only, while the tool is active: the selected asset and the next drop
  Armature menu          the tool and its operators (sub-menu Armature Asset)

Every operator is reachable with the sidebar hidden. The session behind them is in adjust.py.
"""
import textwrap

import bpy
from bpy.app.translations import pgettext_iface as iface_, pgettext_rpt as rpt_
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
        return rpt_("Replace the parents? Kept pieces will not follow")
    if len(q) == 1:
        return rpt_("Replace 1 parent? Kept pieces will not follow")
    return rpt_("Replace %d parents? Kept pieces will not follow") % len(q)


def _wrapped(layout, text, width=44):
    for line in textwrap.wrap(text, width):
        layout.label(text=line, translate=False)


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
        A.ADJ["replace_parents"] = self.parents != 'KEEP'
        from . import tool
        from . import testdrop
        try:          # Build stays in Edit Mode and hands over to the Tweak tool; a test drop keeps the build tool
            text = tool.file_step(context, "Build", lambda: A.apply(context),
                                  tweak=not testdrop.info(context.edit_object))
        except Exception as ex:
            from . import restore
            # a sentence for the artist; the traceback goes to the console
            self.report({'ERROR'}, rpt_("Armature Asset: %s") % restore.plain_error(ex))
            return {'CANCELLED'}
        self.report({'INFO'}, rpt_("%s. Ctrl+Z: back to the waiting assets") % text)
        return {'FINISHED'}


class BFA_RIG_OT_adjust_cancel(Heard, bpy.types.Operator):
    """Give up what is not built: waiting assets go, moved handles go back (asks first when more than one waits)"""
    bl_idname = "bfa_rig.adjust_cancel"
    bl_label = "Cancel"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return _Session.poll(context) and (bool(A.pending()) or bool(A.ADJ.get("ask_parent")))

    def invoke(self, context, event):
        n = len(A.pending())
        if n > 1 and not A.ADJ.get("ask_parent"):          # several assets' worth of work is not dropped by one click
            # BFA - slice 6 (#7201): "Ctrl+Z brings them back"
            message = rpt_("Give up the %d assets that are not built? Undo Handle Step brings them back") % n
            return context.window_manager.invoke_confirm(self, event, title="Cancel All", message=message,
                                                         confirm_text="Cancel All", icon='WARNING')
        return self.execute(context)

    def execute(self, context):
        if A.ADJ.get("ask_parent"):
            A.ADJ["ask_parent"] = False
            A._redraw()
            return {'FINISHED'}
        n = A.cancel()
        # BFA - slice 6 (#7201): "(Ctrl+Z brings them back)"
        self.report({'INFO'}, rpt_("Cancelled: %d not built (Undo Handle Step brings them back)") % n)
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
            return context.window_manager.invoke_confirm(self, event, title="Cancel All", message=message,
                                                         confirm_text="Cancel All", icon='WARNING')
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
        if p.get("model") is not None:          # the pieces of a flat limb turn round with the joints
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
    """Bend the chain to the other side"""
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
            # of an arm or a leg only the elbow or knee changes sides, across the line from the root to the wrist or
            # ankle: across the line to the last joint (toe, finger tips) the ankle would go along and leave the foot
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
            # BFA - slice 6 (#7201): "(Ctrl+Z brings it back)"
            self.report({'INFO'}, rpt_("%s removed (Undo Handle Step brings it back)") % A.remove_new(p["uid"]))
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


# BFA - slice 8 (#7201): BFA_RIG_OT_asset_mirror goes here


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
    # BFA - slice 6 (#7201): "drag assets from the shelf onto your model, adjust their handles, Build"
    """Build Rig from Assets: build, flip or remove the assets that wait on this armature (click again for the """ \
        """Select tool)"""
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
            # BFA - slice 6 (#7201): entry.show_shelf(context), there is no armature asset shelf to show yet
        return {'FINISHED'}


# BFA - slice 10 (#7201): BFA_RIG_OT_make_toggle, BFA_RIG_OT_make_asset go here
# BFA - slice 8 (#7201): BFA_RIG_OT_snap_toggle goes here
# BFA - slice 10 (#7201): BFA_RIG_OT_asset_save goes here


# --------------------------------------------------------------------------------------------- the operators, once
# BFA - slice 8 (#7201): snap_entry() goes here
def entries(context):
    """[(operator, text, icon name or number, properties)] or None for a gap, in the order every place shows them"""
    from . import testdrop
    # BFA - slice 10 (#7201): the Make tool's operators (make_entries) when it is the active one
    if A.pending() and not here(context):          # what waits is on another armature: only the way there works
        return [("bfa_rig.asset_goto", "Go to Armature", 'FORWARD', {})]
    build = "Build" if A.pending_new() or not A.pending() else "Apply"
    out = [("bfa_rig.adjust_apply", build, 'CHECKMARK', dict(parents='ASK')),
           ("bfa_rig.adjust_cancel", "Cancel All" if len(A.pending()) > 1 else "Cancel", 'X', {}),
           None,
           ("bfa_rig.adjust_undo", "Undo Handle Step", 'LOOP_BACK', {}),
           ("bfa_rig.adjust_redo", "Redo Handle Step", 'LOOP_FORWARDS', {}),
           None,
           ("bfa_rig.asset_adjust", "Adjust", 'TOOL_SETTINGS', {}),
           ("bfa_rig.asset_remove", "Remove", 'TRASH', {})]
    # BFA - slice 8 (#7201): ("bfa_rig.asset_mirror", "Mirror to Other Side", 'MOD_MIRROR', {})
    if A.ADJ.get("ask_parent"):
        out[0:2] = [("bfa_rig.adjust_apply", "Replace", 'CHECKMARK', dict(parents='REPLACE')),
                    ("bfa_rig.adjust_apply", "Keep", 'PINNED', dict(parents='KEEP')),
                    ("bfa_rig.adjust_cancel", "Cancel", 'X', {})]
    if testdrop.info(context.edit_object):          # the way back stands first
        again = [] if A.parts() else [("bfa_rig.test_again", "Test Drop", 'PLAY', {})]
        out[0:0] = [("bfa_rig.test_back", "Back to Make Asset", 'LOOP_BACK', {})] + again + [None]
    return out


def flip_entries():
    """the actions on the active asset that have their own button by the mirror control"""
    p = A.current()
    if p is None:
        return []
    out = [("bfa_rig.adjust_flip", "Flip Root", 'ARROW_LEFTRIGHT', {})] if p["kind"] == "new" else []
    if len(p["joint_names"]) >= 3:
        out.append(("bfa_rig.adjust_flip_bend", "Flip Bend", 'UV_SYNC_SELECT', {}))
    return out


def put(layout, idname, text, icon, kwargs, depress=False):
    # a tool's own icon has a number, no name
    kw = dict(icon_value=icon) if isinstance(icon, int) else dict(icon=icon)
    o = layout.operator(idname, text=text, depress=depress, **kw)
    for k, v in kwargs.items():
        setattr(o, k, v)


def activator(context, make):
    """the button that picks the tool, with the tool's own icon"""
    from . import tool
    # BFA - slice 10 (#7201): the button of Make Armature Asset when `make`
    return ("bfa_rig.tool_toggle", "Build Rig from Assets", tool.icon_value(tool.ICON), {}), tool.build_on(context)


def draw_menu(layout, context):
    """Armature > Armature Asset: the tool, then what it offers"""
    from . import tool
    (idname, _text, icon, kwargs), _on = activator(context, False)
    put(layout, idname, "Build Rig from Assets Tool", icon, kwargs)
    # BFA - slice 10 (#7201): the entry of the Make tool
    layout.separator()
    if tool.tool_on(context):
        shown = entries(context) + [None] + flip_entries()
        # BFA - slice 8 (#7201): snap_entry(context) before the flips
    else:          # what works without the tool
        shown = [("bfa_rig.asset_adjust", "Adjust", 'TOOL_SETTINGS', {})]
        if A.pending():
            shown.append(("bfa_rig.asset_goto", "Go to Armature", 'FORWARD', {}))
        # BFA - slice 10 (#7201): make_asset
    for e in shown:
        if e is None:
            layout.separator()
        else:
            put(layout, *e)


# buttons that keep their words in a narrow tool settings bar
_WORDS = ("bfa_rig.adjust_apply", "bfa_rig.adjust_cancel", "bfa_rig.test_back", "bfa_rig.asset_goto")


def _bar(layout, context):
    """the operators as buttons of the tool settings bar"""
    w = context.region.width / max(0.5, context.preferences.view.ui_scale)
    row = layout.row(align=True)
    for e in entries(context):
        if e is None:
            row = layout.row(align=True)
            continue
        idname, text, icon, kwargs = e
        # BFA - slice 8 (#7201): skip asset_mirror, it stands beside the stock X-Axis Mirror button
        # a narrow bar keeps the answers in words and the rest as icons
        put(row, idname, text if (w >= 1500 or idname in _WORDS) else "", icon, kwargs)


def draw_settings(layout, context):
    """the tool settings of Build Rig from Assets: the active asset's name and the operators as shorthand. Options are
    in the stock Options popover (draw_options)"""
    w = context.region.width / max(0.5, context.preferences.view.ui_scale)
    p = A.current() if here(context) else None
    if p is not None and w >= 800:
        if p["kind"] == "new":
            words = iface_("%s (not built)") % p["label"]
        else:
            words = iface_("%s (changed)") % p["label"] if A.changed(p) else p["label"]
        layout.label(text=words, translate=False)
    _bar(layout, context)


def draw_side_header(self, context):
    """appended to the tool header: the active asset's flips next to the stock mirror button and Options"""
    from . import tool
    if not tool.build_on(context) or context.region.type != 'TOOL_HEADER' or not here(context):
        return
    w = context.region.width / max(0.5, context.preferences.view.ui_scale)
    row = self.layout.row(align=True)
    # BFA - slice 8 (#7201): the Snap button before the flips, Mirror to Other Side after them
    for idname, text, icon, kwargs in flip_entries():
        put(row, idname, text if w >= 1500 else "", icon, kwargs)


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
    if tool.HANDLES:          # BFA - slice 6 (#7201): without HANDLES
        draw_tool_properties(lay, context)


def draw_asset_properties(layout, context):
    p = A.current()
    if p is None:
        return
    wm = context.window_manager
    col = layout.column()
    col.label(text=p["label"], translate=False)
    end = p["side"].split(".")[0]          # "L.001" is a left one too
    side = dict(L="Left", R="Right", C="Middle").get(end, p["side"] or "None")
    kind = p["variant"].replace("_", " ").title()
    col.label(text=iface_("Kind: %s   Side: %s") % (iface_(kind), iface_(side)), translate=False)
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
        if p.get("guess_text"):
            _wrapped(col, iface_("Guess: %s") % p["guess_text"])


def draw_tool_properties(layout, context):
    wm = context.window_manager
    col = layout.column()
    # BFA - slice 8 (#7201): the Snap checkbox (scene) and its child bfa_rig_adj_snap
    col.prop(wm, "bfa_rig_adj_gizmo")
    col.row(align=True).prop(wm, "bfa_rig_adj_mode", expand=True)


def draw_drop_properties(layout, context):
    wm = context.window_manager
    col = layout.column()
    col.prop(wm, "bfa_rig_variant", text="Variant")
    col.prop(wm, "bfa_rig_flip_root", text="Flip root end")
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
        # BFA - slice 6 (#7201): return tool.build_on(context); without HANDLES there is nothing else to show
        return tool.build_on(context) and (tool.HANDLES or (here(context) and A.current() is not None))

    def draw(self, context):
        from . import tool
        lay = self.layout
        if here(context) and A.current() is not None:
            draw_asset_properties(lay, context)
            lay.separator()
        if not tool.HANDLES:          # BFA - slice 6 (#7201): without HANDLES
            return
        draw_tool_properties(lay, context)
        lay.separator()
        lay.label(text="For the next asset dropped")
        draw_drop_properties(lay, context)


# BFA - slice 10 (#7201): VIEW3D_PT_bfa_rig_make goes here


class _ShelfEntry:
    """an entry of draw_entries that can be drawn pressed in and can carry a tool's icon"""
    poll = True

    def __init__(self, e, depress=False):
        self.e, self.depress = e, depress

    def draw(self, layout, *, as_icon):
        idname, text, icon, kwargs = self.e
        put(layout, idname, "" if as_icon else text, icon, kwargs, depress=self.depress)


SHORT = {"Start New Asset from Selected Bones": "Start", "Mirror to Other Side": "Mirror",
         "Duplicate to Edit": "Duplicate", "Save to Library": "To Library", "Build Rig from Assets": "Build Rig",
         "Make Armature Asset": "Make Asset", "Back to Make Asset": "Back", "Undo Handle Step": "Undo",
         "Redo Handle Step": "Redo", "Go to Armature": "Go to"}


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
        items = [_ShelfEntry((e[0], SHORT.get(e[1], e[1]), e[2], e[3]), on), Separator]
        for e in self.shown(context):
            if e is None:
                items.append(Separator)
                continue
            items.append(_ShelfEntry((e[0], SHORT.get(e[1], e[1]), e[2], e[3])))
        draw_entries(self.layout, context, items)


class VIEW3D_PT_bfa_rig_tools_build(_ShelfPanel, bpy.types.Panel):
    bl_idname = "VIEW3D_PT_bfa_rig_tools_build"
    bl_label = "Build Rig"          # short: a narrow tool shelf cuts a longer title

    def shown(self, context):
        from . import tool
        if tool.build_on(context):
            return entries(context) + [None] + flip_entries()
            # BFA - slice 8 (#7201): snap_entry(context) before the flips
        out = []
        if A.has_assets(context.edit_object):
            out.append(("bfa_rig.asset_adjust", "Adjust", 'TOOL_SETTINGS', {}))
        if A.pending():
            out.append(("bfa_rig.asset_goto", "Go to Armature", 'FORWARD', {}))
        return out


# BFA - slice 10 (#7201): VIEW3D_PT_bfa_rig_tools_make goes here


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


classes = (BFA_RIG_OT_adjust_apply, BFA_RIG_OT_adjust_cancel, BFA_RIG_OT_adjust_undo, BFA_RIG_OT_adjust_redo,
           BFA_RIG_OT_adjust_flip, BFA_RIG_OT_adjust_flip_bend, BFA_RIG_OT_asset_remove, BFA_RIG_OT_asset_adjust,
           BFA_RIG_OT_tool_toggle, VIEW3D_PT_bfa_rig_asset, VIEW3D_PT_bfa_rig_tools_build, BFA_RIG_OT_asset_goto)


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
        items=[('TWEAK', "Tweak", "A click-drag selects the handle under the cursor and moves it", tweak, 0),
               ('MOVE', "Move Selected", "A drag anywhere moves the selected handles and never changes the selection",
                'TRANSFORM_MOVE', 1)])
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.VIEW3D_HT_tool_header.append(draw_side_header)
    bpy.types.VIEW3D_PT_tools_armatureedit_options.append(draw_options)


def unregister():
    bpy.types.VIEW3D_HT_tool_header.remove(draw_side_header)
    bpy.types.VIEW3D_PT_tools_armatureedit_options.remove(draw_options)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    wm = bpy.types.WindowManager
    for n in ("bfa_rig_adj_parent", "bfa_rig_adj_skin", "bfa_rig_adj_snap", "bfa_rig_adj_gizmo", "bfa_rig_adj_mode"):
        delattr(wm, n)
    del bpy.types.Scene.bfa_rig_snap
