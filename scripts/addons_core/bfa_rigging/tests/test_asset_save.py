# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Saving an armature asset must never cost the artist anything (#7201): Save Armature Asset changes only what it says,
a save that fails leaves the file as it was, Save to Library writes only into the chosen folder, never over a file that
is not this asset's, and keeps the old file when it fails; Cancel leaves the scene as it was.

Every file is written below the temporary folder of the test: the writer is guarded, and the add-on's own folder and the
working folder are compared before and after.

    bforartists -b --factory-startup --python-exit-code 1 --python test_asset_save.py
"""

import errno
import hashlib
import os
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit_tool as kit
from kit_tool import A, bpy, check, section
from asset_kit import OTHER, P, details, fresh, own, save, select_bones, shot, differ, states

from bfa_rigging import drop, asset_details_ui
from bfa_rigging import contract as C

LIB = os.path.join(kit.TMP, "library")
ADDON = os.path.dirname(os.path.abspath(P.__file__))
OUTSIDE = []          # writes that did not go below the temporary folder


def listing(folder):
    out = []
    for base, _dirs, files in os.walk(folder):
        out += [os.path.join(base, f) for f in files if "__pycache__" not in base]
    return sorted(out)


BEFORE = (listing(ADDON), sorted(os.listdir(os.getcwd())))
WRITE = P._write_blend


def guarded(path, ids):
    if not os.path.abspath(path).lower().startswith(os.path.abspath(kit.TMP).lower() + os.sep):
        OUTSIDE.append(path)
        raise OSError("outside the test folder")
    WRITE(path, ids)


P._write_blend = guarded


# --------------------------------------------------------------------------------------------- what the file holds
def plain(x):
    if hasattr(x, "to_dict"):
        return x.to_dict()
    if hasattr(x, "to_list"):
        return x.to_list()
    return getattr(x, "name", x)


def rna(item):
    """every setting of a constraint or a modifier"""
    out = {}
    for p in item.bl_rna.properties:
        if p.identifier == "rna_type" or p.type == 'COLLECTION':
            continue
        v = getattr(item, p.identifier)
        out[p.identifier] = tuple(v) if getattr(p, "is_array", False) else plain(v)
    return repr(sorted(out.items()))


def props(owner):
    return repr(sorted((k, plain(owner[k])) for k in owner.keys()))


def everything():
    """the file bit for bit: names, parenting, bones with rolls and properties, constraints, collections, weights,
    modifiers"""
    if bpy.context.edit_object:
        bpy.context.edit_object.update_from_editmode()
    out = {}
    for o in bpy.data.objects:
        d = dict(data=o.data.name if o.data else None, parent=(o.parent.name if o.parent else None, o.parent_type,
                 o.parent_bone), world=tuple(x for r in o.matrix_world for x in r), props=props(o),
                 asset=bool(o.asset_data), mods=[rna(m) for m in o.modifiers], cons=[rna(c) for c in o.constraints],
                 users=sorted(c.name for c in o.users_collection))
        if o.type == 'ARMATURE':
            a = o.data
            d["dprops"] = props(a)
            d["bones"] = [(b.name, b.parent.name if b.parent else None, b.use_connect, b.use_deform,
                           tuple(x for r in b.matrix_local for x in r), b.length, props(b)) for b in a.bones]
            d["pose"] = [(b.name, [rna(c) for c in b.constraints], props(b), tuple(b.location)) for b in o.pose.bones]
            # in Edit Mode the edit bones hold who belongs where
            members = (lambda c: [e.name for e in a.edit_bones if c.name in {x.name for x in e.collections}]) \
                if a.is_editmode else (lambda c: [b.name for b in c.bones])
            d["colls"] = [(c.name, props(c), sorted(members(c))) for c in a.collections_all]
        if o.type == 'MESH':
            d["groups"] = [g.name for g in o.vertex_groups]
            d["weights"] = [(v.index, g.group, g.weight) for v in o.data.vertices for g in v.groups]
        out["object " + o.name] = d
    out["armatures"] = sorted(a.name for a in bpy.data.armatures)
    out["actions"] = sorted(a.name for a in bpy.data.actions)
    return out


def changed(a, b):
    out = []
    for k in sorted(set(a) | set(b)):
        if a.get(k) != b.get(k):
            if isinstance(a.get(k), dict) and isinstance(b.get(k), dict):
                out += ["%s.%s" % (k, j) for j in a[k] if a[k][j] != b[k].get(j)]
            else:
                out.append(k)
    return out


def rigged(extra=OTHER):
    """an armature of the artist's own with everything a careless save could touch: a constraint, custom properties,
    a bone collection, a mesh skinned to it and an object parented to a bone"""
    fresh()
    ob = own(extra=extra)
    bpy.ops.object.mode_set(mode='OBJECT')
    ob["note"] = "mine"
    ob.data["data_note"] = 7
    ob.data.bones["b"]["bone_note"] = [1.0, 2.0]
    con = ob.pose.bones["c"].constraints.new('COPY_ROTATION')
    con.target, con.subtarget, con.influence = ob, "a", 0.25
    coll = ob.data.collections.new("Mine")
    coll.assign(ob.data.bones["a"])
    me = bpy.data.meshes.new("Skin")
    me.from_pydata([(0.3, 0, 1.43), (0.5, 0, 1.43), (0.4, 0.05, 1.43)], [], [(0, 1, 2)])
    skin = bpy.data.objects.new("Skin", me)
    bpy.context.scene.collection.objects.link(skin)
    skin.vertex_groups.new(name="a").add([0, 1, 2], 0.6, 'REPLACE')
    skin.modifiers.new("Armature", 'ARMATURE').object = ob
    prop = bpy.data.objects.new("Prop", None)
    bpy.context.scene.collection.objects.link(prop)
    prop.parent, prop.parent_type, prop.parent_bone = ob, 'BONE', "c"
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    select_bones(["a", "b", "c"])
    kit.tool().activate(bpy.context, kit.tool().MAKE_ID)
    return ob


def assets():
    return sorted(o.name for o in bpy.data.objects if o.asset_data)


def fail(*_a, **_k):
    raise OSError(errno.ENOSPC, "No space left on device")


class broken:
    """one function of a module replaced by another for a while"""

    def __init__(self, module, name, fn=fail):
        self.module, self.name, self.fn = module, name, fn

    def __enter__(self):
        self.real = getattr(self.module, self.name)
        setattr(self.module, self.name, self.fn)

    def __exit__(self, *_a):
        setattr(self.module, self.name, self.real)


def refused_save():
    """presses Save Armature Asset -> True when it said no"""
    try:
        return 'CANCELLED' in bpy.ops.bfa_rig.asset_mark()
    except RuntimeError:          # a warning report raises in a script
        return True


# --------------------------------------------------------------------------------------------- Save Armature Asset
@section
def save_changes_only_what_it_says():
    rigged(extra=())
    was = everything()
    details()
    save()
    now = everything()
    allowed = {"object Own.asset", "object Own.props", "object Own.dprops"}
    check("whole armature: only the asset mark, its data and record are new", set(changed(was, now)) <= allowed,
          changed=changed(was, now))
    check("whole armature: nothing renamed", assets() == ["Own"] and bpy.data.armatures.get("Own") is not None)


@section
def save_selected_bones():
    rigged()
    was = everything()
    select_bones(["a", "b", "c"])
    details()
    save("Limb")
    now = everything()
    new = set(now) - set(was)
    check("selected bones: one new object, the asset", new == {"object Limb"},
          new=sorted(new))
    diff = changed({k: was[k] for k in was if k.startswith("object ")},
                   {k: now[k] for k in was if k.startswith("object ")})
    check("selected bones: the source only gets the record", set(diff) <= {"object Own.dprops"}, diff=diff)
    check("selected bones: no action is made", now["actions"] == was["actions"])
    check("selected bones: the asset holds those bones",
          sorted(bpy.data.objects["Limb"].data.bones.keys()) == ["a", "b", "c"])
    first = everything()
    select_bones(["a", "b", "c"])
    bpy.ops.bfa_rig.asset_edit()
    save("Limb")
    check("saved twice: one asset of that name", assets() == ["Limb"], assets=assets())
    check("saved twice: the source is as after the first save",
          first["object Own"]["bones"] == everything()["object Own"]["bones"])


@section
def copy_in_use_is_kept():
    rigged()
    details()
    save("Limb")
    old = bpy.data.objects["Limb"]
    me = bpy.data.objects["Skin"].copy()
    me.name = "Skin of the asset"
    bpy.context.scene.collection.objects.link(me)
    me.modifiers["Armature"].object = old
    select_bones(["a", "b", "c"])
    bpy.ops.bfa_rig.asset_edit()
    save("Limb")
    check("a copy a mesh uses is not removed", old.name == "Limb" and me.modifiers["Armature"].object == old,
          assets=assets())
    bpy.data.objects.remove(me)
    fresh_copy = [n for n in assets() if n != "Limb"]
    check("the new asset is beside it", len(fresh_copy) == 1, assets=assets())
    # changed by hand: kept
    rigged()
    details()
    save("Limb")
    old = bpy.data.objects["Limb"]
    old.pose.bones["b"].constraints.new('LIMIT_ROTATION')
    select_bones(["a", "b", "c"])
    bpy.ops.bfa_rig.asset_edit()
    save("Limb")
    check("a copy changed by hand is not removed", "Limb" in assets() and len(assets()) == 2, assets=assets())


@section
def failed_save_leaves_the_file():
    for extra, name in (((), "Own"), (OTHER, "Limb")):          # a new name typed: no name may stay half changed
        what = "whole" if not extra else "selected"
        for where, module, fn in (("the picture", P.T, "write_png"), ("the preview", P.C, "activate"),
                                  ("the record", states, "note_saved")):
            if where == "the record" and extra:
                continue          # the record of the source is written after the copy is done, see below
            rigged(extra)
            details()
            P.PE["c"]["name"] = name + " new"
            was = everything()
            with broken(module, fn):
                no = refused_save()
            now = everything()
            check("%s: a failure at %s is refused and changes nothing" % (what, where), no and was == now,
                  no=no, changed=changed(was, now))
    # a failure while the bones are copied, with a saved asset of the same bones: that one stays
    rigged()
    details()
    save("Limb")
    select_bones(["a", "b", "c"])
    bpy.ops.bfa_rig.asset_edit()
    was = everything()
    from bfa_rigging import refit
    for where, module, fn in (("the copy", refit, "extract_armature"), ("the picture", P.T, "write_png")):
        with broken(module, fn):
            no = refused_save()
        now = everything()
        check("saving again: a failure at %s keeps the saved asset" % where, no and was == now and assets() == ["Limb"],
              no=no, changed=changed(was, now))


@section
def the_armature_keeps_its_name():
    for typed, taken in (("Typed", None), ("Skin", "Skin.001")):          # an object of this file is called Skin
        rigged(extra=())
        was = everything()
        details()
        save(typed)
        now = everything()
        ob = bpy.data.objects.get("Own")
        check("name typed %r: armature object and data keep theirs" % typed,
              set(changed(was, now)) <= {"object Own.asset", "object Own.props", "object Own.dprops"},
              changed=changed(was, now))
        check("the asset has the typed name, numbered when taken", P.asset_name(ob) == (taken or typed)
              and states.entries(ob)[0]["name"] == (taken or typed), got=P.asset_name(ob))
        ok, path = to_library(os.path.join(kit.TMP, "typed"))
        with bpy.data.libraries.load(path) as (src, _dst):
            held = list(src.objects)
        check("the library file has it, the armature its own name back", ok and (taken or typed) in held
              and changed(now, everything()) == [], held=held, changed=changed(now, everything()))
        with broken(P, "_write_blend"):
            ok, _msg = to_library(os.path.join(kit.TMP, "typed"), overwrite=True)
        check("also when the write fails", not ok and changed(now, everything()) == [])
    ob.name = "Renamed later"
    check("renamed in the Outliner since: that is the asset's name", P.asset_name(ob) == "Renamed later")


@section
def what_the_artist_gave_an_asset():
    uid = "12345678-1234-1234-1234-123456789abc"

    def give(ob):
        meta = ob.asset_data
        meta.author, meta.description, meta.catalog_id = "Me", "My words", uid
        meta.tags.new("mine")

    def kept(ob):
        meta = ob.asset_data
        return (meta.author, meta.description, meta.catalog_id, "mine" in {t.name for t in meta.tags})

    rigged(extra=())
    ob = bpy.context.edit_object
    ob.asset_mark()
    give(ob)
    details()
    save()
    check("an armature that was an asset already keeps author, text, catalog and tags",
          kept(ob) == ("Me", "My words", uid, True), got=kept(ob))
    rigged()
    details()
    save("Limb")
    ob = bpy.data.objects["Limb"]
    give(ob)
    shelf = bpy.data.collections.new("Shelf")
    bpy.context.scene.collection.children.link(shelf)
    shelf.objects.link(ob)
    bpy.context.scene.collection.objects.unlink(ob)
    select_bones(["a", "b", "c"])
    bpy.ops.bfa_rig.asset_edit()
    save("Limb")
    ob = bpy.data.objects["Limb"]
    check("saved again from selected bones: the new copy has them", kept(ob) == ("Me", "My words", uid, True),
          got=kept(ob))
    check("and is in the same collection", [c.name for c in ob.users_collection] == ["Shelf"])


@section
def undo_and_redo():
    rigged(extra=())
    was = everything()
    bpy.ops.ed.undo_push(message="before")
    details()
    save()          # under the armature's own name: a rename would bring a whole-file undo of its own
    kit.step()
    check("Ctrl Z after Save: no asset any more, as before", assets() == [] and not C.has(bpy.data.objects["Own"]),
          assets=assets())
    check("Ctrl Z after Save: the record is gone too", states.KEY not in bpy.data.objects["Own"].data)
    kit.step(redo=True)
    check("redo: the asset is back with its record",
          assets() == ["Own"] and states.KEY in bpy.data.objects["Own"].data, assets=assets())
    check("nothing else moved", was["object Own"]["bones"] == everything()["object Own"]["bones"])


# --------------------------------------------------------------------------------------------- Edit Armature Asset
@section
def edit_never_takes_a_namesake():
    rigged(extra=())
    ob = bpy.context.edit_object
    ob.name = "Arm"
    details()
    save()
    mine = everything()
    bpy.ops.object.mode_set(mode='OBJECT')
    was = shot()
    shipped = kit.PARTS.replace("\\", "/") + "/Object/Arm"
    r = bpy.ops.bfa_rig.asset_edit(asset_library_type='ALL', relative_asset_identifier=shipped)
    check("library All: the shipped Arm opens, read-only, not the artist's own",
          P.active() and P.PE["readonly"] and P.PE["rig"] == "", ret=list(r), rig=P.PE.get("rig"))
    bpy.ops.bfa_rig.asset_cancel()
    check("closing it leaves the scene", differ(was, shot()) == [], diff=differ(was, shot()))
    check("the artist's own Arm is as it was", mine == everything(), changed=changed(mine, everything()))
    bpy.ops.bfa_rig.asset_edit(asset_library_type='LOCAL', relative_asset_identifier="Arm")
    check("library Current File: the artist's own Arm opens", P.active() and P.PE["rig"] == ob.name,
          rig=P.PE.get("rig"))


@section
def cancel_at_every_point():
    rigged(extra=())
    was = everything()
    details()
    bpy.ops.bfa_rig.asset_cancel()
    check("Start then Cancel", was == everything(), changed=changed(was, everything()))
    details()
    P.add_socket("a", "tail")
    P.rename_joint(1, "Elbow")
    P.set_plug(1)
    P.move_joint(0, 1)
    P.remove_joint(2)
    wm = bpy.context.window_manager
    wm.bfa_rig_pe_name = "Other name"
    wm.bfa_rig_pe_kind = 'arm'
    bpy.ops.bfa_rig.asset_cancel()
    check("edited then Cancel", was == everything(), changed=changed(was, everything()))


@section
def library_copies_go_again():
    bpy.context.window_manager.bfa_rig_library_folder = LIB + "_edit"
    rigged(extra=())
    details()
    save("Shared")
    ok, path = P.save_to_library(bpy.context)
    check("saved to the library", ok, msg=path)
    saved_asset("Other")          # another file: its own armature asset is the active object
    was, what = shot(), everything()
    ident = path.replace("\\", "/") + "/Object/Shared"
    bpy.ops.bfa_rig.asset_edit(asset_library_type='ALL', relative_asset_identifier=ident)
    check("Edit Asset of a library file brings a copy", P.active() and P.PE["rig"] == "Shared", rig=P.PE.get("rig"))
    bpy.ops.bfa_rig.asset_cancel()
    check("Cancel takes the copy out and gives back mode and selection",
          what == everything() and differ(was, shot()) == [], changed=changed(what, everything()),
          diff=differ(was, shot()))
    bpy.ops.bfa_rig.asset_edit(asset_library_type='ALL', relative_asset_identifier=kit.PARTS + "/Object/Arm")
    r = bpy.ops.bfa_rig.asset_duplicate()
    check("Duplicate to Edit makes an armature", P.active() and not P.PE["readonly"], ret=list(r))
    bpy.ops.bfa_rig.asset_cancel()
    check("Cancel takes the duplicate out", sorted(o.name for o in bpy.data.objects) == sorted(was["all objects"]),
          objects=[o.name for o in bpy.data.objects])
    # edit, change, save, save to the library again
    bpy.ops.bfa_rig.asset_edit(asset_library_type='ALL', relative_asset_identifier=ident)
    P.PE["c"]["label"] = "Changed"
    bpy.ops.bfa_rig.asset_mark()
    ok, again = P.save_to_library(bpy.context, overwrite=True) if P.active() else (False, "no details")
    if not ok:
        bpy.context.view_layer.objects.active = bpy.data.objects["Shared"]
        ok, again = P.save_to_library(bpy.context, overwrite=True)
    drop._defs.clear()
    d = drop.read_definition_from_file(path, "Shared")
    check("saved again into the same file", ok and again == path and d["contract"]["label"] == "Changed",
          msg=again, label=d["contract"]["label"])


# --------------------------------------------------------------------------------------------- Save to Library
def saved_asset(name="Limb"):
    rigged(extra=())
    bpy.context.edit_object.name = name
    details()
    save()
    bpy.ops.object.mode_set(mode='OBJECT')
    ob = bpy.data.objects[assets()[0]]
    bpy.context.view_layer.objects.active = ob
    return ob


def digest(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def to_library(folder, overwrite=False):
    bpy.context.window_manager.bfa_rig_library_folder = folder
    return P.save_to_library(bpy.context, overwrite=overwrite)


@section
def library_folder_faults():
    saved_asset()
    was = everything()
    ok, msg = to_library("")
    check("no folder set: said", not ok and "No asset library folder" in msg, msg=msg)
    plain_file = os.path.join(kit.TMP, "a_file")
    open(plain_file, "w").close()
    ok, msg = to_library(os.path.join(plain_file, "library"))
    check("a folder that cannot be made: said", not ok and "Could not write" in msg, msg=msg)
    drive = next((d for d in "QXVWY" if not os.path.exists(d + ":\\")), None)
    if drive:
        ok, msg = to_library(drive + ":\\assets")
        check("a removed drive: said", not ok and "Could not write" in msg, msg=msg)
    folder = os.path.join(kit.TMP, "new", "library")
    ok, path = to_library(folder)
    check("a missing folder is made", ok and os.listdir(folder) == ["limb.blend"], msg=path)
    check("saving a file changes nothing in the scene", was == everything())
    bpy.ops.wm.read_factory_settings(use_empty=True)          # a .blend that was never saved
    ok, msg = to_library("//library")
    check("beside an unsaved .blend: said, not the program's folder", not ok and "No asset library" in msg, msg=msg)


def in_file(path, name):
    """the bones an asset file holds"""
    before = set(bpy.data.user_map())
    with bpy.data.libraries.load(path) as (_src, dst):
        dst.objects = [name]
    out = {b.name: [round(x, 4) for x in b.tail_local] for b in dst.objects[0].data.bones}
    bpy.data.batch_remove(set(bpy.data.user_map()) - before)
    return out


@section
def unsaved_changes_are_not_published():
    ob = saved_asset()
    folder = os.path.join(kit.TMP, "unsaved")
    ok, path = to_library(folder)
    old = digest(path)
    bpy.ops.object.mode_set(mode='EDIT')
    kit.tool().activate(bpy.context, kit.tool().MAKE_ID)
    ob.data.edit_bones["c"].tail.z += 0.25
    ok, msg = to_library(folder, overwrite=True)
    check("a bone moved since Save Asset: said, the file stays", not ok and "unsaved changes" in msg
          and digest(path) == old, msg=msg)
    select_bones(["a", "b", "c"])
    bpy.ops.bfa_rig.asset_edit()
    save()
    ok, msg = to_library(folder, overwrite=True)
    want = [round(x, 4) for x in ob.data.edit_bones["c"].tail]
    check("saved: the file holds the bones as they are in Edit Mode", ok and in_file(path, "Limb")["c"] == want,
          msg=msg, got=in_file(path, "Limb")["c"], want=want)
    ob.data.edit_bones["b"].use_deform = False          # Edit Mode holds it, and it is no "unsaved change"
    ok, msg = to_library(folder, overwrite=True)
    with bpy.data.libraries.load(path) as (_src, dst):
        dst.objects = ["Limb"]
    check("what only Edit Mode holds is written too", ok and not dst.objects[0].data.bones["b"].use_deform, msg=msg)
    # selected bones: the saved copy goes to the library from the armature it was made from
    rigged()
    details()
    save("Part")
    select_bones(["a"])
    check("its bones selected: Save to Library is offered", bpy.ops.bfa_rig.asset_save_library.poll())
    ok, path = to_library(folder)
    check("it writes the saved copy", ok and sorted(in_file(path, "Part")) == ["a", "b", "c"], msg=path)
    select_bones(["other"])
    check("bones of none selected: not offered", not bpy.ops.bfa_rig.asset_save_library.poll())
    select_bones(["a"])
    bpy.context.edit_object.data.edit_bones["c"].tail.z += 0.25
    ok, msg = to_library(folder, overwrite=True)
    check("a bone of it moved: said", not ok and "unsaved changes" in msg, msg=msg)


@section
def linked_armatures():
    saved_asset("Shared")
    ok, path = to_library(os.path.join(kit.TMP, "linked"))
    fresh()
    with bpy.data.libraries.load(path, link=True) as (_src, dst):
        dst.objects = ["Shared"]
    ob = dst.objects[0]
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ops = bpy.ops.bfa_rig
    check("a linked armature: no Edit Asset, no Save to Library", not ops.asset_edit.poll()
          and not ops.asset_save_library.poll())
    own_copy = ob.override_create(remap_local_usages=True)
    bpy.context.view_layer.objects.active = own_copy
    check("a library override: no Edit Asset", not ops.asset_edit.poll())


@section
def nothing_stays_from_a_look_into_a_file():
    ob = saved_asset("Shaped")
    shape = bpy.data.objects.new("Shape", bpy.data.meshes.new("Shape"))
    shape.data.materials.append(bpy.data.materials.new("Shape"))
    ob.pose.bones["b"].custom_shape = shape
    ob.pose.bones["b"].constraints.new('COPY_LOCATION').target = bpy.data.objects["Prop"]
    ob.animation_data_create().action = bpy.data.actions.new("Wave")
    ok, path = to_library(os.path.join(kit.TMP, "shapes"))
    saved_asset("Other")
    was = sorted(repr(i) for i in bpy.data.user_map())
    drop._defs.clear()
    drop.read_definition_from_file(path, "Shaped")
    check("reading an asset for a drop", was == sorted(repr(i) for i in bpy.data.user_map()))
    bpy.ops.bfa_rig.asset_edit(asset_library_type='ALL', relative_asset_identifier=path.replace("\\", "/")
                              + "/Object/Shaped")
    check("Edit Asset brings the shapes", "Shape" in bpy.data.objects)
    bpy.ops.bfa_rig.asset_cancel()
    left = set(repr(i) for i in bpy.data.user_map()) - set(was)
    check("Cancel takes everything out that came", not left, left=sorted(left))
    ok, _msg = to_library(os.path.join(kit.TMP, "shapes_2"))
    P.library_file_problem(path, "Shaped")
    left = set(repr(i) for i in bpy.data.user_map()) - set(was)
    check("the look before a file is replaced", ok and not left, left=sorted(left))


@section
def the_library_tile_beside_its_source():
    """the asset is in this file and in the library: the library's one is dropped, built and edited all the same"""
    from asset_kit import place
    saved_asset("Twice")
    ok, path = to_library(os.path.join(kit.TMP, "twice"))
    own("Rig")
    kit.tool().activate(bpy.context)
    drop._defs.clear()
    d = drop.read_definition_from_file(path, "Twice")
    check("it is known by its name in the file", ok and d["asset"] == "Twice", got=d["asset"])
    place(d, 0.45, 1.43)
    try:
        r = bpy.ops.bfa_rig.build_apply(parents='KEEP')
    except RuntimeError as ex:
        r = str(ex)
    built = len(bpy.data.objects["Rig"].data.edit_bones)
    check("it builds", r == {'FINISHED'} and built >= 6, ret=r, bones=built)


