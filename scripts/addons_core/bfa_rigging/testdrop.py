# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Test Drop (#7201): the asset being made is tried on a model from inside Make Armature Asset, and one click takes the
test back.

A test leaves the artist's scene alone and is gone without a trace afterwards. The asset is dropped into an armature of
its own, made for the test and marked on the object (MARK, JSON: which asset, the step it was left at, how the other
objects were). Build Rig from Assets works on it as on any armature, under a guide that says it is a test. Ending it
takes out the built assets by the function Remove uses (mirror.remove_built), puts every object back as it was
recorded, and removes the armature. The mark is in the file, so a test cannot be stranded: it ends on Back to Make
Asset, on a switch to another tool, on editing another armature, before a save, when the add-on is turned off, and after
opening a file that still holds one (an auto save). Ctrl+Z takes back the whole test too (the step taken at its start),
and the details open again as they were.
"""
import base64
import copy
import json
import zlib

import bpy
from bpy.app.translations import pgettext_rpt as rpt_
from mathutils import Matrix

from . import session as A
from . import contract as C
from . import asset_details as P

MARK = "bfa_rig_test"
LATER = {}          # a test that ended while another tool was picked: the details open again with Make Armature Asset
RUNNING = {}        # the state of the test under way: what undo takes away is still known
# the kit's settings on the window manager that a drop changes
SETTINGS = ("bfa_rig_variant", "bfa_rig_flip_root", "bfa_rig_max_radius", "bfa_rig_adj_snap", "bfa_rig_adj_gizmo",
            "bfa_rig_adj_mode")
# the answers that have to be in the armature while it is tried, and go out again with the test
DRAFT = (C.PROP, C.PROP_VERSION)


def info(rig):
    if rig is None or rig.type != 'ARMATURE' or MARK not in rig:
        return None
    return json.loads(rig[MARK])


def rigs():
    return [o for o in bpy.data.objects if o.type == 'ARMATURE' and MARK in o]


# --------------------------------------------------------------------------------------------- the objects as they were
def _record():
    """every object as a drop and a Build may change it: parent, modifiers, constraints, and of a mesh the vertex
    groups with their weights. Packed: a dense mesh has millions of weights"""
    from . import restore
    out = {}
    for o in bpy.data.objects:
        rec = dict(uid=o.session_uid, parent=o.parent.name if o.parent else None,
                   parent_type=o.parent_type, parent_bone=o.parent_bone,
                   inverse=[list(r) for r in o.matrix_parent_inverse], world=[list(r) for r in o.matrix_world],
                   modifiers=[[m.name, m.object.name if m.type == 'ARMATURE' and m.object else None]
                              for m in o.modifiers],
                   muted={c.name: c.mute for c in o.constraints})
        if o.type == 'MESH':
            rec.update(groups=[[g.name, g.lock_weight] for g in o.vertex_groups],
                       active_group=o.vertex_groups.active_index,
                       weights=restore._weights(o) if len(o.vertex_groups) else None)
        out[o.name] = rec
    return base64.b64encode(zlib.compress(json.dumps(out, separators=(",", ":")).encode())).decode("ascii")


def _find(name, uid, here):
    """the object of a record. `here`: the test was started in this session, so one renamed since is known by its uid;
    in a file opened again the uids are others"""
    ob = bpy.data.objects.get(name)
    if ob is None and here:
        ob = next((o for o in bpy.data.objects if o.session_uid == uid), None)
    return ob


def _groups_back(o, rec):
    from . import restore
    names = [name for name, _lock in rec["groups"]]
    for g in [g for g in o.vertex_groups if g.name not in names]:
        o.vertex_groups.remove(g)
    # vertices added or deleted since: the weights, kept by number, would land on others, so what is there stays
    if rec["weights"] is not None and len(rec["weights"]) != len(o.data.vertices):
        return
    snap = [tuple((name, w) for name, w in v) for v in rec["weights"]] if rec["weights"] is not None else None
    if [g.name for g in o.vertex_groups] != names:
        # one of the artist's groups is gone or out of its place (it had the name of a bone of the test): all anew, in
        # their order
        o.vertex_groups.clear()
        for name in names:
            o.vertex_groups.new(name=name)
    if snap is not None:
        restore._restore_weights(o, snap)
    for g, (_name, lock) in zip(o.vertex_groups, rec["groups"]):
        g.lock_weight = lock
    if rec["active_group"] >= 0:
        o.vertex_groups.active_index = rec["active_group"]


def _objects_back(packed, here):
    for name, rec in json.loads(zlib.decompress(base64.b64decode(packed))).items():
        o = _find(name, rec["uid"], here)
        if o is None or not o.is_editable:
            continue
        had = {n: target for n, target in rec["modifiers"]}
        for m in [m for m in o.modifiers if m.name not in had and m.type == 'ARMATURE']:
            o.modifiers.remove(m)
        for m in o.modifiers:
            if m.type == 'ARMATURE' and had.get(m.name):
                target = bpy.data.objects.get(had[m.name])
                if m.object != target:
                    m.object = target
        for c in o.constraints:
            if c.name in rec["muted"] and c.mute != rec["muted"][c.name]:
                c.mute = rec["muted"][c.name]
        if o.type == 'MESH':
            _groups_back(o, rec)
        parent = bpy.data.objects.get(rec["parent"]) if rec["parent"] else None
        if o.parent != parent or o.parent_bone != rec["parent_bone"] or o.parent_type != rec["parent_type"]:
            o.parent = parent
            if parent is not None:
                o.parent_type, o.parent_bone = rec["parent_type"], rec["parent_bone"]
                o.matrix_parent_inverse = Matrix(rec["inverse"])
            o.matrix_world = Matrix(rec["world"])


def _settings(context):
    wm = context.window_manager
    out = {n: [wm.is_property_set(n), getattr(wm, n)] for n in SETTINGS}
    out["snap"] = context.scene.bfa_rig_snap
    return out


def _settings_back(context, kept):
    wm = context.window_manager
    for n in SETTINGS:
        was_set, value = kept[n]
        if not was_set:
            wm.property_unset(n)
            continue
        try:
            setattr(wm, n, value)
        except TypeError:          # a variant of another asset: the next drag sets it anew
            pass
    if context.scene.bfa_rig_snap != kept["snap"]:
        context.scene.bfa_rig_snap = kept["snap"]


def _draft_back(rig, kept):
    for key, value in kept.items():
        if value is not None:
            rig[key] = value
        elif key in rig:
            del rig[key]


# --------------------------------------------------------------------------------------------- start and end
def _only(context, ob):
    for o in context.view_layer.objects:
        o.select_set(o == ob)
    context.view_layer.objects.active = ob


def _source(context, rig, name):
    """the armature the drop copies: the asset's own; for an asset of some of the bones a hidden copy of just those,
    removed with the test"""
    from . import refit
    c = P.PE["c"]
    if not (P.PE.get("subset") or P.PE.get("coll")):
        return rig, None
    coll = P.PE.get("coll")
    bones = json.loads(rig.data.collections_all[coll]["bfa_rigging_bones"]) if coll else sorted(P.PE["subset"])
    if context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    new, _stats = refit.extract_armature(rig, bones, "%s (test source)" % name)
    c = copy.deepcopy(c)
    c["name"] = new.name
    c["builder"].setdefault("payload", {})["description"] = refit.describe_source(new)
    C.write(new, c)
    new.hide_viewport = True
    return new, new.name


def start(context):
    """from the asset details: -> True when the drop of the test is under way"""
    from . import tool, entry, drop
    rig = P.rig_of()
    state = dict(asset=rig.name, uid=rig.session_uid,
                 selected=[o.name for o in context.view_layer.objects if o.select_get()],
                 in_mode=[o.name for o in context.objects_in_mode], settings=_settings(context), draft={})
    if context.mode == 'EDIT_ARMATURE':          # one Ctrl+Z from the test leads back here, with this tool
        tool.flush()
        tool._global_step(context, rig, "Before Test Drop", {tool.TOOL_BACK: tool.MAKE_ID})
    contract = copy.deepcopy(P.PE["c"])          # as the artist left them: writing the draft adds hints to them
    if not (P.PE.get("subset") or P.PE.get("coll")):          # the drop reads the answers from the armature
        state["draft"] = {k: rig.get(k) for k in DRAFT}
        P.write_draft()
    pe = P.PE
    state.update(name=pe["c"]["name"], contract=contract, coll=pe.get("coll"),
                 subset=sorted(pe["subset"]) if pe.get("subset") else None, temp=pe.get("temp_object"),
                 sel=pe.get("sel"), guessed=pe.get("guessed", False), notice=pe.get("notice", ""),
                 dirty=pe.get("dirty", False), back=pe.get("back"), came=sorted(pe.get("came") or ()))
    source, state["source"] = _source(context, rig, state["name"])
    P.end_session(context, quiet=True)
    if context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    state["objects"] = _record()
    ob = entry.new_armature(context, "Test %s" % state["name"])
    ob[MARK] = json.dumps(state, separators=(",", ":"))
    RUNNING.clear()
    RUNNING.update(state)
    entry.show_shelf(context)
    tool.activate(context)
    tool._global_step(context, ob, "Test Drop", {tool.TOOL_BACK: tool.TOOL_ID})
    drop._defs.clear()
    drop_again(context)
    return True


def drop_again(context):
    """the asset under the mouse, built where one clicks"""
    state = info(context.edit_object)
    bpy.ops.bfa_rig.asset_drop('INVOKE_DEFAULT', asset_library_type='LOCAL',
                              relative_asset_identifier=state["source"] or state["asset"], click_start=True)


def end(context, reopen=True):
    """takes the test out of the file and goes back to the asset's armature. `reopen`: into the details of Make Armature
    Asset, as they were left. The test armature may be gone (deleted by hand: what it did to the meshes is still taken
    back) or there twice (duplicated)"""
    from . import mirror, drop, tool
    there = rigs()
    here = bool(RUNNING)
    state = info(there[0]) if there else dict(RUNNING)
    if not state:
        return False
    RUNNING.clear()
    drop.STOPPED[0] += 1          # a drop still waiting for its click goes with the test
    if not there or A.ADJ.get("rig") in [o.name for o in there]:
        A.ADJ.clear()
    if context.object is not None and context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in there:
        built = [c.name for c in A.asset_colls(ob)]
        if built and ob.name in context.view_layer.objects:
            _only(context, ob)
            mirror.remove_built(context, ob, built)
            if context.object is not None and context.object.mode != 'OBJECT':
                bpy.ops.object.mode_set(mode='OBJECT')
    _objects_back(state["objects"], here)
    for name in [o.name for o in there] + [state.get("source")]:
        o = bpy.data.objects.get(name) if name else None
        if o is not None:
            data = o.data
            bpy.data.objects.remove(o)
            if data.users == 0:
                bpy.data.armatures.remove(data)
    drop.LAST_BUILT.clear()
    drop._defs.clear()
    tool.STATE["sig"] = None
    _settings_back(context, state["settings"])
    rig = _find(state["asset"], state["uid"], here)
    if rig is None or rig.name not in context.view_layer.objects:
        return True
    state["asset"] = rig.name
    _draft_back(rig, state["draft"])
    # the armatures that were in Edit Mode together are selected before it is entered, the rest after: a selected
    # armature would be taken into it
    _only(context, rig)
    for n in state["in_mode"]:
        if n in context.view_layer.objects:
            context.view_layer.objects[n].select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for o in context.view_layer.objects:
        o.select_set(o.name in state["selected"])
    LATER.clear()
    if reopen:
        open_details(context, rig, state)
    else:
        LATER.update(state)
    A._redraw()
    return True


def open_details(context, rig, state):
    P.begin(context, rig, state["contract"], subset=state["subset"], coll=state["coll"], notice=state["notice"])
    # what Cancel needs to put the scene back, and what the artist had picked
    for key, value in (("temp_object", state["temp"]), ("back", state["back"]), ("came", set(state["came"]))):
        if value:
            P.PE[key] = value
    P.PE.update(sel=tuple(state["sel"]) if state["sel"] else None, guessed=state["guessed"], dirty=state["dirty"])
    P.sync_props()


def undone():
    """after undo or redo: a test that went with it leaves its answers to open again; one that came back is under way"""
    there = rigs()
    if not there and RUNNING:
        LATER.clear()
        LATER.update(RUNNING)
        RUNNING.clear()
    elif there and not RUNNING:
        RUNNING.update(info(there[0]))


def in_view(fn):
    """run `fn(context)` inside a 3D View, from a timer or a handler"""
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            region = next((r for r in a.regions if r.type == 'WINDOW'), None) if a.type == 'VIEW_3D' else None
            if region is not None:
                with bpy.context.temp_override(window=w, area=a, region=region):
                    return fn(bpy.context)
    return fn(bpy.context)


def watch():
    """called by the tool's timer: a test ends when the artist leaves it, and its details open again when Make Armature
    Asset is picked"""
    from . import tool
    there = rigs()
    if not there and RUNNING:          # the test armature was deleted by hand (undo has its own way, undone())
        in_view(end)
        bpy.ops.ed.undo_push(message="Test Drop ended")
        return
    for w in bpy.context.window_manager.windows:
        ob = w.view_layer.objects.active
        if ob is None or ob.type != 'ARMATURE' or ob.mode != 'EDIT':
            continue
        idname = tool._tool_idname(w.workspace)
        if there and not (ob in there and idname == tool.TOOL_ID):
            reopen = idname == tool.MAKE_ID
            if bpy.app.debug_python:
                print("BFA_RIG: test ended, %s" % ("another tool" if ob in there else "another armature"))
            in_view(lambda context: end(context, reopen=reopen))
            bpy.ops.ed.undo_push(message="Test Drop ended")
        elif not there and LATER and idname == tool.MAKE_ID and ob.name == LATER["asset"] and not P.active():
            state = dict(LATER)
            LATER.clear()
            in_view(lambda context: open_details(context, bpy.data.objects[state["asset"]], state))
        return


class BFA_RIG_OT_test_back(bpy.types.Operator):
    """Take the test out again (its bones, weights and collections) and go back to Make Armature Asset where you """ \
        """left it"""
    bl_idname = "bfa_rig.test_back"
    bl_label = "Back to Make Asset"
    bl_options = {'REGISTER'}          # the undo step is taken by tool.file_step

    @classmethod
    def poll(cls, context):
        from . import tool
        return tool.build_on(context) and info(context.edit_object) is not None

    def execute(self, context):
        from . import tool
        name = info(context.edit_object)["name"]
        tool.file_step(context, "Back to Make Asset", lambda: end(context), back=tool.TOOL_ID)
        self.report({'INFO'}, rpt_("Test of '%s' removed") % name)
        return {'FINISHED'}


class BFA_RIG_OT_test_again(bpy.types.Operator):
    """Drop the asset being tested: click a limb, a socket or a mesh"""
    bl_idname = "bfa_rig.test_again"
    bl_label = "Test Drop"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        from . import tool
        return tool.build_on(context) and info(context.edit_object) is not None

    def execute(self, context):
        drop_again(context)
        return {'FINISHED'}


classes = (BFA_RIG_OT_test_back, BFA_RIG_OT_test_again)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    if rigs() or RUNNING:          # turned off in the middle of a test: the test goes first
        try:
            in_view(lambda context: end(context, reopen=False))
        except Exception:
            import traceback
            traceback.print_exc()
    LATER.clear()
    RUNNING.clear()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
