# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Test Drop (#7201). Guards: however a test ends (Back, Esc, undo, a save, another file, another tool, the add-on turned
off) the scene is as it was before it, bit for bit, and the asset details are as they were left. The drop of the test is
made by the drop's functions, because the modal operator needs a window.

    bforartists -b --factory-startup --python-exit-code 1 --python test_test_drop.py
"""

import json
import os
import sys
import tempfile

import bmesh

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit_test
import test_restore as restoring          # the comparison of the whole scene
import kit_tool as kit
from kit_tool import A, Vector, bpy, check, drop, section
from asset_kit import P, details, fresh, own, place, save

import bfa_rigging
from bfa_rigging import entry, mirror, testdrop

kit_test._SECTIONS.clear()          # the sections of the imported tests are not this test's
testdrop.drop_again = lambda context: None          # the modal needs a window
TMP = tempfile.mkdtemp(prefix="bfa_rig_testdrop_")


def state():
    """the whole scene as the restore tests compare it, with what a test could also leave: the tool, the kit's
    settings, the groups' locks and order, hidden objects and the other kinds of data"""
    out = restoring.scene_state()
    wm = bpy.context.window_manager
    out["tool"] = kit.tool()._tool_idname(bpy.context.workspace)
    out["settings"] = {n: str(getattr(wm, n, None)) for n in testdrop.SETTINGS}
    out["snap"] = getattr(bpy.context.scene, "bfa_rig_snap", None)
    out["scene props"] = restoring.props(bpy.context.scene)
    out["more data"] = {k: sorted(i.name for i in getattr(bpy.data, k))
                        for k in ("materials", "node_groups", "images", "shape_keys", "texts")}
    out["hidden"] = sorted(o.name for o in bpy.data.objects if o.hide_viewport)
    for o in bpy.data.objects:
        if o.type == 'MESH':
            out["objects"][o.name]["locks"] = [g.lock_weight for g in o.vertex_groups]
            out["objects"][o.name]["active_group"] = o.vertex_groups.active_index
    return out


def answers():
    """the asset details as the artist sees them"""
    if not P.active():
        return None
    pe = P.PE
    return dict(c=json.dumps(pe["c"], sort_keys=True), subset=sorted(pe["subset"] or ()), coll=pe.get("coll"),
                sel=pe.get("sel"), dirty=pe.get("dirty"), rig=pe.get("rig"), back=pe.get("back"),
                came=sorted(pe.get("came") or ()))


def same(name, before, was=None, skip=()):
    diff = restoring.S.differences({k: v for k, v in before.items() if k not in skip},
                                   {k: v for k, v in state().items() if k not in skip})
    check("%s: the scene is as before the test" % name, not diff, count=len(diff), first=diff[:8])
    if was is not None:
        check("%s: the details are as they were left" % name, answers() == was, was=was, now=answers())


def same_meshes(name, before):
    """groups, weights, modifiers and parenting of every mesh, for a state where the mode or the tool may differ"""
    now = state()["objects"]
    for o in bpy.data.objects:
        if o.type == 'MESH':
            diff = restoring.S.differences(before["objects"][o.name], now[o.name])
            check("%s mesh %s is as before" % (name, o.name), not diff, first=diff[:6])


def build_in_test(x=0.45, z=1.42):
    """drops the asset being tested and builds -> (assets built, vertex groups of the body)"""
    ob = bpy.context.edit_object
    info = testdrop.info(ob)
    place(drop.definition_from_object(bpy.data.objects[info["source"] or info["asset"]], "local"), x, z)
    kit.build_op()
    rig = bpy.context.edit_object or bpy.context.object
    bodies = [o for o in bpy.data.objects if o.type == 'MESH']
    return len(A.asset_colls(rig)), sum(len(o.vertex_groups) for o in bodies)