@section
def failed_write_keeps_the_old_file():
    saved_asset()
    folder = os.path.join(kit.TMP, "faults")
    ok, path = to_library(folder)
    check("first save", ok, msg=path)
    old = digest(path)

    def half(temp, ids):
        with open(temp, "wb") as fh:
            fh.write(b"BLENDER-half")
        fail()

    def garbage(temp, ids):
        with open(temp, "wb") as fh:
            fh.write(b"not a blend file")

    def error(temp, ids):
        raise RuntimeError("Error: Cannot open file for writing\nmore")

    def denied(*_a):
        raise PermissionError(errno.EACCES, "Access is denied")

    def another(temp, ids):          # a sound file, but not of this asset
        WRITE(temp, {bpy.data.objects.new("Another", None)})

    for what, module, name, fn in (("disk full half way", P, "_write_blend", half),
                                   ("a file without the asset was written", P, "_write_blend", another),
                                   ("the writer refuses", P, "_write_blend", error),
                                   ("a broken file was written", P, "_write_blend", garbage),
                                   ("it cannot be put in place", P.os, "replace", denied)):
        with broken(module, name, fn):
            ok, msg = to_library(folder, overwrite=True)
        check("%s: said, old file as it was, nothing left over" % what,
              not ok and "Could not write" in msg and digest(path) == old and os.listdir(folder) == ["limb.blend"],
              msg=msg, files=os.listdir(folder))
    os.chmod(path, 0o444)
    ok, msg = to_library(folder, overwrite=True)
    os.chmod(path, 0o666)
    check("a read-only file: said and kept", not ok and digest(path) == old and os.listdir(folder) == ["limb.blend"],
          msg=msg, files=os.listdir(folder))
    ok, msg = to_library(folder)
    check("an existing file is not replaced unasked", not ok and "already exists" in msg and digest(path) == old,
          msg=msg)
    ok, msg = to_library(folder, overwrite=True)
    check("asked: replaced", ok, msg=msg)


