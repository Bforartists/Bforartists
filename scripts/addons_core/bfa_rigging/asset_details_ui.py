# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""The operators of the asset details, the list of joints and sockets the sidebar shows, the entry of the asset shelf's
context menu and the add-on preferences. The session, the handles, the drawing and the saving are in asset_details.py;
the tool shelf, tool settings and menu that show these operators are in tool_ui.py.
"""
import copy
import json
import os
import bpy
from mathutils import Vector
from bpy.props import BoolProperty, EnumProperty, IntProperty, StringProperty
from bpy.app.translations import pgettext_iface as iface_, pgettext_n as n_, pgettext_rpt as rpt_

from . import asset_details as P
from . import contract as C
from . import drop
from . import session as A

from .heard import Heard

PE = P.PE


def kit_part_rig(context):
    """(rig, collection name) of a built armature part under the active bone (or the only one), else (None, None)"""
    ob = context.object
    if ob is None or ob.type != 'ARMATURE':
        return None, None
    colls = [c for c in ob.data.collections_all if "bfa_rigging_contract" in c and c.get(
        "bfa_rigging_builder") == "armature"]
    if not colls:
        return None, None
    b = ob.data.bones.active
    if b is not None:
        for c in colls:                         # the part whose bones include the active bone
            try:
                if b.name in json.loads(c["bfa_rigging_bones"]):
                    return ob, c.name
            except (KeyError, ValueError):          # a damaged record names no bones
                pass
    if b is not None and "bfa_rig_part" in b:
        for c in colls:
            if "bfa_rig_id" in c and int(c["bfa_rig_id"]) == int(b["bfa_rig_part"]):
                return ob, c.name
    return ob, colls[0].name


def _wrapped(layout, text, width=28):          # what the sidebar shows at its default width
    for line in A.wrapped(text, width):
        layout.label(text=line, translate=False)          # translated where it was written


def draw_settings(layout, context):
    """the asset's name, label, kind, sides, plug and finder; the joints and sockets with their small list buttons; what
    is missing, in plain words. The actions are in the tool shelf, the tool settings and the Armature menu"""
    wm = context.window_manager
    c = PE["c"]
    v = P.view()
    ro = PE.get("readonly")
    col = layout.column()
    col.enabled = not ro
    col.prop(wm, "bfa_rig_pe_name")
    col.prop(wm, "bfa_rig_pe_label")
    col.prop(wm, "bfa_rig_pe_kind")
    col.prop(wm, "bfa_rig_pe_sides")
    col.prop(wm, "bfa_rig_pe_accepts", text="Plug")
    col.prop(wm, "bfa_rig_pe_use")
    if PE.get("notice"):
        _wrapped(layout, PE["notice"])
    layout.label(text=iface_("Joints (%d)") % len(v["joints"]), translate=False)
    plug = c["plug"].get("joint")
    sel = PE.get("sel")
    col = layout.column(align=True)
    for i, j in enumerate(v["joints"]):
        row = col.row(align=True)
        words = "%d %s%s" % (i + 1, A.shown(j["label"], iface_), iface_(" (plug)") if j["id"] == plug else "")
        o = row.operator("bfa_rig.asset_select", text=words, translate=False,
                         icon='RADIOBUT_ON' if sel == ("joint", i) else 'RADIOBUT_OFF')
        o.kind, o.index = 'joint', i
        if not ro:
            o = row.operator("bfa_rig.asset_move", text="", icon='TRIA_UP')
            o.index, o.delta = i, -1
            o = row.operator("bfa_rig.asset_move", text="", icon='TRIA_DOWN')
            o.index, o.delta = i, 1
    if sel and sel[0] == "joint" and not ro and sel[1] < len(v["joints"]):
        layout.prop(wm, "bfa_rig_pe_joint_name", text="Joint")
        layout.menu("BFA_RIG_MT_asset_names", text=names_title(c), translate=False)
    if v.get("sockets"):
        layout.label(text=iface_("Sockets (%d)") % len(v["sockets"]), translate=False)
        col = layout.column(align=True)
        kinds = {a: b for a, b, _d in C.SOCKET_KINDS}
        for k, s in enumerate(v["sockets"]):
            row = col.row(align=True)
            words = "%s %s" % (iface_(kinds.get(s["kind"], s["kind"])), s.get("side", ""))
            o = row.operator("bfa_rig.asset_select", text=words, translate=False,
                             icon='RADIOBUT_ON' if sel == ("socket", k) else 'RADIOBUT_OFF')
            o.kind, o.index = 'socket', k
            if not ro:
                o = row.operator("bfa_rig.asset_remove_joint", text="", icon='X')
                o.kind, o.index = 'socket', k
    if not ro:
        layout.label(text="A click on a bone end adds")
        layout.prop(wm, "bfa_rig_pe_click", expand=True)
        if wm.bfa_rig_pe_click == 'SOCKET':          # the socket's options collapse while joints are added
            layout.prop(wm, "bfa_rig_pe_sock_kind", text="Kind")
            layout.prop(wm, "bfa_rig_pe_sock_side", text="Side")
    extra = "" if ro else P.limb_warning()
    if extra:
        _wrapped(layout, extra)
    msgs = [m for m in PE.get("messages") or [] if m != extra]
    if msgs:
        layout.label(text="What is missing")
        for m in msgs:
            _wrapped(layout, m)


def names_title(c):
    """the title of the menu of joint names: the kind the asset is"""
    kind = {k: label for k, label, _d in C.KINDS}.get(c["kind"], n_("this kind"))
    return iface_("Names for %s") % A.kit_(kind)


class BFA_RIG_MT_asset_names(bpy.types.Menu):
    bl_label = "Names"

    def draw(self, context):
        if not P.active():
            return
        for n in C.NAMES_BY_KIND.get(PE["c"]["kind"], C.NAMES_BY_KIND["chain"]):
            o = self.layout.operator("bfa_rig.asset_set_name", icon='RADIOBUT_OFF', **A.kit_text(C.label_from_id(n)))
            o.name = n


# --------------------------------------------------------------------------------------------- operators
class _Active:
    @classmethod
    def poll(cls, context):
        return P.active()


class _Editing(_Active):
    @classmethod
    def poll(cls, context):
        return P.active() and not PE.get("readonly")


class BFA_RIG_OT_asset_edit(Heard, bpy.types.Operator):
    """Open the details of an armature asset again: one made here, one from an asset library file, or one """ \
        """dropped into a rig (a shipped asset opens read-only)"""
    bl_idname = "bfa_rig.asset_edit"
    bl_label = "Edit Armature Asset"
    bl_options = {'REGISTER'}
    asset_library_type: EnumProperty(
        items=[('ALL', "All", "", 2), ('LOCAL', "Local", "", 1), ('ESSENTIALS', "Essentials", "", 3),
               ('ONLINE_ESSENTIALS', "Online Essentials", "", 4), ('CUSTOM', "Custom", "", 100)],
        default='LOCAL', options={'HIDDEN', 'SKIP_SAVE'})
    asset_library_identifier: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    relative_asset_identifier: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        if P.active() or context.mode not in {'OBJECT', 'POSE', 'EDIT_ARMATURE'}:
            return False
        ob = context.object
        if ob is not None and (not ob.is_editable or ob.override_library is not None):
            ob = None          # a linked or overridden armature has no Edit Mode
        from . import states
        if getattr(context, "asset", None) is not None or states.selected_entry(context) is not None:
            return True
        return bool(ob is not None and ob.type == 'ARMATURE' and (C.has(ob) or kit_part_rig(context)[0] is not None))

    def execute(self, context):
        if self.relative_asset_identifier or getattr(context, "asset", None) is not None:
            return self._from_asset(context)
        ob = context.object
        from . import states          # selected bones that are an asset of their own open that one
        e = states.selected_entry(context)
        if e is not None and e["rec"] is not None and not e["whole"]:
            P.begin(context, ob, copy.deepcopy(e["rec"]["contract"]), subset=sorted(e["bones"]))
            return {'FINISHED'}
        rig, cname = kit_part_rig(context)
        if C.has(ob):
            try:
                P.begin(context, ob)
            # a newer or damaged contract is reported, not raised as a Python error
            except ValueError as ex:
                P.end_session(context, quiet=True)
                self.report({'ERROR'}, rpt_("Edit Armature Asset: %s") % ex)
                return {'CANCELLED'}
            return {'FINISHED'}
        if rig is not None:
            coll = rig.data.collections_all[cname]
            c = json.loads(coll["bfa_rigging_contract"])
            nm = json.loads(coll["bfa_rigging_namemap"]) if "bfa_rigging_namemap" in coll else {}
            for v in c["variants"]:
                for j in v["joints"]:
                    j["bone"] = nm.get(j["bone"], j["bone"])
                for s in v.get("sockets", []):
                    s["bone"] = nm.get(s.get("bone", ""), s.get("bone", ""))
            P.begin(context, rig, c, subset=json.loads(coll["bfa_rigging_bones"]), coll=cname,
                    notice=rpt_("An asset dropped into a rig: Save Armature Asset copies its bones into a new "
                                "armature."))
            return {'FINISHED'}
        return {'CANCELLED'}

    def _from_asset(self, context):
        identifier = self.relative_asset_identifier.replace("\\", "/")
        name = identifier.split("/")[-1]
        local = None
        # only an asset of this very file is looked up by name. One from a library is read from the file it names: an
        # armature here that has the same name (an own "Arm") must never be opened in its place
        if identifier:
            if self.asset_library_type == 'LOCAL':
                local = bpy.data.objects.get(name)
        elif getattr(context, "asset", None) is not None:
            local = context.asset.local_id
        back = P.scene_before(context)
        if (isinstance(local, bpy.types.Object) and local.library is None and local.override_library is None
                and local.type == 'ARMATURE'
                and C.has(local) and C.read(local)["builder"]["kind"] == "armature"):
            if local.name not in context.scene.objects:
                context.scene.collection.objects.link(local)
                back["unlink"] = local.name
            P.begin(context, local)
            PE["back"] = back
            return {'FINISHED'}
        # a recipe asset (shipped): read-only; an asset in a library file: a copy is brought in and edited
        try:
            drop._defs.clear()          # the file may have been saved again since it was last read
            end = identifier.lower().find(".blend/") + 6
            if end > 5 and os.path.isabs(identifier[:end]) and os.path.isfile(identifier[:end]):
                defn = drop.read_definition_from_file(identifier[:end], name)
            else:
                defn, _nm = drop.resolve_definition(context, self.asset_library_type, self.asset_library_identifier,
                                                    self.relative_asset_identifier)
        except (KeyError, OSError, RuntimeError, ValueError) as ex:
            self.report({'ERROR'}, rpt_("Edit Armature Asset: %s") % (ex.args[0] if ex.args else ex))
            return {'CANCELLED'}
        c = defn["contract"]
        if c["builder"]["kind"] == "armature" and defn.get("path"):
            before = set(bpy.data.user_map())
            with bpy.data.libraries.load(defn["path"], link=False) as (_src, dst):
                dst.objects = [defn["asset"]]
            came = {i.session_uid for i in set(bpy.data.user_map()) - before}
            ob = dst.objects[0]          # Blender numbers its name when this file has an object of that name
            context.scene.collection.objects.link(ob)
            P.begin(context, ob, notice=rpt_("A copy of the asset in %s: Save Armature Asset makes it an asset of "
                                             "this file.") % os.path.basename(defn["path"]))
            PE["temp_object"] = ob.name          # Cancel removes the copy again, and what came with it
            PE["came"] = came
            PE["back"] = back
            return {'FINISHED'}
        P.begin(context, None, c, readonly=True,
                notice=rpt_("A shipped asset: read-only. Duplicate to Edit makes an editable armature from it."))
        PE["back"] = back
        return {'FINISHED'}


class BFA_RIG_OT_asset_duplicate(_Active, Heard, bpy.types.Operator):
    """Make an editable armature from this shipped asset (it is built once at its default shape) and open that """ \
        """copy for editing"""
    bl_idname = "bfa_rig.asset_duplicate"
    bl_label = "Duplicate to Edit"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        from . import build as B
        from . import restore
        c0 = PE["c"]
        v, pos = P.readonly_layout(c0)
        rec = c0["builder"]["payload"]["recipes"][v["id"]]
        lm = {k: Vector(p) for k, p in pos.items() if not k.startswith("sock:")}
        back = PE.get("back") or P.scene_before(context)
        P.end_session(context, quiet=True)
        if context.object is not None and context.object.mode != 'OBJECT':          # the builder works in Object Mode
            bpy.ops.object.mode_set(mode='OBJECT')
        ids = (bpy.data.objects, bpy.data.armatures)
        before = [set(i) for i in ids]
        try:
            rep = B.build_part(rec, lm, side="L" if c0["sides"]["mode"] != "C" else "C", variant=v["id"],
                               name=c0["name"] + " copy")
            rig = bpy.data.objects[rep["armature"]]
            C.write(rig, armature_contract_from_built(rig, rep, c0, v))
        except Exception as ex:          # whatever failed, no half built copy stays behind
            for block, had in zip(ids, before):
                for new in [x for x in block if x not in had]:
                    block.remove(new)
            P.restore_scene(context, back)
            self.report({'ERROR'}, rpt_("Duplicate to Edit: %s") % restore.plain_error(ex))
            return {'CANCELLED'}
        P.begin(context, rig, notice=rpt_("A copy of the shipped asset %s as an armature: change it, then Save "
                                          "Armature Asset.") % c0["name"])
        PE["temp_object"] = rig.name          # Cancel removes the copy again
        PE["back"] = back
        return {'FINISHED'}


def armature_contract_from_built(rig, rep, c0, v):
    """the contract of an armature asset made by building a recipe once: each joint is bound to the bone end the recipe
    puts it at (deform bones first); the sockets become own bones"""
    from . import refit
    rec = c0["builder"]["payload"]["recipes"][v["id"]]
    s, S = rep["suffix"], rep["suffix_cap"]
    c = json.loads(json.dumps(c0))
    c["builder"] = dict(kind="armature", payload=dict(description=None))
    c["name"] = c["id"] = rig.name
    c["label"] = c0.get("label", c0["name"])
    nv = dict(id=C.slug(rig.name), label=c["label"], joints=[], sockets=[], finder=json.loads(json.dumps(v["finder"])))
    for j in v["joints"]:
        best = None
        for b in rec["bones"]:
            name = b["name"].replace("{s}", s).replace("{S}", S)
            if name not in rig.data.bones:
                continue
            for end, expr in (("head", b["head"]), ("tail", b["tail"])):
                if expr.strip() == j["id"] and (best is None or (b.get("deform") and not best[2])):
                    best = (name, end, bool(b.get("deform")))
        nv["joints"].append(dict(id=j["id"], label=j["label"], bone=best[0]
                            if best else "", end=best[1] if best else "head"))
    for so in rec.get("sockets_out", []):
        name = so["bone"].replace("{s}", s).replace("{S}", S)
        if name in rig.data.bones:
            b = rig.data.bones[name]
            nv["sockets"].append(dict(id=C.slug(so["bone"].replace("{s}", "")), bone=name, end="head", kind=so["kind"],
                                      side=so.get("side", ""), dir=so.get("dir"), joint="", own=b.length < 0.1))
    c["variants"] = [nv]
    c["id"] = nv["id"]
    c["default"] = nv["id"]
    c["plug"] = dict(c0["plug"], joint=nv["joints"][0]["id"] if c0["plug"].get("accepts") else "")
    for k in list(rig.data.collections_all.keys()):          # the copy is a source armature, not a rig built by the kit
        coll = rig.data.collections_all[k]
        for key in [x for x in coll.keys() if x.startswith("bfa_rigging_")]:
            del coll[key]
    if "bfa_rigging_kit" in rig.data:
        del rig.data["bfa_rigging_kit"]
    c["builder"]["payload"]["description"] = refit.describe_source(rig)
    return c


class BFA_RIG_OT_asset_done(_Active, Heard, bpy.types.Operator):
    """Close the asset details and keep the joints on the armature as a draft (Save Armature Asset makes it an """ \
        """asset you can drop)"""
    bl_idname = "bfa_rig.asset_done"
    bl_label = "Done"
    bl_options = {'REGISTER'}          # it takes its own undo steps, as Save Armature Asset

    def execute(self, context):
        from . import tool
        if PE.get("readonly"):
            msg = P.done(context)
        else:
            msg = tool.file_step(context, "Asset Details", lambda: P.done(context), back=tool.MAKE_ID)
        self.report({'INFO'}, msg)
        return {'FINISHED'}


class BFA_RIG_OT_asset_cancel(_Active, Heard, bpy.types.Operator):
    """Close the asset details without keeping the changes made in them"""
    bl_idname = "bfa_rig.asset_cancel"
    bl_label = "Cancel Asset Details"
    bl_options = {'REGISTER'}

    def execute(self, context):
        self.report({'INFO'}, P.cancel(context))
        return {'FINISHED'}


class BFA_RIG_OT_asset_mark(_Editing, Heard, bpy.types.Operator):
    """Check the asset, write it on the armature, mark the armature as an asset with a tile picture: the shelf """ \
        """shows it at once. Nothing is written to disk"""
    bl_idname = "bfa_rig.asset_mark"
    bl_label = "Save Armature Asset"
    bl_options = {'REGISTER'}          # it takes its own undo steps, see execute
    outside: EnumProperty(
        name="References outside the asset", default="warn",
        items=[("warn", "Keep and warn", "Keep them in the asset, disabled and empty in the built rig, and say so"),
               ("remove", "Remove them", "Leave them out of the built rig")])

    def invoke(self, context, event):
        sentences, _refs = P.outside_info()
        if sentences:
            self._sentences = sentences
            return context.window_manager.invoke_props_dialog(
                self, title=iface_("This asset points outside itself"), confirm_text=iface_("Save Armature Asset"),
                translate=False)
        return self.execute(context)

    def draw(self, context):
        for line in getattr(self, "_sentences", []):
            _wrapped(self.layout, line, 60)
        self.layout.prop(self, "outside", expand=True)

    def execute(self, context):
        PE["c"].setdefault("builder", {}).setdefault("payload", {})["outside"] = self.outside
        from . import tool
        # the guide's button calls this from an operator of its own, which takes no undo step, and Edit Mode's undo
        # knows neither the asset mark, the record nor a copy: Ctrl+Z would take back the bone edit before the save
        ok, msgs = tool.file_step(context, "Save Armature Asset", lambda: P.mark_as_part(context), back=tool.MAKE_ID)
        PE["messages"] = msgs if not ok else []
        if not ok:
            for m in msgs[:3]:
                self.report({'WARNING'}, m)
            P._redraw()
            return {'CANCELLED'}
        name = PE["c"]["name"]
        rig = P.rig_of()
        if rig is not None and rig.asset_data is not None and rig.name != name and not PE.get("subset"):
            msgs = msgs + [rpt_("in this file its tile has the armature's name, %s") % rig.name]
        P.end_session(context)
        # a warning, not a footnote to the good news: bones outside the asset or the limb change what a drop builds
        self.report({'WARNING'} if msgs else {'INFO'},
                    rpt_("%s is an armature asset now: it is in the shelf") % name
                    + ("; " + " ".join(msgs) if msgs else ""))
        return {'FINISHED'}


class BFA_RIG_OT_asset_test(_Editing, Heard, bpy.types.Operator):
    """Try the asset: it is dropped into a test armature of its own (click a limb, a socket or a mesh). Back to """\
        """Make Asset takes the test out again"""
    bl_idname = "bfa_rig.asset_test"
    bl_label = "Test Drop"
    bl_options = {'REGISTER'}

    def execute(self, context):
        err, _warn = P.validate()
        if err:
            PE["messages"] = err
            for m in err[:3]:
                self.report({'WARNING'}, m)
            P._redraw()
            return {'CANCELLED'}
        from . import testdrop          # a test leaves the asset's armature alone and can be taken back
        testdrop.start(context)
        return {'FINISHED'}


class BFA_RIG_OT_asset_pick(bpy.types.Operator):
    """A click on a bone end makes it a joint or a socket (what the sidebar says it adds); a click anywhere else does
    what it always does"""
    bl_idname = "bfa_rig.asset_pick"
    bl_label = "Add From Bone End"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        if not P.active() or PE.get("readonly") or context.region is None or context.region.type != 'WINDOW':
            return False
        return context.area is not None and context.area.type == 'VIEW_3D'

    def invoke(self, context, event):
        region, rv3d = context.region, context.region_data
        hit = None
        from bpy_extras import view3d_utils
        for n, e, p in P.candidates():
            q = view3d_utils.location_3d_to_region_2d(region, rv3d, p)
            if q is None:
                continue
            d = (q - Vector((event.mouse_region_x, event.mouse_region_y))).length
            if d <= 14 * P.ui_scale() and (hit is None or d < hit[0]):
                hit = (d, n, e)
        if hit is None:
            return {'PASS_THROUGH'}
        wm = context.window_manager
        if wm.bfa_rig_pe_click == 'SOCKET':
            P.add_socket(hit[1], hit[2], wm.bfa_rig_pe_sock_kind,
                         "" if wm.bfa_rig_pe_sock_side == "NONE" else wm.bfa_rig_pe_sock_side)
            self.report({'INFO'}, rpt_("Socket added on %s") % hit[1])
        else:
            j = P.add_joint(hit[1], hit[2])
            self.report({'INFO'}, rpt_("Joint %s added on %s") % (j["label"], hit[1]))
        PE["messages"] = []
        return {'FINISHED'}


class BFA_RIG_OT_asset_select(_Active, bpy.types.Operator):
    """Select this joint or socket"""
    bl_idname = "bfa_rig.asset_select"
    bl_label = "Select"
    bl_options = set()
    kind: StringProperty(default="joint", options={'HIDDEN'})
    index: IntProperty(default=0, options={'HIDDEN'})

    def execute(self, context):
        PE["sel"] = (self.kind, self.index)
        P.sync_props()
        P._redraw()
        return {'FINISHED'}


class BFA_RIG_OT_asset_move(_Editing, bpy.types.Operator):
    """Move the joint up or down in the order of the chain"""
    bl_idname = "bfa_rig.asset_move"
    bl_label = "Move Joint"
    bl_options = set()
    index: IntProperty(default=0, options={'HIDDEN'})
    delta: IntProperty(default=1, options={'HIDDEN'})

    def execute(self, context):
        return {'FINISHED'} if P.move_joint(self.index, self.delta) else {'CANCELLED'}


class BFA_RIG_OT_asset_remove_joint(_Editing, bpy.types.Operator):
    """Remove the selected joint or socket from the asset (the bone stays)"""
    bl_idname = "bfa_rig.asset_remove_joint"
    bl_label = "Remove"
    bl_options = set()
    kind: StringProperty(default="", options={'HIDDEN'})
    index: IntProperty(default=-1, options={'HIDDEN'})

    def execute(self, context):
        kind, i = (self.kind, self.index) if self.kind and self.index >= 0 else (PE.get("sel") or (None, -1))
        if kind == "socket":
            return {'FINISHED'} if P.remove_socket(i) else {'CANCELLED'}
        return {'FINISHED'} if kind == "joint" and P.remove_joint(i) else {'CANCELLED'}


class BFA_RIG_OT_asset_plug(_Editing, bpy.types.Operator):
    """Make the selected joint the plug: the point where the asset attaches to the rest of the rig"""
    bl_idname = "bfa_rig.asset_plug"
    bl_label = "Set as Plug"
    bl_options = set()

    def execute(self, context):
        s = PE.get("sel")
        return {'FINISHED'} if s and s[0] == "joint" and P.set_plug(s[1]) else {'CANCELLED'}


class BFA_RIG_OT_asset_socket_here(_Editing, bpy.types.Operator):
    """Put a socket on the selected joint: a small question asks for the kind and the side first"""
    bl_idname = "bfa_rig.asset_socket_here"
    bl_label = "Add Socket"
    bl_options = set()
    kind: EnumProperty(name="Kind", items=C.SOCKET_KINDS, default="limb_root",
                       description="What plugs into this socket")
    side: EnumProperty(name="Side", items=[("NONE", "None", ""), ("L", "Left", ""), ("R", "Right", ""),
                       ("C", "Centre", "")], default="NONE", description="The side of the body the socket is on")

    @classmethod
    def poll(cls, context):
        s = PE.get("sel") if P.active() and not PE.get("readonly") else None
        return bool(s and s[0] == "joint")

    def invoke(self, context, event):
        wm = context.window_manager
        self.kind, self.side = wm.bfa_rig_pe_sock_kind, wm.bfa_rig_pe_sock_side
        return wm.invoke_props_dialog(self, title=iface_("Add a socket on this joint"),
                                      confirm_text=iface_("Add Socket"), translate=False)

    def draw(self, context):
        self.layout.prop(self, "kind")
        self.layout.prop(self, "side")

    def execute(self, context):
        s = PE.get("sel")
        if not s or s[0] != "joint" or s[1] >= len(P.view()["joints"]):
            return {'CANCELLED'}
        j = P.view()["joints"][s[1]]
        wm = context.window_manager
        # the next click-added socket starts from the same choice
        wm.bfa_rig_pe_sock_kind, wm.bfa_rig_pe_sock_side = self.kind, self.side
        P.add_socket(j["bone"], j.get("end", "head"), self.kind, "" if self.side == "NONE" else self.side)
        return {'FINISHED'}


class BFA_RIG_OT_asset_set_name(_Editing, bpy.types.Operator):
    """Give the selected joint a name from the list"""
    bl_idname = "bfa_rig.asset_set_name"
    bl_label = "Set Joint Name"
    bl_options = set()
    name: StringProperty(default="", options={'HIDDEN'})

    def execute(self, context):
        s = PE.get("sel")
        if not s or s[0] != "joint":
            return {'CANCELLED'}
        P.rename_joint(s[1], C.label_from_id(self.name))
        P.sync_props()
        return {'FINISHED'}


class BFA_RIG_OT_asset_undo(_Active, bpy.types.Operator):
    """Put back the last edit of the asset details (they keep a history of their own; the file's undo is not """ \
        """touched while they are open)"""
    bl_idname = "bfa_rig.asset_undo"
    bl_label = "Undo Asset Step"
    bl_options = set()

    def execute(self, context):
        msg = P.history_undo()
        PE["last_message"] = msg
        self.report({'INFO'}, msg)
        return {'FINISHED'}


class BFA_RIG_OT_asset_redo(_Active, bpy.types.Operator):
    """Redo the step of the asset details that Ctrl+Z put back"""
    bl_idname = "bfa_rig.asset_redo"
    bl_label = "Redo Asset Step"
    bl_options = set()

    def execute(self, context):
        msg = P.history_redo()
        PE["last_message"] = msg
        self.report({'INFO'}, msg)
        return {'FINISHED'}


class BFA_RIG_OT_asset_save_library(bpy.types.Operator):
    """Write the asset to your asset library folder as <name>.blend. A file is only replaced after asking, and """ \
        """only when it holds this asset"""
    bl_idname = "bfa_rig.asset_save_library"
    bl_label = "Save to Library"
    bl_options = {'REGISTER'}
    overwrite: BoolProperty(default=False, options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return P.library_source(context) is not None

    def invoke(self, context, event):
        folder = P.library_folder(context)
        rig = P.library_source(context)
        name = P.asset_name(rig)
        path = P.library_path(folder, name) if folder else ""
        # asked only for a file that may be replaced; what must not be written is refused by execute, with the reason
        replaceable = (path and os.path.exists(path) and not P.library_unsaved(context, rig)
                       and not P.library_file_problem(path, name))
        if replaceable and not self.overwrite:
            self._asked = True
            return context.window_manager.invoke_props_dialog(
                self, title=iface_("%s exists. Overwrite it?") % os.path.basename(path),
                confirm_text=iface_("Overwrite"), translate=False)
        return self.execute(context)

    def draw(self, context):
        self.layout.label(text="The file is replaced by this asset.")

    def execute(self, context):
        ok, msg = P.save_to_library(context, overwrite=self.overwrite or getattr(self, "_asked", False))
        # a file is not part of the scene: Undo does not take it back, so its place is said
        self.report({'INFO'} if ok else {'WARNING'}, (rpt_("Saved %s") % msg) if ok else msg)
        return {'FINISHED'} if ok else {'CANCELLED'}


def asset_context_menu(layout, context, asset):
    """entry of the armature asset shelf's context menu (shelf.py calls this)"""
    o = layout.operator("bfa_rig.asset_edit", text="Edit Armature Asset", icon='RIG_ASSET_EDIT')
    if asset.local_id is not None:
        o.asset_library_type = 'LOCAL'
        o.relative_asset_identifier = asset.local_id.name
    else:
        o.asset_library_type = 'ALL'
        o.relative_asset_identifier = asset.full_path.replace("\\", "/")


class BFA_RIG_AP_prefs(bpy.types.AddonPreferences):
    bl_idname = __package__

    library_folder: StringProperty(name="Asset library folder", subtype='DIR_PATH', default="",
                                   description="Your own armature assets: Save to Library writes one .blend per asset "
                                               "into this folder, and the shelf lists them")

    def draw(self, context):
        self.layout.prop(self, "library_folder")


classes = (BFA_RIG_AP_prefs, BFA_RIG_MT_asset_names, BFA_RIG_OT_asset_edit, BFA_RIG_OT_asset_duplicate,
           BFA_RIG_OT_asset_done, BFA_RIG_OT_asset_cancel, BFA_RIG_OT_asset_mark, BFA_RIG_OT_asset_test,
           BFA_RIG_OT_asset_pick,
           BFA_RIG_OT_asset_select, BFA_RIG_OT_asset_move, BFA_RIG_OT_asset_remove_joint, BFA_RIG_OT_asset_plug,
           BFA_RIG_OT_asset_socket_here, BFA_RIG_OT_asset_set_name, BFA_RIG_OT_asset_undo, BFA_RIG_OT_asset_redo,
           BFA_RIG_OT_asset_save_library)


@bpy.app.handlers.persistent
def _alive_handler(*_a):
    P.check_alive()
    C.prune()          # after Ctrl+Z took a part away (Save Armature Asset), the kit's lists forget it


@bpy.app.handlers.persistent
def _load_handler(*_a):
    # a file load, a revert included, closes the asset details: what they hold belongs to the file that is gone
    P.end_session(quiet=True)
    C.prune()


def register():
    P.register()
    for h in (bpy.app.handlers.undo_post, bpy.app.handlers.redo_post):
        if _alive_handler not in h:
            h.append(_alive_handler)
    if _load_handler not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_load_handler)
    for c in classes:
        bpy.utils.register_class(c)
    P.register_saved_library()


def unregister():
    for h in (bpy.app.handlers.undo_post, bpy.app.handlers.redo_post):
        if _alive_handler in h:
            h.remove(_alive_handler)
    if _load_handler in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_load_handler)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    P.unregister()
