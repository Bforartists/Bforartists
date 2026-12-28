# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7405: Test Drop from Make Armature Asset, and the way back.

A test must leave the artist's armature alone and must be gone without a trace afterwards. So the asset is dropped into an armature of its own, made for the test and marked
on the object (MARK, JSON: which asset, the step it was left at, the meshes as they were). Build Rig from Assets works on it as on any armature, under a guide that says it
is a test. Ending it takes out the built assets by the same function Remove uses (mirror.remove_built: parents, modifiers, vertex groups and weights of the meshes go back),
then the armature. The mark is in the file, so a test cannot be stranded: it ends on Back to Make Asset, on a switch to another tool, on editing another armature, before a
save, and after opening a file that still holds one (an auto save).
"""
import base64
import copy
import json
import zlib

import bpy
from mathutils import Matrix

from . import adjust as A
from . import partedit as P

MARK = "bfa_rig_test"
LATER = {}          # a test that ended while another tool was picked: the details open again with Make Armature Asset


def info(rig):
    if rig is None or rig.type != 'ARMATURE' or MARK not in rig:
        return None
    return json.loads(rig[MARK])


def rigs():
    return [o for o in bpy.data.objects if o.type == 'ARMATURE' and MARK in o]


# --------------------------------------------------------------------------------------------- the meshes as they were
def _meshes_record():
    from . import restore
    out = {}
    for o in bpy.data.objects:
        if o.type == 'MESH':
            out[o.name] = dict(parent=o.parent.name if o.parent else None, parent_type=o.parent_type, parent_bone=o.parent_bone, inverse=[list(r) for r in o.matrix_parent_inverse],
                               world=[list(r) for r in o.matrix_world], modifiers=[m.name for m in o.modifiers], groups=[g.name for g in o.vertex_groups],
                               weights=restore._weights(o) if len(o.vertex_groups) else None)
    return base64.b64encode(zlib.compress(json.dumps(out, separators=(",", ":")).encode())).decode("ascii")


def _meshes_back(packed):
    from . import restore
    for name, rec in json.loads(zlib.decompress(base64.b64decode(packed))).items():
        o = bpy.data.objects.get(name)
        if o is None:
            continue
        for m in [m for m in o.modifiers if m.name not in rec["modifiers"] and m.type == 'ARMATURE']:
            o.modifiers.remove(m)
        for g in [g for g in o.vertex_groups if g.name not in rec["groups"]]:
            o.vertex_groups.remove(g)
        if rec["weights"] is not None:
            restore._restore_weights(o, [tuple(tuple(p) for p in v) for v in rec["weights"]])
        parent = bpy.data.objects.get(rec["parent"]) if rec["parent"] else None
        if o.parent != parent or o.parent_bone != rec["parent_bone"]:
            o.parent = parent
            if parent is not None:
                o.parent_type, o.parent_bone = rec["parent_type"], rec["parent_bone"]
                o.matrix_parent_inverse = Matrix(rec["inverse"])
            o.matrix_world = Matrix(rec["world"])


# --------------------------------------------------------------------------------------------- start and end
def _only(context, ob):
    for o in context.view_layer.objects:
        o.select_set(o == ob)
    context.view_layer.objects.active = ob


def _source(context, rig, name):
    """the armature the drop copies: the asset's own; for an asset of some of the bones a hidden copy of just those, removed with the test"""
    from . import refit
    c = P.PE["c"]
    if not (P.PE.get("subset") or P.PE.get("coll")):
        return rig, None
    bones = json.loads(rig.data.collections_all[P.PE["coll"]]["bfa_rigging_bones"]) if P.PE.get("coll") else sorted(P.PE["subset"])
    if context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    new, _stats = refit.extract_armature(rig, bones, "%s (test source)" % name)
    c = copy.deepcopy(c)
    c["name"] = new.name
    c["builder"].setdefault("payload", {})["description"] = refit.describe_source(new)
    from . import contract as C
    C.write(new, c)
    new.hide_viewport = True
    return new, new.name