@section
def files_that_are_not_this_asset():
    folder = os.path.join(kit.TMP, "foreign")
    os.makedirs(folder)
    path = os.path.join(folder, "limb.blend")

    def refused(what, word):
        old = digest(path)
        for overwrite in (False, True):
            ok, msg = to_library(folder, overwrite=overwrite)
            check("%s is never written over (asked: %s)" % (what, overwrite),
                  not ok and word in msg and digest(path) == old and os.listdir(folder) == ["limb.blend"], msg=msg)
        os.remove(path)

    saved_asset()
    with open(path, "w") as fh:
        fh.write("my notes")
    refused("a file that is no .blend", "Blender file")
    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
    refused("a .blend of the artist's work with this asset in it", "not an armature asset")
    mesh = bpy.data.objects["Skin"]
    bpy.data.libraries.write(path, {mesh})
    refused("a library file of something else", "not an armature asset")
    ob = saved_asset()
    folder_of = bpy.data.collections.new("Folder")
    folder_of.objects.link(ob)
    beside = dict(material=bpy.data.materials.new("Mine"), action=bpy.data.actions.new("Mine"),
                  text=bpy.data.texts.new("Mine"), collection=folder_of,
                  nodes=bpy.data.node_groups.new("Mine", 'GeometryNodeTree'))
    for kind, item in beside.items():
        bpy.data.libraries.write(path, {ob, item}, fake_user=True)
        refused("the asset with a %s of the artist's beside it" % kind, "not an armature asset")
    bpy.data.collections.remove(folder_of)
    other = saved_asset("my.limb")
    first = P.library_path(folder, "my.limb")
    bpy.context.window_manager.bfa_rig_library_folder = folder
    ok, msg = P.save_to_library(bpy.context)
    check("saved", ok and msg == first, msg=msg)
    other.name = "My Limb"
    old = digest(first)
    ok, msg = to_library(folder, overwrite=True)
    check("another asset of a like name keeps its file", not ok and "holds the asset" in msg and digest(first) == old,
          msg=msg)
    os.remove(first)