def run_test(tag, x=0.45, z=1.42):
    """Test Drop from the open details, built -> (scene before, answers before)"""
    before, was = state(), answers()
    bpy.ops.bfa_rig.asset_test()
    ob = bpy.context.edit_object
    check("%s: the test is on" % tag, testdrop.info(ob) is not None and kit.tool().build_on(bpy.context),
          rig=getattr(ob, "name", None))
    n, groups = build_in_test(x, z)
    check("%s: built in the test" % tag, n >= 1, built=n, groups=groups)
    return before, was


def back(tag):
    r = bpy.ops.bfa_rig.test_back()
    check("%s: Back ran" % tag, r == {'FINISHED'} and not testdrop.rigs(), ret=list(r))


def ready(**kw):
    fresh()
    ob = own(**kw)
    details()
    return ob


@section
def by_button():
    ready()
    before, was = run_test("button")
    back("button")
    same("button", before, was)
    check("button: the tool is Make Armature Asset", kit.tool()._tool_idname(bpy.context.workspace)
          == kit.tool().MAKE_ID)


@section
def by_esc():
    ready()
    before, was = run_test("Esc")
    r = bpy.ops.bfa_rig.tool_key(action='ESC')
    check("Esc: ran", r == {'FINISHED'} and not testdrop.rigs(), ret=list(r))
    same("Esc", before, was)


@section
def by_undo():
    """Ctrl+Z all the way back instead of the button"""
    ready()
    bpy.ops.ed.undo_push(message="details open")
    before, was = state(), answers()
    run_test("undo")
    for i in range(12):
        if not testdrop.rigs():
            break
        kit.step()
    check("undo: the test is gone", not testdrop.rigs(), steps=i)
    testdrop.watch()          # the timer's part: the details open again
    check("undo: the details opened again", P.active())
    same("undo", before)
    check("undo: the answers are the same", P.active() and answers()["c"] == was["c"])