def start(context):
    """from the asset details: -> True when the drop of the test is under way"""
    from . import tool, entry, drop
    rig = P.rig_of()
    state = dict(asset=rig.name, selected=[o.name for o in context.view_layer.objects if o.select_get()], name=P.PE["c"]["name"], contract=copy.deepcopy(P.PE["c"]), coll=P.PE.get("coll"),
                 subset=sorted(P.PE["subset"]) if P.PE.get("subset") else None, temp=P.PE.get("temp_object"))
    if context.mode == 'EDIT_ARMATURE':          # one Ctrl+Z from the test leads back here, with this tool
        tool.flush()
        tool._global_step(context, rig, "Before Test Drop", {tool.TOOL_BACK: tool.MAKE_ID})
    source, state["source"] = _source(context, rig, state["name"])
    P.end_session(context, quiet=True)
    if context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    state["meshes"] = _meshes_record()
    ob = entry.new_armature(context, "Test %s" % state["name"])
    ob[MARK] = json.dumps(state, separators=(",", ":"))
    entry.show_shelf(context)
    tool.activate(context)
    tool._global_step(context, ob, "Test Drop", {tool.TOOL_BACK: tool.TOOL_ID})
    drop._defs.clear()
    drop_again(context)
    return True


def drop_again(context):
    """the asset under the mouse, built where one clicks"""
    state = info(context.edit_object)
    bpy.ops.bfa_rig.drop_part('INVOKE_DEFAULT', asset_library_type='LOCAL', relative_asset_identifier=state["source"] or state["asset"], click_start=True)


def end(context, reopen=True):
    """take the test out of the file and go back to the asset's armature. `reopen`: into the details of Make Armature Asset, at the step they were left"""
    from . import mirror, drop, tool, entry
    ob = next(iter(rigs()), None)
    if ob is None:
        return False
    state = info(ob)
    drop.STOPPED[0] += 1          # a drop still waiting for its click goes with the test
    if A.ADJ.get("rig") == ob.name:
        A.ADJ.clear()
    if context.object is not None and context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    _only(context, ob)
    built = [c.name for c in A.asset_colls(ob)]
    if built:
        mirror.remove_built(context, ob, built)
        if context.object is not None and context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
    _meshes_back(state["meshes"])
    for name in (ob.name, state.get("source")):
        o = bpy.data.objects.get(name) if name else None
        if o is not None:
            data = o.data
            bpy.data.objects.remove(o)
            if data.users == 0:
                bpy.data.armatures.remove(data)
    drop.LAST_BUILT.clear()
    drop.BUILT_EARLIER[:] = []
    drop._defs.clear()
    tool.STATE["sig"] = None
    rig = bpy.data.objects.get(state["asset"])
    if rig is None or rig.name not in context.view_layer.objects:
        return True
    _only(context, rig)
    bpy.ops.object.mode_set(mode='EDIT')
    for n in state.get("selected", ()):          # after Edit Mode is entered: a selected armature would be taken into it
        if n in context.view_layer.objects:
            context.view_layer.objects[n].select_set(True)
    LATER.clear()
    if reopen:
        open_details(context, rig, state)
    else:
        LATER.update(state)
    A._redraw()
    return True


def open_details(context, rig, state):
    P.begin(context, rig, state["contract"], subset=state["subset"], coll=state["coll"])
    if state.get("temp"):
        P.PE["temp_object"] = state["temp"]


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
    """called by the tool's timer: a test ends when the artist leaves it, and its details open again when Make Armature Asset is picked"""
    from . import tool
    there = rigs()
    for w in bpy.context.window_manager.windows:
        ob = w.view_layer.objects.active
        if ob is None or ob.type != 'ARMATURE' or ob.mode != 'EDIT':
            continue
        idname = tool._tool_idname(w.workspace)
        if there and not (ob in there and idname == tool.TOOL_ID):
            reopen = idname == tool.MAKE_ID
            print("BFA_RIG test ended: %s" % ("another tool" if ob in there else "another armature"))
            in_view(lambda context: end(context, reopen=reopen))
            bpy.ops.ed.undo_push(message="Test Drop ended")
        elif not there and LATER and idname == tool.MAKE_ID and ob.name == LATER["asset"] and not P.active():
            state = dict(LATER)
            LATER.clear()
            in_view(lambda context: open_details(context, bpy.data.objects[state["asset"]], state))
        return


class BFA_RIG_OT_test_back(bpy.types.Operator):
    """Take the test out again (its bones, weights and collections) and go back to Make Armature Asset where you left it"""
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
        self.report({'INFO'}, "Test of '%s' removed" % name)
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
    if rigs() and not bpy.app.background:
        try:
            in_view(lambda context: end(context, reopen=False))
        except Exception:
            import traceback
            traceback.print_exc()
    LATER.clear()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