@section
def the_open_file_is_never_replaced():
    ob = saved_asset()
    folder = os.path.join(kit.TMP, "inside")
    os.makedirs(folder)
    path = P.library_path(folder, ob.name)
    bpy.ops.wm.save_as_mainfile(filepath=path)
    old = digest(path)
    ok, msg = to_library(folder, overwrite=True)
    check("the .blend that is open is not replaced by its asset", not ok and "is open" in msg and digest(path) == old,
          msg=msg)
    os.makedirs(os.path.join(kit.TMP, "beside"), exist_ok=True)
    ok, msg = to_library(os.path.join(kit.TMP, "beside", "..", "inside"), overwrite=True)
    check("also through another way to write its folder", not ok and "is open" in msg and digest(path) == old, msg=msg)
    work = os.path.join(folder, "work.blend")
    bpy.ops.wm.save_as_mainfile(filepath=work)
    os.remove(path)
    ok, msg = to_library(folder)
    check("a .blend inside the library folder can save its asset beside itself", ok and os.path.isfile(path), msg=msg)


@section
def names():
    folder = os.path.join(kit.TMP, "names")
    wanted = ["My Arm v2.final", "Бедро", "腕", "Tail " + "long" * 20, "CON"]
    files = {}
    for name in wanted:
        ob = saved_asset(name)
        ok, msg = to_library(folder)
        got = ob.name
        drop._defs.clear()
        d = drop.read_definition_from_file(msg, got) if ok else None
        files[name] = os.path.basename(msg) if ok else msg
        check("name %r: saved, read back" % name[:30], ok and got == name and d["contract"]["name"] == name,
              msg=msg, got=got)
    check("every name has a file of its own", len(set(files.values())) == len(wanted), files=files)
    check("no temporary file stays", all(f.endswith(".blend") for f in os.listdir(folder)), files=os.listdir(folder))


@section
def two_assets_of_one_name():
    folder = os.path.join(kit.TMP, "same")
    saved_asset("Twin")
    ok, path = to_library(folder)
    old = digest(path)
    saved_asset("Twin")          # another file, another armature of that name
    ok, msg = to_library(folder)
    check("a second asset of the name: asked first", not ok and "already exists" in msg and digest(path) == old,
          msg=msg)


@section
def nothing_outside():
    check("no tile picture stays in the temporary folder",
          not os.path.exists(os.path.join(tempfile.gettempdir(), "bfa_rig_tile_%d.png" % os.getpid())))
    check("every write went below the test's folder", not OUTSIDE, paths=OUTSIDE)
    check("the add-on's folder and the working folder are as they were",
          (listing(ADDON), sorted(os.listdir(os.getcwd()))) == BEFORE)


kit.main("test_asset_save")