@section
def by_save():
    """a save in the middle: the test ends first, so no file holds half a test"""
    ready()
    before, was = run_test("save")
    path = os.path.join(TMP, "mid_test.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
    check("save: the test ended", not testdrop.rigs())
    same("save", before, was)
    bpy.ops.wm.open_mainfile(filepath=path)
    check("save: the file holds no test", not testdrop.rigs()
          and sorted(o.name for o in bpy.data.objects) == sorted(before["data"]["objects"]),
          objects=[o.name for o in bpy.data.objects])
    same_meshes("save: the file's", before)


@section
def by_file_that_holds_a_test():
    """a file written without the save handlers (an auto save) has the mark in it: it can be ended"""
    ready()
    before, _was = run_test("auto save")
    path = os.path.join(TMP, "auto.blend")
    handler = kit.tool()._save_pre
    bpy.app.handlers.save_pre.remove(handler)
    try:
        bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
    finally:
        bpy.app.handlers.save_pre.append(handler)
    bpy.ops.wm.open_mainfile(filepath=path)
    check("auto save: the file holds the test", len(testdrop.rigs()) == 1)
    testdrop.end(bpy.context, reopen=False)          # load_post does this by a timer, which needs a window
    after = state()
    for key in ("armatures", "data"):
        diff = restoring.S.differences(before[key], after[key])
        check("auto save: %s as before" % key, not diff, first=diff[:6])
    same_meshes("auto save: the", before)


@section
def by_another_file():
    """File > New or Open in the middle: nothing of the test reaches the other file"""
    ready()
    path = os.path.join(TMP, "plain.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
    run_test("another file")
    bpy.ops.wm.open_mainfile(filepath=path)
    check("another file: no test, nothing kept", not testdrop.rigs() and not testdrop.LATER and not testdrop.RUNNING
          and not P.active() and not A.pending(), later=list(testdrop.LATER), running=list(testdrop.RUNNING))
    ready()
    before, was = run_test("after it")
    bpy.ops.wm.read_homefile(use_empty=True)
    check("File > New: no test, nothing kept", not testdrop.rigs() and not testdrop.LATER and not testdrop.RUNNING
          and not bpy.data.armatures, armatures=list(bpy.data.armatures.keys()))


@section
def by_add_on_off():
    ready()
    before, _was = run_test("add-on off")
    bfa_rigging.unregister()
    try:
        check("add-on off: the test went with it", not testdrop.rigs())
        same("add-on off", before, skip=("tool", "settings", "snap"))
    finally:
        bfa_rigging.register()


@section
def by_another_tool():
    ready()
    before, was = run_test("tool")
    kit.tool().activate(bpy.context, "builtin.select_box")          # as a click in the tool shelf does
    testdrop.watch()
    check("tool: the test ended", not testdrop.rigs() and bool(testdrop.LATER))
    same("tool", before, skip=("tool",))
    check("tool: the picked tool stays", kit.tool()._tool_idname(bpy.context.workspace) == "builtin.select_box")
    kit.tool().activate(bpy.context, kit.tool().MAKE_ID)
    testdrop.watch()
    check("tool: the details open with Make Armature Asset", answers() == was, was=was, now=answers())


@section
def twice():
    ready()
    before, was = run_test("first")
    back("first")
    same("first", before, was)
    run_test("second")
    back("second")
    same("second", before, was)


@section
def some_bones():
    fresh()
    own(extra=(("other", (0, 0, 0), (0, 0, 0.3)),))
    kit.body().select_set(True)          # something else is selected too
    details()
    before, was = run_test("some bones")
    check("some bones: a hidden source of them", any(o.hide_viewport for o in bpy.data.objects))
    back("some bones")
    same("some bones", before, was)


@section
def built_copy():
    """an asset dropped into a rig and built, its details opened from the built bones and tested"""
    ready()
    save()
    d = drop.definition_from_object(next(o for o in bpy.data.objects if o.asset_data), "local")
    bpy.ops.object.mode_set(mode='OBJECT')
    entry.new_armature(bpy.context, "Rig")
    kit.tool_on()
    place(d, 0.45, 1.42)
    kit.build_op()
    rig = bpy.context.edit_object
    coll = A.asset_colls(rig)[0]
    names = json.loads(coll["bfa_rigging_bones"])
    for b in rig.data.edit_bones:
        b.select = b.select_head = b.select_tail = b.name in names
    rig.data.edit_bones.active = rig.data.edit_bones[names[0]]
    kit.tool().activate(bpy.context, kit.tool().MAKE_ID)
    bpy.ops.bfa_rig.asset_edit()
    check("built copy: opens in the details", P.active() and P.PE.get("coll") == coll.name)
    before, was = run_test("built copy", x=-0.45)
    back("built copy")
    same("built copy", before, was)


@section
def rigged_by_the_kit():
    """the model carries a rig of the kit already"""
    fresh()
    kit.new_armature()
    kit.add("leg", "L")
    kit.build_op()
    bpy.ops.object.mode_set(mode='OBJECT')
    check("kit rig: the mesh has weights before", len(kit.body().vertex_groups) > 0)
    own()
    details()
    before, was = run_test("kit rig")
    back("kit rig")
    same("kit rig", before, was)


def hand_rig(names):
    """a hand-made armature that skins the body, with groups of the artist's own (one locked, one active)"""
    body = kit.body()
    arm = bpy.data.armatures.new("Hand")
    ob = bpy.data.objects.new("Hand", arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    for i, n in enumerate(names):
        eb = arm.edit_bones.new(n)
        eb.head, eb.tail = (0.2 + 0.2 * i, 0.0, 1.43), (0.4 + 0.2 * i, 0.0, 1.43)
    bpy.ops.object.mode_set(mode='OBJECT')
    for i, n in enumerate(names):
        g = body.vertex_groups.new(name=n)
        g.add(list(range(i * 50, i * 50 + 120)), 0.25 * (i + 1), 'REPLACE')
    body.vertex_groups[0].lock_weight = True
    body.vertex_groups.active_index = 1
    body.modifiers.new("Hand Skin", 'ARMATURE').object = ob
    world = body.matrix_world.copy()
    body.parent = ob
    body.matrix_world = world
    bpy.context.view_layer.update()


@section
def hand_made_rig():
    """a model bound to a hand-made armature: its weights are not touched"""
    fresh()
    hand_rig(("hand_one", "hand_two"))
    own()
    details()
    before, was = run_test("hand rig")
    back("hand rig")
    same("hand rig", before, was)


@section
def hand_made_rig_with_the_same_names():
    """the artist's groups have the names of the bones of the asset"""
    fresh()
    hand_rig(("a", "b"))
    own()
    details()
    before, was = run_test("same names")
    back("same names")
    same("same names", before, was)


@section
def paint_and_settings():
    """weights painted and the kit's settings changed during the test"""
    fresh()
    g = kit.body().vertex_groups.new(name="mine")
    g.add(list(range(500)), 0.3, 'REPLACE')
    own()
    details()
    before, was = run_test("paint")
    body = kit.body()
    body.vertex_groups["mine"].add(list(range(0, len(body.data.vertices), 3)), 0.77, 'REPLACE')
    body.vertex_groups.new(name="painted by hand").add(list(range(200)), 0.5, 'REPLACE')
    wm = bpy.context.window_manager
    wm.bfa_rig_flip_root, wm.bfa_rig_max_radius = True, 0.5
    bpy.context.scene.bfa_rig_snap = False
    back("paint")
    same("paint", before, was)


@section
def mirror_on():
    """with X-Axis Mirror on, on the asset's armature and in the test"""
    ob = ready()
    ob.data.use_mirror_x = True
    before, was = state(), answers()
    bpy.ops.bfa_rig.asset_test()
    bpy.context.edit_object.data.use_mirror_x = True
    n, _groups = build_in_test()
    check("mirror: both sides built in the test", n == 2, built=n)
    back("mirror")
    same("mirror", before, was)


@section
def cancel_after_a_test():
    """Edit Asset of a library file brings a copy in; a test in between must not keep Cancel from taking it out"""
    ready()
    save("Lib")
    path = os.path.join(TMP, "Lib.blend")
    asset = next(o for o in bpy.data.objects if o.asset_data)
    name = asset.name
    bpy.data.libraries.write(path, {asset})
    ready()
    save("Mine")          # the active armature is one the kit knows: Edit Asset of a path needs that without a shelf
    bpy.ops.object.mode_set(mode='OBJECT')
    kit.tool().sync(force=True)
    before = state()
    r = bpy.ops.bfa_rig.asset_edit(asset_library_type='ALL',
                                  relative_asset_identifier=path.replace("\\", "/") + "/Object/" + name)
    if not P.active():
        kit_test.SKIPPED.append("Cancel after Test Drop of a library asset: the file could not be opened here")
        return
    run_test("library asset")
    back("library asset")
    bpy.ops.bfa_rig.asset_cancel()
    after = state()
    for key in ("armatures", "data", "objects"):
        diff = restoring.S.differences(before[key], after[key])
        check("library asset: Cancel afterwards leaves %s as before" % key, not diff, first=diff[:6], ret=list(r))


def mine():
    """an asset's armature next to a body that has a vertex group of the artist's own"""
    fresh()
    kit.body().vertex_groups.new(name="mine").add(list(range(500)), 0.3, 'REPLACE')
    own(extra=(("other", (0, 0, 0), (0, 0, 0.3)),))
    details()


@section
def deleted_by_hand():
    """the test armature deleted with the program's own Delete: what the test did to the meshes goes all the same"""
    mine()
    before, was = run_test("deleted")
    ob = bpy.context.edit_object
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.data.armatures.remove(ob.data)
    testdrop.watch()          # the timer's part
    check("deleted: the test ended", not testdrop.rigs() and not testdrop.RUNNING)
    same("deleted", before, was)


@section
def saved_after_a_delete_by_hand():
    """a save before the timer noticed the delete"""
    mine()
    before, was = run_test("deleted, saved")
    ob = bpy.context.edit_object
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.data.armatures.remove(ob.data)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(TMP, "deleted.blend"), copy=True)
    same("deleted, saved", before, was)


@section
def duplicated():
    """the test armature copied by the artist: neither of the two is left behind"""
    ready()
    before, was = run_test("duplicated")
    ob = bpy.context.edit_object
    bpy.ops.object.mode_set(mode='OBJECT')
    two = ob.copy()
    two.data = ob.data.copy()
    bpy.context.scene.collection.objects.link(two)
    testdrop.end(bpy.context)
    check("duplicated: none is left", not testdrop.rigs(), left=[o.name for o in testdrop.rigs()])
    same("duplicated", before, was)


@section
def mesh_edited():
    """vertices deleted during the test: the recorded weights are by vertex number and must not land on others"""
    mine()
    run_test("mesh edited")
    bpy.ops.object.mode_set(mode='OBJECT')
    mesh = kit.body().data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=bm.verts[100:140], context='VERTS')
    bm.to_mesh(mesh)
    bm.free()
    testdrop.end(bpy.context)
    body = kit.body()
    n = sum(len(v.groups) for v in mesh.vertices)
    check("mesh edited: only the artist's group, on its own vertices", [g.name for g in body.vertex_groups] == ["mine"]
          and n == 460, groups=[g.name for g in body.vertex_groups], weights=n)


@section
def asset_renamed():
    """the asset's armature renamed during the test: it is still the one to go back to"""
    ready()
    _before, was = run_test("renamed")
    bpy.data.objects["Own"].name = "Renamed"
    back("renamed")
    check("renamed: its details are open again", P.active() and bpy.context.edit_object.name == "Renamed"
          and answers()["c"] == was["c"], mode=bpy.context.mode)


@section
def changed_by_hand_in_the_test():
    """the mesh's groups, locks and parent changed by hand during the test, from answers with unsaved changes"""
    fresh()
    hand_rig(("hand_one", "hand_two", "hand_three"))
    own()
    details()
    P.PE["dirty"] = True
    before, was = run_test("by hand")
    body = kit.body()
    body.vertex_groups[0].lock_weight = False
    body.vertex_groups.remove(body.vertex_groups["hand_two"])
    body.vertex_groups.active_index = 0
    body.parent = None
    body.matrix_world.translation.x += 0.3
    back("by hand")
    same("by hand", before, was)


@section
def on_a_cutout():
    """the same promise on a flat cutout character: Back gives every piece as it was, mesh and transforms included"""
    fresh()
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    with bpy.data.libraries.load(os.path.join(kit_test.DATA, "flat_body.blend")) as (src, dst):
        dst.objects = src.objects
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    own()
    details()

    def pieces():
        return {o.name: (o.data.name, len(o.data.vertices), tuple(tuple(v.co) for v in o.data.vertices),
                         tuple(tuple(r) for r in o.matrix_basis), tuple(tuple(r) for r in o.matrix_world),
                         o.parent.name if o.parent else None, o.parent_type, o.parent_bone,
                         tuple(tuple(r) for r in o.matrix_parent_inverse), [g.name for g in o.vertex_groups],
                         [m.name for m in o.modifiers])
                for o in bpy.data.objects if o.type == 'MESH'}

    was = pieces()
    before, answered = run_test("cutout", 0.295, 1.305)
    attached = [o.name for o in bpy.data.objects if o.type == 'MESH' and o.parent is not None]
    check("cutout: pieces followed in the test", len(attached) >= 3, pieces=attached)
    back("cutout")
    same("cutout", before, answered)
    now = pieces()
    check("cutout: every piece is bit for bit as before", was == now,
          first=[n for n in was if was[n] != now.get(n)][:5])


kit.main("test_test_drop")
