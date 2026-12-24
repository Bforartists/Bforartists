# SPDX-License-Identifier: GPL-2.0-or-later
"""Asset Edit Mode's UI (research prototype, #7324): the block in the centre of the 3D View header, the operators, the popover, the sidebar and tool shelf panels (Rig tab), the menu
entries, the keymap and the add-on preferences. The session, the handles and the drawing are in partedit.py.

Header block (replaces the transform settings while the mode is on, as the adjust mode does; adjust_ui._xform_wrapper calls draw_header): "Part: <name>", Save Armature Asset, Test, Done,
Cancel and a popover with the part's settings. A narrow header gives up Save Armature Asset and Test first (they are in the popover and the sidebar too). Every operator button has an icon;
labels, panel titles and sub-menu entries have none; the checkbox style of Bforartists (box before the label) is used for the props.
"""
import json
import os
import bpy
from bpy.props import BoolProperty, EnumProperty, IntProperty, StringProperty

from . import partedit as P
from . import contract as C
from . import adjust as A
from . import drop

PE = P.PE
_keymaps = []


def header_width(context):
    try:
        return context.region.width / max(0.5, context.preferences.view.ui_scale)
    except Exception:
        return 1000.0


def kit_part_rig(context):
    """(rig, collection name) of a built armature part under the active bone (or the only one), else (None, None)"""
    ob = context.object
    if ob is None or ob.type != 'ARMATURE':
        return None, None
    colls = [c for c in ob.data.collections_all if "bfa_rigging_contract" in c and c.get("bfa_rigging_builder") == "armature"]
    if not colls:
        return None, None
    b = ob.data.bones.active
    if b is not None:
        for c in colls:                         # the part whose bones include the active bone
            try:
                if b.name in json.loads(c["bfa_rigging_bones"]):
                    return ob, c.name
            except Exception:
                pass
    if b is not None and "bfa_rig_part" in b:
        for c in colls:
            if "bfa_rig_id" in c and int(c["bfa_rig_id"]) == int(b["bfa_rig_part"]):
                return ob, c.name
    return ob, colls[0].name


# --------------------------------------------------------------------------------------------- the header block
def draw_header(layout, context):
    """the block, when the mode is on; True when it drew (the caller then leaves the transform settings out). The settings arrow comes first, so its place does not depend on the
    length of the part's name."""
    if not P.active():
        return False
    w = header_width(context)
    c = PE["c"]
    ro = PE.get("readonly")
    layout.popover(panel="BFA_RIG_PT_part_options", text="", icon='DOWNARROW_HLT')
    if w >= 640:
        layout.label(text="Asset: %s" % c["name"] if w >= 800 else c["name"])
    if w >= 1150 and PE.get("guessed") and not ro:
        layout.label(text="Guess: %s" % dict((k, l.lower()) for k, l, _d in C.KINDS).get(c.get("guess", c["kind"]), c["kind"]))
    if ro:
        layout.operator("bfa_rig.part_duplicate", text="Duplicate to edit" if w >= 800 else "Duplicate", icon='DUPLICATE')
    else:
        if w >= 800:
            layout.operator("bfa_rig.part_mark", text="Save Armature Asset", icon='ASSET_MANAGER')
            layout.operator("bfa_rig.part_test", text="Test", icon='PLAY')
        sub = layout.row(align=True)
        sub.scale_x = 1.15 if w >= 800 else 1.0
        sub.operator("bfa_rig.part_done", text="Done", icon='CHECKMARK')
    layout.operator("bfa_rig.part_cancel", text="Cancel" if not ro else "Close", icon='X')
    return True


class BFA_RIG_PT_part_options(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'HEADER'
    bl_label = "Armature asset settings"

    def draw(self, context):
        self.layout.ui_units_x = 24
        if not P.active():
            self.layout.label(text="Not editing an asset")
            return
        draw_settings(self.layout, context)


def _wrapped(layout, text, width=52):
    import textwrap
    for line in textwrap.wrap(text, width):
        layout.label(text=line)


def draw_settings(layout, context, compact=False):
    """the part's name, label, kind, sides, plug and finder; the joints and sockets; what is missing (plain words); the actions"""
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
    col.prop(wm, "bfa_rig_pe_accepts")
    col.prop(wm, "bfa_rig_pe_use")
    if PE.get("notice"):
        _wrapped(layout, PE["notice"])
    layout.label(text="Joints (%d)" % len(v["joints"]))
    plug = c["plug"].get("joint")
    sel = PE.get("sel")
    col = layout.column(align=True)
    for i, j in enumerate(v["joints"]):
        row = col.row(align=True)
        o = row.operator("bfa_rig.part_select", text="%d %s%s" % (i + 1, j["label"], " (plug)" if j["id"] == plug else ""), icon='RADIOBUT_ON' if sel == ("joint", i) else 'RADIOBUT_OFF')
        o.kind, o.index = 'joint', i
        if not ro:
            o = row.operator("bfa_rig.part_move", text="", icon='TRIA_UP')
            o.index, o.delta = i, -1
            o = row.operator("bfa_rig.part_move", text="", icon='TRIA_DOWN')
            o.index, o.delta = i, 1
    if sel and sel[0] == "joint" and not ro and sel[1] < len(v["joints"]):
        layout.prop(wm, "bfa_rig_pe_joint_name", text="Joint name")
        layout.menu("BFA_RIG_MT_part_names", text="Names for %s" % dict((k, l) for k, l, _d in C.KINDS).get(c["kind"], "this kind"))
        row = layout.row(align=True)
        row.operator("bfa_rig.part_plug", text="Set as Plug", icon='PINNED')
        row.operator("bfa_rig.part_remove", text="Remove", icon='TRASH')
        layout.operator("bfa_rig.part_socket_here", text="Add Socket...", icon='ADD')
    if v.get("sockets"):
        layout.label(text="Sockets (%d)" % len(v["sockets"]))
        col = layout.column(align=True)
        for k, s in enumerate(v["sockets"]):
            row = col.row(align=True)
            o = row.operator("bfa_rig.part_select", text="%s %s" % (dict((a, b) for a, b, _d in C.SOCKET_KINDS).get(s["kind"], s["kind"]), s.get("side", "")), icon='RADIOBUT_ON' if sel == ("socket", k) else 'RADIOBUT_OFF')
            o.kind, o.index = 'socket', k
            if not ro:
                o = row.operator("bfa_rig.part_remove", text="", icon='X')
                o.kind, o.index = 'socket', k
    if not ro:
        layout.label(text="A click on a bone end adds")
        layout.prop(wm, "bfa_rig_pe_click", expand=True)
        if wm.bfa_rig_pe_click == 'SOCKET':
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
    if not compact:
        row = layout.row(align=True)
        if not ro:
            row.operator("bfa_rig.part_mark", text="Save Armature Asset", icon='ASSET_MANAGER')
            row.operator("bfa_rig.part_test", text="Test", icon='PLAY')
        else:
            row.operator("bfa_rig.part_duplicate", text="Duplicate to edit", icon='DUPLICATE')


class BFA_RIG_MT_part_names(bpy.types.Menu):
    bl_label = "Names"

    def draw(self, context):
        if not P.active():
            return
        for n in C.NAMES_BY_KIND.get(PE["c"]["kind"], C.NAMES_BY_KIND["chain"]):
            o = self.layout.operator("bfa_rig.part_set_name", text=C.label_from_id(n), icon='RADIOBUT_OFF')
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


class BFA_RIG_OT_part_make(bpy.types.Operator):
    """Turn the active armature into an armature asset: the joints are guessed from its longest deform chain, then you correct them and save the asset"""
    bl_idname = "bfa_rig.part_make"
    bl_label = "Armature Asset Wizard"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        ob = context.object
        from . import wizard          # not while the wizard is on (it started over and dropped the answers)
        return ob is not None and ob.type == 'ARMATURE' and not P.active() and not wizard.active() and context.mode in {'OBJECT', 'POSE', 'EDIT_ARMATURE'}

    def execute(self, context):
        from . import wizard
        ob = context.object
        if wizard.wanted(ob) or (C.has(ob) and not ob.data.get("bfa_rigging_kit")):          # the wizard on an asset or a draft too, that is what the entry says; Edit Armature Asset opens the editor
            wizard.begin(context, context.object)
            return {'FINISHED'}
        try:
            P.begin(context, context.object)
        except ValueError as ex:          # a newer or damaged part contract is reported, not raised as a Python error
            P.end_session(context, quiet=True)
            self.report({'ERROR'}, "Armature Asset Wizard: %s" % ex)
            return {'CANCELLED'}
        self.report({'INFO'}, "Asset Edit Mode: click a bone end to add a joint, then Save Armature Asset")
        return {'FINISHED'}


class BFA_RIG_OT_part_edit(bpy.types.Operator):
    """Open an armature asset in Asset Edit Mode again: one made here, one from an asset library file, or one dropped into a rig (a shipped asset opens read-only)"""
    bl_idname = "bfa_rig.part_edit"
    bl_label = "Edit Armature Asset"
    bl_options = {'REGISTER'}
    asset_library_type: EnumProperty(items=[('ALL', "All", "", 2), ('LOCAL', "Local", "", 1), ('ESSENTIALS', "Essentials", "", 3), ('ONLINE_ESSENTIALS', "Online Essentials", "", 4), ('CUSTOM', "Custom", "", 100)],
                                     default='LOCAL', options={'HIDDEN', 'SKIP_SAVE'})
    asset_library_identifier: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    relative_asset_identifier: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        if P.active() or context.mode not in {'OBJECT', 'POSE', 'EDIT_ARMATURE'}:
            return False
        ob = context.object
        return bool(getattr(context, "asset", None) is not None or (ob is not None and ob.type == 'ARMATURE' and (C.has(ob) or kit_part_rig(context)[0] is not None)))

    def execute(self, context):
        if self.relative_asset_identifier or getattr(context, "asset", None) is not None:
            return self._from_asset(context)
        ob = context.object
        rig, cname = kit_part_rig(context)
        if C.has(ob):
            try:
                P.begin(context, ob)
            except ValueError as ex:          # a newer or damaged part contract is reported, not raised as a Python error
                P.end_session(context, quiet=True)
                self.report({'ERROR'}, "Edit Armature Asset: %s" % ex)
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
            P.begin(context, rig, c, subset=json.loads(coll["bfa_rigging_bones"]), coll=cname, notice="An asset dropped into a rig: Save Armature Asset copies its bones into a new armature.")
            return {'FINISHED'}
        return {'CANCELLED'}

    def _from_asset(self, context):
        try:
            name = self.relative_asset_identifier.replace("\\", "/").split("/")[-1] if self.relative_asset_identifier else context.asset.name
        except Exception as ex:
            self.report({'ERROR'}, "Edit Armature Asset: %s" % ex)
            return {'CANCELLED'}
        obj = bpy.data.objects.get(name) if self.asset_library_type in ('LOCAL', 'ALL') or not self.relative_asset_identifier else None
        if obj is not None and obj.library is None and obj.type == 'ARMATURE' and C.has(obj):
            c = C.read(obj)
            if c["builder"]["kind"] == "armature":
                if obj.name not in context.scene.objects:
                    context.scene.collection.objects.link(obj)
                P.begin(context, obj)
                return {'FINISHED'}
        # a recipe part (shipped): read-only; a part in a library file: a copy is brought in and edited
        try:
            defn, nm = drop.resolve_definition(context, self.asset_library_type, self.asset_library_identifier, self.relative_asset_identifier)
        except Exception as ex:
            self.report({'ERROR'}, "Edit Armature Asset: %s" % ex)
            return {'CANCELLED'}
        c = defn["contract"]
        if c["builder"]["kind"] == "armature" and defn.get("path"):
            with bpy.data.libraries.load(defn["path"], link=False) as (src, dst):
                dst.objects = [defn["asset"]]
            o = dst.objects[0]
            o.name = o.name + " (copy)" if o.name in bpy.data.objects and bpy.data.objects[o.name] is not o else o.name
            context.scene.collection.objects.link(o)
            P.begin(context, o, notice="A copy of the asset in %s: Save Armature Asset makes it an asset of this file." % os.path.basename(defn["path"]))
            PE["temp_object"] = o.name          # Cancel removes the copy again
            return {'FINISHED'}
        P.begin(context, None, c, readonly=True, notice="A shipped asset: read-only. Duplicate to edit makes an editable armature from it.")
        return {'FINISHED'}


class BFA_RIG_OT_part_duplicate(_Active, bpy.types.Operator):
    """Make an editable armature from this shipped asset (it is built once at its default shape) and open that copy for editing"""
    bl_idname = "bfa_rig.part_duplicate"
    bl_label = "Duplicate to Edit"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        from . import build as B
        c0 = PE["c"]
        v, pos = P.readonly_layout(c0)
        rec = c0["builder"]["payload"]["recipes"][v["id"]]
        lm = {k: Vector3(p) for k, p in pos.items() if not k.startswith("sock:")}
        P.end_session(context, quiet=True)
        rep = B.build_part(rec, lm, side="L" if c0["sides"]["mode"] != "C" else "C", variant=v["id"], name=c0["name"] + " copy")
        rig = bpy.data.objects[rep["armature"]]
        c = armature_contract_from_built(rig, rep, c0, v)
        C.write(rig, c)
        P.begin(context, rig, notice="A copy of the shipped asset %s as an armature: change it, then Save Armature Asset." % c0["name"])
        PE["temp_object"] = rig.name          # Cancel removes the copy again
        return {'FINISHED'}


def Vector3(p):
    from mathutils import Vector
    return Vector(p)


def armature_contract_from_built(rig, rep, c0, v):
    """the contract of an armature part made by building a recipe once: each joint is bound to the bone end the recipe puts it at (deform bones first); the sockets become own bones"""
    from . import refit
    rec = v_recipe = c0["builder"]["payload"]["recipes"][v["id"]]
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
        nv["joints"].append(dict(id=j["id"], label=j["label"], bone=best[0] if best else "", end=best[1] if best else "head"))
    for so in rec.get("sockets_out", []):
        name = so["bone"].replace("{s}", s).replace("{S}", S)
        if name in rig.data.bones:
            b = rig.data.bones[name]
            nv["sockets"].append(dict(id=C.slug(so["bone"].replace("{s}", "")), bone=name, end="head", kind=so["kind"], side=so.get("side", ""), dir=so.get("dir"), joint="", own=b.length < 0.1))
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


class BFA_RIG_OT_part_done(_Active, bpy.types.Operator):
    """Leave Asset Edit Mode and keep the joints on the armature as a draft (Save Armature Asset makes it an asset you can drop)"""
    bl_idname = "bfa_rig.part_done"
    bl_label = "Done"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        self.report({'INFO'}, P.done(context))
        return {'FINISHED'}


class BFA_RIG_OT_part_cancel(_Active, bpy.types.Operator):
    """Leave Asset Edit Mode without keeping the changes made in it"""
    bl_idname = "bfa_rig.part_cancel"
    bl_label = "Cancel Asset Edit Mode"
    bl_options = {'REGISTER'}

    def execute(self, context):
        self.report({'INFO'}, P.cancel(context))
        return {'FINISHED'}


class BFA_RIG_OT_part_mark(_Editing, bpy.types.Operator):
    """Check the asset, write it on the armature, mark the armature as an asset with a tile picture: the shelf shows it at once"""
    bl_idname = "bfa_rig.part_mark"
    bl_label = "Save Armature Asset"
    bl_options = {'REGISTER', 'UNDO'}
    outside: EnumProperty(name="References outside the asset", items=[("warn", "Keep and warn", "Keep them in the asset, disabled and empty in the built rig, and say so"),
                                                                       ("remove", "Remove them", "Leave them out of the built rig")], default="warn")

    def invoke(self, context, event):
        sentences, _refs = P.outside_info()
        if sentences:
            self._sentences = sentences
            return context.window_manager.invoke_props_dialog(self, title="This asset points outside itself", confirm_text="Save Armature Asset")
        return self.execute(context)

    def draw(self, context):
        for line in getattr(self, "_sentences", []):
            _wrapped(self.layout, line, 60)
        self.layout.prop(self, "outside", expand=True)

    def execute(self, context):
        PE["c"].setdefault("builder", {}).setdefault("payload", {})["outside"] = self.outside
        ok, msgs = P.mark_as_part(context)
        PE["messages"] = msgs if not ok else []
        if not ok:
            for m in msgs[:3]:
                self.report({'WARNING'}, m)
            P._redraw()
            return {'CANCELLED'}
        name = PE["c"]["name"]
        P.end_session(context, restore=True)
        # a warning, not a footnote to the good news: bones outside the asset or outside the limb change what a drop builds
        self.report({'WARNING'} if msgs else {'INFO'}, "%s is an armature asset now: it is in the shelf" % name + ("; " + " ".join(msgs) if msgs else ""))
        return {'FINISHED'}


class BFA_RIG_OT_part_test(_Editing, bpy.types.Operator):
    """Leave Asset Edit Mode and start the drop of this asset: click a limb, a socket or a mesh to build it there"""
    bl_idname = "bfa_rig.part_test"
    bl_label = "Test Drop"
    bl_options = {'REGISTER'}

    def execute(self, context):
        rig = P.rig_of()
        err, _warn = P.validate()
        if err:
            PE["messages"] = err
            for m in err[:3]:
                self.report({'WARNING'}, m)
            P._redraw()
            return {'CANCELLED'}
        P.write_draft()
        name = rig.name
        P.end_session(context, quiet=True)
        if context.object is not None and context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        bpy.ops.bfa_rig.drop_part('INVOKE_DEFAULT', asset_library_type='LOCAL', relative_asset_identifier=name, click_start=True)
        return {'FINISHED'}


class BFA_RIG_OT_part_pick(bpy.types.Operator):
    """A click on a bone end makes it a joint or a socket (what the sidebar says it adds); a click anywhere else does what it always does"""
    bl_idname = "bfa_rig.part_pick"
    bl_label = "Add From Bone End"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return P.active() and not PE.get("readonly") and context.area is not None and context.area.type == 'VIEW_3D' and context.region is not None and context.region.type == 'WINDOW'

    def invoke(self, context, event):
        region, rv3d = context.region, context.region_data
        hit = None
        from mathutils import Vector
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
            P.add_socket(hit[1], hit[2], wm.bfa_rig_pe_sock_kind, "" if wm.bfa_rig_pe_sock_side == "NONE" else wm.bfa_rig_pe_sock_side)
            self.report({'INFO'}, "Socket added on %s" % hit[1])
        else:
            j = P.add_joint(hit[1], hit[2])
            self.report({'INFO'}, "Joint %s added on %s" % (j["label"], hit[1]))
        PE["messages"] = []
        return {'FINISHED'}


class BFA_RIG_OT_part_select(_Active, bpy.types.Operator):
    """Select this joint or socket"""
    bl_idname = "bfa_rig.part_select"
    bl_label = "Select"
    bl_options = set()
    kind: StringProperty(default="joint", options={'HIDDEN'})
    index: IntProperty(default=0, options={'HIDDEN'})

    def execute(self, context):
        PE["sel"] = (self.kind, self.index)
        P.sync_props()
        P._redraw()
        return {'FINISHED'}


class BFA_RIG_OT_part_move(_Editing, bpy.types.Operator):
    """Move the joint up or down in the order of the chain"""
    bl_idname = "bfa_rig.part_move"
    bl_label = "Move Joint"
    bl_options = set()
    index: IntProperty(default=0, options={'HIDDEN'})
    delta: IntProperty(default=1, options={'HIDDEN'})

    def execute(self, context):
        return {'FINISHED'} if P.move_joint(self.index, self.delta) else {'CANCELLED'}


class BFA_RIG_OT_part_remove(_Editing, bpy.types.Operator):
    """Remove the selected joint or socket from the asset (the bone stays)"""
    bl_idname = "bfa_rig.part_remove"
    bl_label = "Remove Joint"
    bl_options = set()
    kind: StringProperty(default="", options={'HIDDEN'})
    index: IntProperty(default=-1, options={'HIDDEN'})

    def execute(self, context):
        kind, i = (self.kind, self.index) if self.kind and self.index >= 0 else (PE.get("sel") or (None, -1))
        if kind == "socket":
            return {'FINISHED'} if P.remove_socket(i) else {'CANCELLED'}
        return {'FINISHED'} if kind == "joint" and P.remove_joint(i) else {'CANCELLED'}


class BFA_RIG_OT_part_plug(_Editing, bpy.types.Operator):
    """Make the selected joint the plug: the point where the asset attaches to the rest of the rig"""
    bl_idname = "bfa_rig.part_plug"
    bl_label = "Set as Plug"
    bl_options = set()

    def execute(self, context):
        s = PE.get("sel")
        return {'FINISHED'} if s and s[0] == "joint" and P.set_plug(s[1]) else {'CANCELLED'}


class BFA_RIG_OT_part_socket_here(_Editing, bpy.types.Operator):
    """Put a socket on the selected joint: a small question asks for the kind and the side first"""
    bl_idname = "bfa_rig.part_socket_here"
    bl_label = "Add Socket"
    bl_options = set()
    kind: EnumProperty(name="Kind", items=C.SOCKET_KINDS, default="limb_root", description="What plugs into this socket")
    side: EnumProperty(name="Side", items=[("NONE", "None", ""), ("L", "Left", ""), ("R", "Right", ""), ("C", "Centre", "")], default="NONE", description="The side of the body the socket is on")

    @classmethod
    def poll(cls, context):
        s = PE.get("sel") if P.active() and not PE.get("readonly") else None
        return bool(s and s[0] == "joint")

    def invoke(self, context, event):
        wm = context.window_manager
        self.kind, self.side = wm.bfa_rig_pe_sock_kind, wm.bfa_rig_pe_sock_side
        return wm.invoke_props_dialog(self, title="Add a socket on this joint", confirm_text="Add Socket")

    def draw(self, context):
        self.layout.prop(self, "kind")
        self.layout.prop(self, "side")

    def execute(self, context):
        s = PE.get("sel")
        if not s or s[0] != "joint" or s[1] >= len(P.view()["joints"]):
            return {'CANCELLED'}
        j = P.view()["joints"][s[1]]
        wm = context.window_manager
        wm.bfa_rig_pe_sock_kind, wm.bfa_rig_pe_sock_side = self.kind, self.side          # the next click-added socket starts from the same choice
        P.add_socket(j["bone"], j.get("end", "head"), self.kind, "" if self.side == "NONE" else self.side)
        return {'FINISHED'}


class BFA_RIG_OT_part_set_name(_Editing, bpy.types.Operator):
    """Give the selected joint a name from the list"""
    bl_idname = "bfa_rig.part_set_name"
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


class BFA_RIG_OT_part_undo(_Active, bpy.types.Operator):
    """Put back the last edit of Asset Edit Mode (it keeps its own history; the file's undo is not touched while the mode is on)"""
    bl_idname = "bfa_rig.part_undo"
    bl_label = "Undo Asset Edit Mode Step"
    bl_options = set()

    def execute(self, context):
        msg = P.history_undo()
        PE["last_message"] = msg
        self.report({'INFO'}, msg)
        return {'FINISHED'}


class BFA_RIG_OT_part_redo(_Active, bpy.types.Operator):
    """Redo the Asset Edit Mode step that Ctrl+Z put back"""
    bl_idname = "bfa_rig.part_redo"
    bl_label = "Redo Asset Edit Mode Step"
    bl_options = set()

    def execute(self, context):
        msg = P.history_redo()
        PE["last_message"] = msg
        self.report({'INFO'}, msg)
        return {'FINISHED'}


class BFA_RIG_OT_part_save_library(bpy.types.Operator):
    """Write the asset to your asset library folder as <name>.blend; an existing file is never overwritten without asking"""
    bl_idname = "bfa_rig.part_save_library"
    bl_label = "Save to Library"
    bl_options = {'REGISTER'}
    overwrite: BoolProperty(default=False, options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        ob = context.object
        return ob is not None and ob.type == 'ARMATURE' and C.has(ob) and ob.asset_data is not None

    def invoke(self, context, event):
        folder = P.library_folder(context)
        path = os.path.join(folder, C.slug(context.object.name, "part") + ".blend") if folder else ""
        if path and os.path.exists(path) and not self.overwrite:
            self._asked = True
            return context.window_manager.invoke_props_dialog(self, title="%s exists. Overwrite it?" % os.path.basename(path), confirm_text="Overwrite")
        return self.execute(context)

    def draw(self, context):
        self.layout.label(text="The file is replaced by this asset.")

    def execute(self, context):
        ok, msg = P.save_to_library(context, overwrite=self.overwrite or getattr(self, "_asked", False))
        self.report({'INFO'} if ok else {'WARNING'}, ("Saved " + msg) if ok else msg)
        return {'FINISHED'} if ok else {'CANCELLED'}


# --------------------------------------------------------------------------------------------- panels and menus
class VIEW3D_PT_bfa_rig_partedit(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Rig"
    bl_label = "Asset Edit Mode"

    def draw(self, context):
        lay = self.layout
        if P.active():
            draw_settings(lay, context)
            row = lay.row(align=True)
            row.operator("bfa_rig.part_done", text="Done", icon='CHECKMARK')
            row.operator("bfa_rig.part_cancel", text="Cancel", icon='X')
            return
        col = lay.column(align=True)
        col.operator("bfa_rig.part_make", icon='BONE_DATA')
        col.operator("bfa_rig.part_edit", icon='GREASEPENCIL')
        col.operator("bfa_rig.part_save_library", icon='EXPORT')
        wm = context.window_manager
        try:
            prefs = context.preferences.addons[__package__].preferences
            lay.prop(prefs, "library_folder", text="Asset library")
        except Exception:
            lay.prop(wm, "bfa_rig_library_folder", text="Asset library")


class _ToolShelfPart(bpy.types.Panel):
    """the Bforartists tool shelf (the toolbar tabs): a tab "Rig" with the armature asset operators"""
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'TOOLS'
    bl_category = "Rig"
    bl_label = "Asset"

    @classmethod
    def poll(cls, context):
        return bool(getattr(context.space_data, "show_toolshelf_tabs", False))

    def draw(self, context):
        col = self.layout.column(align=True)
        from . import wizard
        if wizard.active():
            wizard.draw_shelf(col, context)
        elif P.active():
            if not PE.get("readonly"):
                col.operator("bfa_rig.part_mark", text="Save", icon='ASSET_MANAGER')          # short labels: the tool shelf cuts longer ones off at its default width (the tooltips say it in full)
                col.operator("bfa_rig.part_test", text="Test", icon='PLAY')
                col.operator("bfa_rig.part_done", text="Done", icon='CHECKMARK')
            else:
                col.operator("bfa_rig.part_duplicate", text="Copy", icon='DUPLICATE')
            col.operator("bfa_rig.part_cancel", text="Cancel", icon='X')
        else:
            col.operator("bfa_rig.part_make", text="Wizard", icon='BONE_DATA')
            col.operator("bfa_rig.part_edit", text="Edit", icon='GREASEPENCIL')


class VIEW3D_PT_bfa_rig_part_tool_object(_ToolShelfPart):
    bl_context = "objectmode"
    bl_idname = "VIEW3D_PT_bfa_rig_part_tool_object"


class VIEW3D_PT_bfa_rig_part_tool_pose(_ToolShelfPart):
    bl_context = "posemode"
    bl_idname = "VIEW3D_PT_bfa_rig_part_tool_pose"


class VIEW3D_PT_bfa_rig_part_tool_edit(_ToolShelfPart):
    bl_context = "armature_edit"
    bl_idname = "VIEW3D_PT_bfa_rig_part_tool_edit"


def asset_context_menu(layout, context, asset):
    """entries of the part shelf's context menu (shelf.py calls this)"""
    o = layout.operator("bfa_rig.part_edit", text="Edit Armature Asset", icon='GREASEPENCIL')
    try:
        o.asset_library_type = asset.full_library_path and 'CUSTOM' if asset.local_id is None else 'LOCAL'
    except Exception:
        pass
    if asset.local_id is not None:
        o.asset_library_type = 'LOCAL'
        o.relative_asset_identifier = asset.local_id.name
    else:
        o.asset_library_type = 'ALL'
        o.relative_asset_identifier = asset.full_path.replace("\\", "/") if hasattr(asset, "full_path") else asset.relative_path if hasattr(asset, "relative_path") else asset.name


class BFA_RIG_AP_prefs(bpy.types.AddonPreferences):
    bl_idname = __package__

    library_folder: StringProperty(name="Asset library folder", subtype='DIR_PATH', default="",
                                   description="Your own armature assets: Save to Library writes one .blend per asset into this folder, and the shelf lists them")

    def draw(self, context):
        self.layout.prop(self, "library_folder")


classes = (BFA_RIG_AP_prefs, BFA_RIG_PT_part_options, BFA_RIG_MT_part_names, BFA_RIG_OT_part_make, BFA_RIG_OT_part_edit, BFA_RIG_OT_part_duplicate, BFA_RIG_OT_part_done, BFA_RIG_OT_part_cancel,
           BFA_RIG_OT_part_mark, BFA_RIG_OT_part_test, BFA_RIG_OT_part_pick, BFA_RIG_OT_part_select, BFA_RIG_OT_part_move, BFA_RIG_OT_part_remove, BFA_RIG_OT_part_plug, BFA_RIG_OT_part_socket_here, BFA_RIG_OT_part_set_name,
           BFA_RIG_OT_part_undo, BFA_RIG_OT_part_redo, BFA_RIG_OT_part_save_library, VIEW3D_PT_bfa_rig_partedit, VIEW3D_PT_bfa_rig_part_tool_object, VIEW3D_PT_bfa_rig_part_tool_pose,
           VIEW3D_PT_bfa_rig_part_tool_edit)


@bpy.app.handlers.persistent
def _alive_handler(*_a):
    P.check_alive()
    C.prune()          # after Ctrl+Z took a part away (Save Armature Asset), the kit's lists forget it


@bpy.app.handlers.persistent
def _load_handler(*_a):
    P.end_session(quiet=True)          # a file load, a revert included, ends Asset Edit Mode: what it holds belongs to the file that is gone
    C.prune()


def register():
    P.register()
    for h in (bpy.app.handlers.undo_post, bpy.app.handlers.redo_post):
        if _alive_handler not in h:
            h.append(_alive_handler)
    if _load_handler not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_load_handler)
    for c in classes:
        try:
            bpy.utils.register_class(c)
        except Exception as ex:
            print("BFA_RIG: could not register %s: %s" % (c.__name__, ex))
    P.register_saved_library()
    wm = bpy.context.window_manager
    kc = wm.keyconfigs.addon if wm is not None and wm.keyconfigs else None
    if kc is not None:
        km = kc.keymaps.new(name="3D View", space_type='VIEW_3D')
        _keymaps.append((km, km.keymap_items.new("bfa_rig.part_pick", 'LEFTMOUSE', 'PRESS')))
        _keymaps.append((km, km.keymap_items.new("bfa_rig.part_cancel", 'ESC', 'PRESS')))
        _keymaps.append((km, km.keymap_items.new("bfa_rig.part_done", 'RET', 'PRESS')))
        _keymaps.append((km, km.keymap_items.new("bfa_rig.part_remove", 'X', 'PRESS')))
        _keymaps.append((km, km.keymap_items.new("bfa_rig.part_remove", 'DEL', 'PRESS')))
        for kmap in (km, kc.keymaps.new(name="Screen", space_type='EMPTY')):
            _keymaps.append((kmap, kmap.keymap_items.new("bfa_rig.part_undo", 'Z', 'PRESS', ctrl=True)))
            _keymaps.append((kmap, kmap.keymap_items.new("bfa_rig.part_redo", 'Z', 'PRESS', ctrl=True, shift=True)))


def unregister():
    for h in (bpy.app.handlers.undo_post, bpy.app.handlers.redo_post):
        if _alive_handler in h:
            h.remove(_alive_handler)
    if _load_handler in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_load_handler)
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
    P.unregister()
