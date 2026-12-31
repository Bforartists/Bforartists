# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Skin and pose. Guards: a Build binds the mesh with weights that sum to one; vertex groups that are not bones of the rig
and groups the artist locked are not written; shared and linked mesh data is left alone; the Armature modifier is added
once; Remove takes out what Build added; a failed bind leaves the mesh as it was; a dense mesh is bound through its
proxy; a built leg that is posed and built again comes out right; and built rigs (bones at rest and posed, every weight,
modifiers) are those of the prototype the add-on was cut from, except that the Armature modifier stands before a
Subdivision modifier.

    bforartists -b --factory-startup --python-exit-code 1 --python test_binding.py

The last comparison reads data/binding_expected.json, so it needs no prototype. The file is written from the prototype:
BFA_RIG_BASELINE=<folder that holds the prototype's bfa_rigging> BFA_RIG_TEST_RECORD=1.

BFA_RIG_BASELINE   compare with that add-on, run beside this one, in place of the data file
BFA_RIG_MESHES     a folder with more .blend bodies for that comparison, beside the test body
"""

import base64
import contextlib
import glob
import json
import math
import os
import subprocess
import sys
import time
import zlib

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import kit_test as T
from kit_test import check, section
import kit_tool as kit
from kit_tool import A, drop
import rebend_kit as R

EXPECTED = os.path.join(T.DATA, "binding_expected.json")
BASELINE = os.environ.get("BFA_RIG_BASELINE")
MESHES = os.environ.get("BFA_RIG_MESHES")
RECORD = os.environ.get("BFA_RIG_TEST_RECORD") == "1"
DUMP = os.environ.get("BFA_RIG_DUMP")          # set in the baseline's own run: write its rigs there, check nothing else


def module(name):
    return __import__("bfa_rigging." + name, fromlist=[name])


# --------------------------------------------------------------------------------------------- what a Build made
def pack(a, kind):
    return base64.b64encode(zlib.compress(np.asarray(a, kind).tobytes(), 9)).decode("ascii")


def unpack(s, kind):
    return np.frombuffer(zlib.decompress(base64.b64decode(s)), kind)


def set_ik(rig, v):
    for pb in rig.pose.bones:
        if "ik" in pb.keys():
            pb["ik"] = float(v)
    rig.update_tag()
    bpy.context.scene.frame_set(bpy.context.scene.frame_current)
    bpy.context.view_layer.update()


def described(rig):
    """bones at rest and posed with IK and with FK, every weight, modifiers and parents of the meshes"""
    out = dict(bones={"rest " + b.name: [round(x, 6) for row in b.matrix_local for x in row] for b in rig.data.bones},
               meshes={})
    for ik in (1.0, 0.0):
        set_ik(rig, ik)
        out["bones"].update({"pose%d %s" % (ik, pb.name): [round(x, 5) for row in pb.matrix for x in row]
                             for pb in rig.pose.bones})
    for o in bpy.context.scene.objects:
        if o.type != 'MESH':
            continue
        groups = {}
        for name, w in weights(o).items():
            groups[name] = [pack(list(w), np.int32), pack(list(w.values()), np.float32)]
        out["meshes"][o.name] = dict(groups=groups, parent=o.parent.name if o.parent else "",
                                     modifiers=["%s %s" % (m.type, getattr(m, "object", None) and m.object.name)
                                                for m in o.modifiers])
    return out


def build_on(path, kinds, paint=False):
    """the limbs `kinds` dropped on the body of a file and built at once -> described(), or None without a drop"""
    if path is None:
        kit.open_body3d()
    else:
        kit.open_file(path)          # read only: nothing is saved
    ms = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.visible_get()]
    if paint:
        body = kit.body()
        body.vertex_groups.new(name="mine").add(list(range(0, len(body.data.vertices), 3)), 0.37, 'REPLACE')
    if path is None:
        kit.new_armature()
        for kind in kinds:
            kit.add(kind, "L" if kind != "spine" else None)
    else:
        corners = np.array([tuple(o.matrix_world @ Vector(c)) for o in ms for c in o.bound_box])
        lo, hi = corners.min(0), corners.max(0)
        d, done = kit.definition(kinds[0]), False
        for fz in (0.75, 0.3, 0.55, 0.65, 0.4):
            for fx in (0.8, 0.62, 0.5, 0.7):
                if done:
                    break
                o = Vector((lo[0] + (hi[0] - lo[0]) * fx, lo[1] - 20.0, lo[2] + (hi[2] - lo[2]) * fz))
                st = kit.state(d, kinds[0], o, Vector((0, 1, 0)))
                if st["kind"] == "ok":
                    drop.prepare_build(bpy.context, st)
                    A.add_new(bpy.context, st, d)
                    done = True
        if not done:
            return None
    kit.build_all()
    rep = A.ADJ["last_report"]
    A.end_session(bpy.context)
    rig = bpy.data.objects[rep["armature"]]
    if bpy.context.object is not None and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    return described(rig)


def all_rigs():
    """arm, leg and spine alone and the three together, on the test body and on the extra bodies"""
    with bpy.data.libraries.load(kit.PARTS) as (src, _dst):
        names = list(src.objects)
    if "Arm" not in names:          # the prototype's assets are named "Part Arm"
        kit.PART.update({k: "Part " + v for k, v in dict(arm="Arm", leg="Leg", spine="Spine").items()})
    out = {}
    for path in [None] + (sorted(glob.glob(os.path.join(MESHES, "*.blend"))) if MESHES else []):
        tag = "body3d" if path is None else os.path.splitext(os.path.basename(path))[0]
        sets = [("arm", ("arm",), False), ("leg", ("leg",), False), ("spine", ("spine",), False)]
        if path is None:
            sets += [("three", ("spine", "arm", "leg"), False), ("painted", ("spine", "arm", "leg"), True)]
        for name, kinds, paint in sets:
            made = build_on(path, kinds, paint)
            if made is not None:
                out["%s %s" % (tag, name)] = made
    return out


def baseline_rigs():
    path = os.path.join(kit.TMP, "baseline.json")
    env = dict(os.environ, BFA_RIG_ADDON=BASELINE, BFA_RIG_DUMP=path)
    r = subprocess.run([bpy.app.binary_path, "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                        os.path.abspath(__file__), "--", "as_the_prototype"],
                       env=env, capture_output=True, text=True, errors="replace", timeout=900)
    if not check("the baseline builds", r.returncode == 0 and os.path.exists(path), code=r.returncode,
                 out=r.stdout[-900:]):
        return None
    with open(path) as f:
        return json.load(f)


def armature_first(modifiers):
    """the stack with the Armature modifier before a Subdivision modifier: the prototype appends it after"""
    out = list(modifiers)
    arm = next((i for i, m in enumerate(out) if m.startswith("ARMATURE ")), None)
    sub = next((i for i, m in enumerate(out) if m.startswith("SUBSURF ")), None)
    if arm is not None and sub is not None and arm > sub:
        out.insert(sub, out.pop(arm))
    return out


def compare(a, b, painted):
    """-> (differences, values compared) of two described() rigs; painted: the artist's group "mine" is left out"""
    out, n = [], 0
    for k in sorted(set(a["bones"]) | set(b["bones"])):
        x, y = a["bones"].get(k), b["bones"].get(k)
        n += 16
        if x is None or y is None or max(abs(p - q) for p, q in zip(x, y)) > 2e-4:
            out.append("bone " + k)
    for name in sorted(set(a["meshes"]) | set(b["meshes"])):
        x, y = a["meshes"][name], b["meshes"][name]
        for key in ("parent", "modifiers"):
            n += 1
            if (armature_first(x[key]) if key == "modifiers" else x[key]) != y[key]:
                out.append("%s %s: %s / %s" % (name, key, x[key], y[key]))
        for g in sorted(set(x["groups"]) | set(y["groups"])):
            if painted and g == "mine":
                continue
            u, v = ({} if d is None else dict(zip(unpack(d[0], np.int32).tolist(), unpack(d[1], np.float32).tolist()))
                    for d in (x["groups"].get(g), y["groups"].get(g)))
            n += len(set(u) | set(v))
            far = [i for i in set(u) | set(v) if i not in u or i not in v or abs(u[i] - v[i]) > 1e-3]
            if far:
                out.append("%s group %s: %d vertices" % (name, g, len(far)))
    return out, n


@section
def as_the_prototype():
    if DUMP:
        with open(DUMP, "w") as f:
            json.dump(all_rigs(), f)
        check("baseline written", True)
        return
    if BASELINE:
        a = baseline_rigs()
        if a is None:
            return
        if RECORD:
            with open(EXPECTED, "w", newline="\n") as f:
                json.dump({k: v for k, v in a.items() if k.startswith("body3d ")}, f, separators=(",", ":"))
    else:
        with open(EXPECTED) as f:
            a = json.load(f)
    b = json.loads(json.dumps(all_rigs()))
    check("rigs to compare", len(a) >= 5 and set(a) <= set(b), baseline=sorted(a), here=sorted(b))
    total = differ = 0
    for k in sorted(set(a) & set(b)):
        painted = k.endswith(" painted")
        out, n = compare(a[k], b[k], painted)
        total, differ = total + n, differ + len(out)
        check("%s: bones, weights and modifiers as the prototype's" % k, not out, compared=n, differences=out[:8])
        if painted:          # the one difference: the prototype scales the artist's own group when limbs share a Build
            mine = [m for m in a[k]["meshes"]
                    if a[k]["meshes"][m]["groups"].get("mine") != b[k]["meshes"][m]["groups"].get("mine")]
            check("painted: the artist's group differs from the prototype's, which scaled it", mine, meshes=mine)
    print("COMPARED %d values in %d rigs, %d differences" % (total, len(set(a) & set(b)), differ),
          file=sys.__stderr__)


# --------------------------------------------------------------------------------------------- helpers
def weights(obj):
    """{group name: {vertex: weight}}, exactly"""
    names = [g.name for g in obj.vertex_groups]
    out = {n: {} for n in names}
    for v in obj.data.vertices:
        for g in v.groups:
            out[names[g.group]][v.index] = g.weight
    return out


def sums_one(rig, body, off=0.001):
    own = {g.index for g in body.vertex_groups if g.name in rig.data.bones and rig.data.bones[g.name].use_deform}
    s = np.array([sum(g.weight for g in v.groups if g.group in own) for v in body.data.vertices])
    return 1 - off < s.min() and s.max() < 1 + off, (round(float(s.min()), 4), round(float(s.max()), 4))


def paint(body, name, value=0.37, step=3, lock=False):
    g = body.vertex_groups.new(name=name)
    g.add(list(range(0, len(body.data.vertices), step)), value, 'REPLACE')
    g.lock_weight = lock
    return g


def arms_of(body, rig=None):
    return [m for m in body.modifiers if m.type == 'ARMATURE' and (rig is None or m.object == rig)]


def object_mode():
    if bpy.context.object is not None and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')


def built(*kinds):
    """a new armature with the limbs built on the body that is open -> the rig, in Edit Mode"""
    kit.new_armature()
    bpy.context.edit_object.data.use_mirror_x = False
    for kind in kinds:
        kit.add(kind, "L" if kind != "spine" else None)
    kit.build_all()
    return bpy.context.edit_object or bpy.context.object


def add_to(rig, *kinds):
    R.to_edit(rig)
    for kind in kinds:
        kit.add(kind, "L" if kind != "spine" else None)
    return kit.build_all()


def flip(rig, variant):
    R.to_edit(rig)
    p = next(x for x in A.parts() if x["kind"] == "built" and x["variant"] == variant)
    A.select(p["uid"])
    bpy.ops.bfa_rig.build_flip_bend()
    return kit.build_all()


def removed(rig, name):
    R.to_edit(rig)
    module("mirror").remove_built(bpy.context, rig, [name])
    object_mode()


@contextlib.contextmanager
def failing(mod, attr, after=True):
    """mod.attr raises at its call; after: the real function has run by then"""
    real, raised = getattr(mod, attr), []

    def stand_in(*args, **kw):
        if after:
            real(*args, **kw)
        raised.append(True)
        raise ValueError("made to fail")

    setattr(mod, attr, stand_in)
    try:
        yield raised
    finally:
        setattr(mod, attr, real)


def fails(action):
    try:
        action()
    except Exception as ex:
        return module("restore").plain_error(ex)
    return None


# --------------------------------------------------------------------------------------------- the artist's mesh
@section
def skinned():
    body = kit.open_body3d()
    rig = built("spine", "arm", "leg")
    object_mode()
    check("bound: one Armature modifier of the rig", len(arms_of(body)) == 1 and arms_of(body)[0].object == rig)
    ok, span = sums_one(rig, body)
    check("every vertex: the deform weights sum to one", ok, lowest_and_highest=span)


@section
def foreign_groups():
    cases = (("one limb", ("arm",), ()), ("three limbs in one Build", ("spine", "arm", "leg"), ()),
             ("limbs added in later Builds", ("arm",), ("spine", "leg")))
    for tag, first, later in cases:
        for proxied in (False, True):
            tag_ = tag + (", proxy" if proxied else "")
            body = kit.open_body3d()
            paint(body, "mine")
            was = weights(body)["mine"]
            drop.FORCE_BIND = "proxy" if proxied else None
            try:
                rig = built(*first)
                if later:
                    add_to(rig, *later)
            finally:
                drop.FORCE_BIND = None
            object_mode()
            now = weights(body)["mine"]
            changed = [v for v in set(was) | set(now) if was.get(v) != now.get(v)]
            check("%s: the artist's own group keeps every weight bit for bit" % tag_, not changed and len(was) > 100,
                  changed=len(changed), of=len(was))
            ok, span = sums_one(rig, body)
            check("%s: deform weights sum to one" % tag_, ok, lowest_and_highest=span)


@section
def locked_groups():
    body = kit.open_body3d()
    paint(body, "mine", lock=True)
    rig = built("arm")
    object_mode()
    name = next(n for n in ("DEF-forearm.L", "DEF-hand.L") if n in body.vertex_groups)
    body.vertex_groups[name].lock_weight = True

    def of():
        w = weights(body)
        return w[name], w["mine"]

    was = of()
    steps = (("another limb added", lambda: add_to(rig, "spine", "leg")),
             ("its asset built again with a flipped bend", lambda: flip(rig, "arm")),
             ("another asset removed", lambda: removed(rig, "Leg.L")))
    for tag, step in steps:
        step()
        object_mode()
        now = of()
        check("locked: %s, the locked groups are as they were" % tag, now == was,
              changed=sum(now[0].get(v) != w for v, w in was[0].items()), of=len(was[0]))
        s = np.array([sum(g.weight for g in v.groups
                          if body.vertex_groups[g.group].name in rig.data.bones) for v in body.data.vertices])
        check("locked: %s, the weights still sum to one" % tag, 0.999 < s.min() and s.max() < 1.001,
              lowest_and_highest=(float(s.min()), float(s.max())))

    # pieces that follow a pile: a piece with a locked weight stays as it is
    body = kit.open_body3d()
    rig = built("arm")
    object_mode()
    bone = rig.data.bones["DEF-hand.L"]
    mid = rig.matrix_world @ ((bone.head_local + bone.tail_local) / 2)
    me = bpy.data.meshes.new("cuff")
    me.from_pydata([mid + Vector(c) for c in ((0, 0, 0), (0.02, 0, 0), (0, 0.02, 0))], [], [(0, 1, 2)])
    cuff = bpy.data.objects.new("cuff", me)
    bpy.context.scene.collection.objects.link(cuff)
    other = cuff.vertex_groups.new(name="DEF-forearm.L")
    other.add([0, 1, 2], 1.0, 'REPLACE')
    other.lock_weight = True
    bpy.context.view_layer.update()
    got = module("attach").follow_pieces(rig, ["DEF-hand.L"], [cuff])
    check("locked: a piece with a locked weight is not taken", got == (0, 0) and len(cuff.vertex_groups) == 1
          and not cuff.modifiers, got=got)
    other.lock_weight = False
    # a piece with an earlier limb's group is one the armature deforms: without the modifier the group would be the
    # artist's own, and the piece is left alone (loose_pieces_with_groups_in_the_way)
    cuff.modifiers.new("Armature", 'ARMATURE').object = rig
    got = module("attach").follow_pieces(rig, ["DEF-hand.L"], [cuff])
    check("unlocked: the same piece is taken", got == (1, 1), got=got)


def twin_of(body):
    other = body.copy()          # the same mesh data
    other.name = "Twin of the body"
    bpy.context.scene.collection.objects.link(other)
    other.location.x += 4.0
    bpy.context.view_layer.update()
    return other


def refused(tag, body, word):
    """a Build on a mesh that must not be written: the bones are built, the mesh is not touched and that is said"""
    was = weights(body)
    kit.new_armature()
    part = kit.add("leg", "L")[0]
    info = part["skin_info"]
    check(tag + ": the reason is given before the Build", word in (info.get("refused") or "")
          and word in (info.get("warning") or "") and not info["offered"] and not part["skin"], info=info)
    part["skin"] = True          # a script or an old setting: still not written
    said = kit.build_all()
    object_mode()
    rig = bpy.context.object
    check(tag + ": built", bool(A.asset_colls(rig)))
    check(tag + ": the report says why the mesh is not bound", word in said, said=said)
    check(tag + ": no group, weight, modifier or parent added",
          weights(body) == was and not arms_of(body) and body.parent is None, groups=body.vertex_groups.keys()[:6])


@section
def shared_mesh_data():
    body = kit.open_body3d()
    other = twin_of(body)
    refused("shared mesh data", body, "shared")
    check("shared mesh data: the other object is not touched either", not arms_of(other) and body.data.users == 2)
    # shared between the drop and the Build
    body = kit.open_body3d()
    kit.new_armature()
    kit.add("leg", "L")
    twin_of(body)
    said = kit.build_all()
    object_mode()
    check("data shared after the drop: not written and that is said",
          not body.vertex_groups and not arms_of(body) and "shared" in said, said=said)
    # shared only after the first Build
    body = kit.open_body3d()
    rig = built("leg")
    object_mode()
    other = twin_of(body)
    was = weights(body)
    said = flip(rig, "leg")
    object_mode()
    check("data shared later: built again, the mesh is not weighted again and that is said",
          weights(body) == was and "shared" in said, said=said)


def library():
    """the test body saved as a library -> its path"""
    kit.open_body3d()
    lib = os.path.join(kit.TMP, "lib.blend")
    kit.body().data.name = "LibMesh"
    kit.body().name = "LibBody"
    bpy.ops.wm.save_as_mainfile(filepath=lib, copy=True)
    return lib


@section
def linked_and_overridden():
    lib = library()
    body = kit.open_body3d()
    with bpy.data.libraries.load(lib, link=True) as (_src, dst):
        dst.meshes = ["LibMesh"]
    body.data = dst.meshes[0]
    bpy.context.view_layer.update()
    refused("linked mesh data", body, "library")
    kit.open_body3d()
    bpy.data.objects.remove(kit.body())
    with bpy.data.libraries.load(lib, link=True) as (_src, dst):
        dst.objects = ["LibBody"]
    linked = dst.objects[0]
    bpy.context.scene.collection.objects.link(linked)
    body = linked.override_create(remap_local_usages=True)
    bpy.context.view_layer.update()
    refused("library override", body, "library")


@section
def shape_keys_mirror_subdivision_hidden():
    body = kit.open_body3d()
    body.shape_key_add(name="Basis")
    key = body.shape_key_add(name="Wide")
    for d in key.data:
        d.co.x *= 1.1
    was = [tuple(d.co) for d in key.data]
    rig = built("arm")
    object_mode()
    ok, span = sums_one(rig, body)
    check("shape keys: bound, the keys untouched",
          ok and len(arms_of(body, rig)) == 1 and [tuple(d.co) for d in key.data] == was, sums=span)

    # a Mirror modifier: the finder asks for it to be applied first, so nothing is dropped and nothing is written
    body = kit.open_body3d()
    body.modifiers.new("Mirror", 'MIRROR')
    bpy.context.view_layer.update()
    kit.new_armature()
    snap = kit.shot()
    d = kit.definition("leg")
    lo, hi = kit.bounds()
    H = hi[2] - lo[2]
    st = kit.state(d, "leg", Vector((0.06 * H, lo[1] - 20.0, lo[2] + 0.30 * H)), Vector((0, 1, 0)), sockets=[])
    check("Mirror: the drop says to apply the modifier first, the mesh is untouched",
          st["kind"] != "ok" and "Mirror" in st.get("reason", "") and not kit.diff(snap, kit.shot()),
          kind=st["kind"], reason=st.get("reason"))

    body = kit.open_body3d()
    rig = built("leg")
    add_to(rig, "spine")
    object_mode()
    kinds = [m.type for m in body.modifiers]
    check("Subdivision: one Armature modifier, before it, after a second Build too",
          kinds == ['ARMATURE', 'SUBSURF'], modifiers=kinds)

    body = kit.open_body3d()
    z = [v.co.z for v in body.data.vertices]
    top = min(z) + 0.8 * (max(z) - min(z))
    for v in body.data.vertices:
        v.hide = v.co.z > top
    hidden = sum(v.hide for v in body.data.vertices)
    rig = built("spine", "arm")
    object_mode()
    ok, span = sums_one(rig, body)
    check("a hidden part: bound like the rest, and still hidden",
          ok and hidden > 50 and sum(v.hide for v in body.data.vertices) == hidden, sums=span, hidden=hidden)


@section
def remove_takes_what_build_added():
    body = kit.open_body3d()
    paint(body, "mine")
    was = weights(body)
    mods = [m.name for m in body.modifiers]
    rig = built("arm")
    removed(rig, "Arm.L")
    check("the only asset removed: groups, weights, modifiers and parent as before",
          weights(body) == was and [m.name for m in body.modifiers] == mods and body.parent is None,
          groups=body.vertex_groups.keys(), modifiers=[m.name for m in body.modifiers])

    body = kit.open_body3d()
    paint(body, "mine")
    was = weights(body)["mine"]
    rig = built("spine", "arm")
    removed(rig, "Arm.L")
    ok, span = sums_one(rig, body)
    check("one of two removed: painted group kept, its groups gone, the rest still sums to one",
          weights(body)["mine"] == was and ok and len(arms_of(body, rig)) == 1
          and not [g for g in body.vertex_groups.keys() if "arm" in g or "hand" in g], sums=span)


@section
def groups_an_armature_left():
    """the armature was deleted by hand and its vertex groups stayed: another limb is held by its own bones alone"""
    body = kit.open_body3d()
    rig = built("arm")
    object_mode()
    bpy.data.objects.remove(rig)
    rig = built("leg")
    object_mode()
    ok, span = sums_one(rig, body)
    check("groups of a deleted armature: the weights of a new limb sum to one", ok, lowest_and_highest=span)


@section
def a_failed_bind():
    build = module("build")
    cases = (("first Build, after the weights", "finalize_weights", None, True, False),
             ("first Build, in the bind", "bind_mesh", None, False, False),
             ("proxy bind", "bind_via_proxy", "proxy", True, False),
             ("second Build, after the weights", "finalize_weights", None, True, True),
             ("a flipped bend, after the new weights", "finalize_weights", None, True, "flip"))
    for tag, attr, force, after, mode in cases:
        body = kit.open_body3d()
        paint(body, "mine")
        paint(body, "other")
        body.vertex_groups.active_index = 0
        rig = built("arm") if mode else kit.new_armature()
        if mode == "flip":
            p = next(x for x in A.parts() if x["kind"] == "built")
            R.to_edit(rig)
            A.select(p["uid"])
            bpy.ops.bfa_rig.build_flip_bend()
        else:
            if mode:
                R.to_edit(rig)
            kit.add("leg", "L")
        drop.FORCE_BIND = force
        for p in A.pending_new():
            p["state"].pop("_prep", None)
            drop.prepare_build(bpy.context, p["state"])
        was, snap, active = weights(body), kit.shot(), body.vertex_groups.active_index
        with failing(build, attr, after) as raised:
            said = fails(kit.build_all)
        drop.FORCE_BIND = None
        check(tag + ": it failed with a message", bool(raised) and bool(said), said=said)
        check(tag + ": the mesh and the scene are as before",
              weights(body) == was and not kit.diff(snap, kit.shot()) and body.vertex_groups.active_index == active,
              differences=kit.diff(snap, kit.shot())[:6], active=body.vertex_groups.active_index)


# --------------------------------------------------------------------------------------------- two armatures, one mesh
def mesh_state(body):
    """everything a bind touches: groups with their locks and weights, modifiers, parent"""
    return dict(groups={g.name: g.lock_weight for g in body.vertex_groups}, weights=weights(body),
                modifiers=[(m.type, getattr(m, "object", None) and m.object.name) for m in body.modifiers],
                parent=body.parent.name if body.parent else None)


def same_state(tag, body, was):
    now = mesh_state(body)
    off = [k for k in was if was[k] != now[k]]
    check(tag, not off, differs=off, groups=(sorted(was["groups"]), sorted(now["groups"])),
          parent=(was["parent"], now["parent"]), modifiers=(was["modifiers"], now["modifiers"]))


def second_armature(kind="leg", skin=True):
    """a new armature with a limb, skinning switched on (off by default on a mesh that is bound) -> the rig"""
    kit.new_armature()
    bpy.context.edit_object.data.use_mirror_x = False
    part = kit.add(kind, "L")[0]
    part["skin"] = skin
    kit.build_all()
    rig = bpy.context.object
    object_mode()
    return rig


def posed(body, rig, bone, to):
    """the mesh's points with the control `bone` moved; the control is put back"""
    control = rig.pose.bones[bone]
    control.location = to
    bpy.context.view_layer.update()
    out = kit.points()[body.name]
    control.location = (0, 0, 0)
    bpy.context.view_layer.update()
    return out


def arm_posed(body, rig):
    return posed(body, rig, "ik_hand.L", (0.15, -0.2, 0.15))


def leg_posed(body, rig):
    return posed(body, rig, "ik_foot.L", (0.0, -0.25, 0.15))


def off_mm(a, b):
    return round(1000.0 * float(np.linalg.norm(a - b, axis=1).max()), 3)


@section
def two_armatures():
    for order in ("the second removed first", "the first removed first"):
        tag = "two armatures, " + order
        body = kit.open_body3d()
        untouched = mesh_state(body)
        first = built("arm")
        object_mode()
        alone = mesh_state(body)
        rest = kit.points()[body.name]
        arm_was = arm_posed(body, first)
        check(tag + ": the first arm moves the mesh", off_mm(rest, arm_was) > 50.0, mm=off_mm(rest, arm_was))
        second = second_armature()
        both = mesh_state(body)
        kept = [n for n, w in alone["weights"].items() if both["weights"].get(n) != w]
        check(tag + ": the second Build leaves the first rig's groups as they were", not kept, changed=kept)
        now = arm_posed(body, first)
        check(tag + ": the first arm poses as before the second Build", off_mm(arm_was, now) <= 0.1,
              mm=off_mm(arm_was, now))
        leg = leg_posed(body, second)
        hand = [v for v, w in both["weights"]["DEF-hand.L"].items() if w > 0.99]
        check(tag + ": the second rig poses its leg", off_mm(rest, leg) > 50.0, mm=off_mm(rest, leg))
        check(tag + ": and not the first rig's hand", hand and off_mm(rest[hand], leg[hand]) <= 0.1,
              mm=off_mm(rest[hand], leg[hand]) if hand else None)
        if order == "the second removed first":
            removed(second, "Leg.L")
            same_state(tag + ": Remove Rig of the second: as before its Build", body, alone)
            now = arm_posed(body, first)
            check(tag + ": the first arm still poses as before", off_mm(arm_was, now) <= 0.1, mm=off_mm(arm_was, now))
            removed(first, "Arm.L")
        else:
            removed(first, "Arm.L")
            now = mesh_state(body)
            lost = [n for n, w in both["weights"].items() if n not in alone["weights"] and now["weights"].get(n) != w]
            check(tag + ": Remove Rig of the first leaves the second's groups", not lost, lost=lost)
            check(tag + ": and takes the first's", not set(alone["weights"]) & set(now["weights"]),
                  left=sorted(set(alone["weights"]) & set(now["weights"])))
            check(tag + ": the second still poses its leg", off_mm(leg, leg_posed(body, second)) <= 0.1,
                  mm=off_mm(leg, leg_posed(body, second)))
            removed(second, "Leg.L")
        same_state(tag + ": both removed: the untouched mesh", body, untouched)


@section
def two_armatures_first_limb_not_skinned():
    """the second armature's first limb is left without skin (the default there), its next one is skinned: the bones of
    the first limb must not have the names of the other armature's groups"""
    body = kit.open_body3d()
    first = built("arm")
    object_mode()
    alone = mesh_state(body)
    arm_was = arm_posed(body, first)
    second = second_armature("arm", skin=False)
    same_state("an arm without skin: the mesh is as it was", body, alone)
    R.to_edit(second)
    kit.add("leg", "L")[0]["skin"] = True
    kit.build_all()
    object_mode()
    now = weights(body)
    kept = [n for n, w in alone["weights"].items() if now.get(n) != w]
    check("then a skinned leg: the first rig's groups are as they were", not kept, changed=kept)
    check("then a skinned leg: the first arm poses as before", off_mm(arm_was, arm_posed(body, first)) <= 0.1,
          mm=off_mm(arm_was, arm_posed(body, first)))


@section
def parent_the_artist_chose():
    """the artist parented the mesh to the first armature by hand: that is the parent to come back to, although the
    first armature's assets are removed first"""
    body = kit.open_body3d()
    first = second_armature("arm", skin=False)
    body.parent = first
    second = second_armature()
    removed(first, "Arm.L")
    removed(second, "Leg.L")
    check("a parent set by hand comes back", body.parent == first, parent=body.parent and body.parent.name)


@section
def artists_hold_group():
    for locked in (False, True):
        tag = "the artist's own DEF-hold, %s" % ("locked" if locked else "not locked")
        body = kit.open_body3d()
        paint(body, "DEF-hold", lock=locked)
        untouched = mesh_state(body)
        rig = built("arm")
        object_mode()

        def kept(step):
            now = mesh_state(body)
            check("%s: %s, the group is as it was" % (tag, step),
                  now["weights"].get("DEF-hold") == untouched["weights"]["DEF-hold"]
                  and now["groups"].get("DEF-hold") == locked, groups=sorted(now["groups"]))

        kept("built")
        ok, span = sums_one(rig, body)
        check(tag + ": the deform weights sum to one", ok, lowest_and_highest=span)
        add_to(rig, "leg")
        object_mode()
        kept("another limb added")
        removed(rig, "Leg.L")
        kept("that limb removed")
        removed(rig, "Arm.L")
        same_state(tag + ": Remove Rig: the untouched mesh", body, untouched)

        # an artist's own group of that name and two armatures
        body = kit.open_body3d()
        paint(body, "DEF-hold", lock=locked)
        untouched = mesh_state(body)
        first = built("arm")
        object_mode()
        second = second_armature()
        check(tag + ": two armatures, the group is as it was",
              weights(body).get("DEF-hold") == untouched["weights"]["DEF-hold"])
        removed(second, "Leg.L")
        removed(first, "Arm.L")
        same_state(tag + ": two armatures, both removed: the untouched mesh", body, untouched)


@section
def one_drop_on_two_meshes():
    """an arm that is two objects: one hold bone holds both, so its name must be free on the second one too"""
    body = kit.open_body3d()
    body.modifiers.clear()
    other = body.copy()
    other.data, other.name = body.data.copy(), "outer arm"
    bpy.context.scene.collection.objects.link(other)
    for o, outer in ((body, False), (other, True)):
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if (f.calc_center_median().x > 0.55) != outer],
                         context='FACES')
        bm.to_mesh(o.data)
        bm.free()
    bpy.context.view_layer.update()
    paint(other, "DEF-hold")
    was = weights(other)["DEF-hold"]
    kit.new_armature()
    part = kit.add("arm", "L")[0]
    part["skin"] = True
    kit.build_all()
    rig = bpy.context.object
    object_mode()
    check("two meshes: both are skinned", len(A.ADJ.get("last_report", {}).get("bind_extra") or ()) == 2
          and arms_of(body, rig) and arms_of(other, rig))
    check("two meshes: the artist's DEF-hold on the second one is as it was", weights(other).get("DEF-hold") == was,
          groups=other.vertex_groups.keys())


# ---------------------------------------------------------------------------- an armature with bones, a mesh new to it
def onto(mesh, fn):
    """runs fn with the drops of kit_tool aimed at `mesh` instead of the largest mesh of the file"""
    largest = kit.body
    kit.body = lambda: mesh
    try:
        return fn()
    finally:
        kit.body = largest


def second_body(body):
    """the same figure a second time, data of its own, out of reach of the first"""
    other = body.copy()
    other.data, other.name = body.data.copy(), "Body 2"
    bpy.context.scene.collection.objects.link(other)
    other.location.x += 4.0
    bpy.context.view_layer.update()
    return other


def edit(rig):
    """Edit Mode on this armature, whichever was built last"""
    object_mode()
    for o in bpy.context.view_layer.objects:
        o.select_set(o == rig)
    bpy.context.view_layer.objects.active = rig
    R.to_edit(rig)


def not_bound(tag, rig, mesh, group, kind="leg", side="L"):
    """a limb dropped on `mesh` into `rig`, binding asked for: the option says no before the Build, the Build says why,
    and nothing of the mesh is touched"""
    was = mesh_state(mesh)
    edit(rig)
    part = onto(mesh, lambda: kit.add(kind, side)[0])
    info = part.get("skin_info") or {}
    check(tag + ": said before the Build", not info.get("offered") and not part["skin"]
          and group in (info.get("warning") or "") and group in (info.get("refused") or ""), info=info)
    part["skin"] = True          # a script or an old setting: still not written
    said = kit.build_all()
    object_mode()
    check(tag + ": the report names the group", "Not bound" in said and group in said, said=said)
    same_state(tag + ": the mesh is as it was", mesh, was)


@section
def another_armatures_mesh():
    body = kit.open_body3d()
    other = second_body(body)
    first = built("arm")
    object_mode()
    onto(other, lambda: built("arm"))
    second = bpy.context.object
    object_mode()
    was, arm_was = mesh_state(other), arm_posed(other, second)
    not_bound("two bodies", first, other, "DEF-")
    now = arm_posed(other, second)
    check("two bodies: the second arm poses as before", off_mm(arm_was, now) <= 0.1, mm=off_mm(arm_was, now))
    removed(first, "Leg.L")
    removed(first, "Arm.L")
    same_state("two bodies: Remove Rig of the first leaves the other body alone", other, was)


@section
def the_artists_groups_on_a_new_mesh():
    body = kit.open_body3d()
    other = second_body(body)
    paint(other, "DEF-hold")
    paint(other, "DEF-hand.L", step=5)
    untouched = mesh_state(other)
    first = built("arm")
    object_mode()
    not_bound("the artist's groups", first, other, "DEF-h")
    removed(first, "Leg.L")
    removed(first, "Arm.L")
    same_state("the artist's groups: Remove Rig leaves them", other, untouched)
    # without such groups the same armature binds a second body as before
    body = kit.open_body3d()
    other = second_body(body)
    first = built("arm")
    edit(first)
    onto(other, lambda: kit.add("leg", "L")[0]).update(skin=True)
    said = kit.build_all()
    object_mode()
    check("a clean second body is still bound", arms_of(other, first) and "Not bound" not in said
          and "DEF-foot.L" in other.vertex_groups, said=said)


@section
def built_without_skin_then_skinned():
    """one mesh: the second armature's arm was built without binding, so its bones have the names the first one's arm
    then gets as groups"""
    body = kit.open_body3d()
    second = second_armature("arm", skin=False)
    first = second_armature("arm")
    was, arm_was = mesh_state(body), arm_posed(body, first)
    not_bound("first without skin", second, body, "DEF-")
    now = arm_posed(body, first)
    check("first without skin: the other arm poses as before", off_mm(arm_was, now) <= 0.1, mm=off_mm(arm_was, now))


@section
def shared_names_on_a_bound_mesh():
    """as above, but the armature with the unbound arm holds the mesh already, through a leg"""
    body = kit.open_body3d()
    second = second_armature("leg")
    add_to(second, "arm")          # bound: its groups are its own
    object_mode()
    removed(second, "Arm.L")
    edit(second)
    kit.add("arm", "L")[0]["skin"] = False
    kit.build_all()
    object_mode()
    first = second_armature("arm")
    was = mesh_state(body)
    not_bound("shared names", second, body, "DEF-", "arm", "R")
    said = (edit(second), flip(second, "leg"))[1]
    object_mode()
    check("shared names: built again, the mesh is not weighted again and that is said",
          weights(body) == was["weights"] and "DEF-" in said and "not weighted" in said, said=said)


@section
def the_kits_own_groups_are_not_in_the_way():
    """the artist took the Armature modifier off: the groups are still the ones this armature made"""
    body = kit.open_body3d()
    rig = built("arm")
    object_mode()
    body.modifiers.remove(arms_of(body, rig)[0])
    edit(rig)
    part = kit.add("leg", "L")[0]
    part["skin"] = True
    said = kit.build_all()
    object_mode()
    check("modifier taken off: the next limb is bound", arms_of(body, rig) and "Not bound" not in said, said=said)


@section
def loose_pieces_with_groups_in_the_way():
    body = kit.open_body3d()
    rig = built("arm")
    object_mode()
    hand = rig.data.bones["DEF-hand.L"]
    at = rig.matrix_world @ ((hand.head_local + hand.tail_local) / 2)
    me = bpy.data.meshes.new("cuff")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=0.02, matrix=Matrix.Translation(at))
    bm.to_mesh(me)
    bm.free()
    cuff = bpy.data.objects.new("cuff", me)
    bpy.context.scene.collection.objects.link(cuff)
    paint(cuff, "DEF-hand.L")
    was = mesh_state(cuff)
    got = module("attach").follow_pieces(rig, ["DEF-hand.L"], [cuff])
    check("a piece with a group of the artist's: not taken", got == (0, 0), got=got)
    same_state("a piece with a group of the artist's: as it was", cuff, was)


@section
def two_meshes_with_the_artists_groups():
    """a new armature on two objects at once: its bones take names that are free on both"""
    body = kit.open_body3d()
    body.modifiers.clear()
    other = body.copy()
    other.data, other.name = body.data.copy(), "outer arm"
    bpy.context.scene.collection.objects.link(other)
    for o, outer in ((body, False), (other, True)):
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if (f.calc_center_median().x > 0.55) != outer],
                         context='FACES')
        bm.to_mesh(o.data)
        bm.free()
    bpy.context.view_layer.update()
    paint(other, "DEF-hand.L")
    was = weights(other)["DEF-hand.L"]
    kit.new_armature()
    kit.add("arm", "L")[0]["skin"] = True
    kit.build_all()
    rig = bpy.context.object
    object_mode()
    check("two meshes: the artist's group named like a bone is as it was, both are skinned",
          weights(other).get("DEF-hand.L") == was and arms_of(body, rig) and arms_of(other, rig),
          groups=other.vertex_groups.keys())


@section
def groups_that_come_after_the_drop():
    """the group is there only when Build is pressed: the option was on, and still nothing is written"""
    body = kit.open_body3d()
    other = second_body(body)
    first = built("arm")
    edit(first)
    part = onto(other, lambda: kit.add("leg", "L")[0])
    part["skin"] = True
    paint(other, "DEF-hold")
    was = mesh_state(other)
    said = kit.build_all()
    object_mode()
    check("a group painted after the drop: said", part["skin_info"]["offered"] and "Not bound" in said
          and "DEF-hold" in said, said=said)
    same_state("a group painted after the drop: the mesh is as it was", other, was)


@section
def one_of_two_meshes_in_the_way():
    """an arm that is two objects, dropped into an armature with bones; one of them has a group in the way"""
    for tag, late in (("before the drop", False), ("after the drop", True)):
        body = kit.open_body3d()
        inner = second_body(body)
        inner.modifiers.clear()
        outer = second_body(body)
        outer.modifiers.clear()
        outer.name = "outer arm"
        for o, out in ((inner, False), (outer, True)):
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if (f.calc_center_median().x > 0.55) != out],
                             context='FACES')
            bm.to_mesh(o.data)
            bm.free()
        bpy.context.view_layer.update()
        first = built("arm")
        edit(first)
        if not late:
            paint(outer, "DEF-hold")
        part = onto(inner, lambda: kit.add("arm", "L")[0])
        check("one of two, %s: both are the target" % tag, len(part["objs"]) == 2, objs=part["objs"])
        part["skin"] = True
        if late:
            paint(outer, "DEF-hold")
        was = mesh_state(outer)
        said = kit.build_all()
        object_mode()
        same_state("one of two, %s: the one in the way is as it was" % tag, outer, was)
        check("one of two, %s: the other follows and the group is named" % tag, "DEF-hold" in said
              and (arms_of(inner, first) if late else inner.parent == first), said=said,
              parent=inner.parent and inner.parent.name)


@section
def two_limbs_in_one_build_beside_shared_names():
    """the arm gets groups named like the other armature's unskinned arm; the leg of the same Build is not refused for
    them, though the record of the Build is not written yet"""
    body = kit.open_body3d()
    second = second_armature("leg")
    edit(second)
    kit.add("arm", "L")[0]["skin"] = False
    kit.build_all()
    object_mode()
    kit.new_armature()
    bpy.context.edit_object.data.use_mirror_x = False
    for kind, side in (("arm", "L"), ("leg", "R")):
        kit.add(kind, side)[0]["skin"] = True
    said = kit.build_all()
    first = bpy.context.object
    object_mode()
    check("two limbs in one Build: both are bound", "Not bound" not in said and arms_of(body, first)
          and {"DEF-hand.L", "DEF-foot.R"} <= set(body.vertex_groups.keys()), said=said,
          groups=body.vertex_groups.keys())


@section
def names_of_another_armature_at_remove():
    """the second armature holds the mesh through its leg; its arm was built without skin, so the first one's arm got
    groups of the same names. Removing the second one's arm takes none of them"""
    body = kit.open_body3d()
    second = second_armature("leg")
    edit(second)
    kit.add("arm", "L")[0]["skin"] = False
    kit.build_all()
    object_mode()
    first = second_armature("arm")
    was, arm_was = weights(body), arm_posed(body, first)
    arm = [n for n in was if n in second.data.bones and ("arm" in n or "hand" in n)]
    removed(second, "Arm.L")
    now = weights(body)
    lost = [n for n in arm if now.get(n) != was[n]]
    check("an unskinned arm removed: the other armature's groups of its names stay", len(arm) == 5 and not lost,
          names=arm, lost=lost)
    off = off_mm(arm_was, arm_posed(body, first))
    check("an unskinned arm removed: the other arm poses as before", off <= 0.1, mm=off)
    removed(second, "Leg.L")
    removed(first, "Arm.L")
    check("an unskinned arm removed: nothing is left at the end", not body.vertex_groups and not arms_of(body)
          and body.parent is None, groups=body.vertex_groups.keys())


@section
def groups_painted_later_on_another_mesh():
    """the artist's groups came after the armature's first Build, on a mesh it never held: the last Remove leaves them
    """
    body = kit.open_body3d()
    other = second_body(body)
    first = built("arm")
    object_mode()
    paint(other, "DEF-hold")
    paint(other, "DEF-hand.L", step=5)
    was = mesh_state(other)
    removed(first, "Arm.L")
    same_state("groups painted later on another mesh: Remove Rig leaves them", other, was)
    check("groups painted later on another mesh: its own mesh is cleared", not body.vertex_groups)


@section
def a_duplicated_armature():
    """the copy brings the record of what was made for the first one along, and the name of its mesh"""
    body = kit.open_body3d()
    first = built("arm")
    object_mode()
    copy = first.copy()
    copy.data = first.data.copy()
    bpy.context.scene.collection.objects.link(copy)
    not_bound("a duplicated armature", copy, body, "DEF-")
    was = mesh_state(body)
    said = flip(copy, "arm")
    object_mode()
    same_state("a duplicated armature: its arm built again leaves the first one's mesh alone", body, was)
    check("a duplicated armature: and that is said", "not weighted" in said, said=said)
    edit(first)
    said = add_to(first, "leg")
    object_mode()
    check("a duplicated armature: the first one still binds its own mesh", "Not bound" not in said
          and "DEF-foot.L" in body.vertex_groups, said=said)


@section
def a_pile_with_groups_of_a_deleted_armature():
    """more than four objects are parented, and a loose piece that lies along the limb is weighted: with groups left on
    its object too, under names that are free there"""
    body = kit.open_body3d()
    lo_hi, V = kit.bounds(), kit.body_points()
    cut = V[np.abs(V[:, 0] - 0.5) < 0.05]
    at = Vector((0.5, float(cut[:, 1].mean()), float(cut[:, 2].mean())))
    body.modifiers.clear()
    edges = (2.0, 1.5, 1.2, 0.8, 0.4, -1.0)
    parts = []
    for k in range(6):          # the outer arm, then the rest in five slices by height
        o = body.copy()
        o.data = body.data.copy()
        bpy.context.scene.collection.objects.link(o)
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.delete(bm, context='FACES', geom=[
            f for f in bm.faces for c in [f.calc_center_median()]
            if (c.x <= 0.55 if k == 0 else c.x > 0.55 or not edges[k] < c.z <= edges[k - 1])])
        if k == 5:
            bmesh.ops.create_cube(bm, size=0.05, matrix=Matrix.Translation(at))
        bm.to_mesh(o.data)
        bm.free()
        parts.append(o)
    bpy.data.objects.remove(body)
    paint(parts[5], "DEF-forearm.L")
    was = weights(parts[5])["DEF-forearm.L"]
    real = kit.bounds, kit.body_points
    kit.bounds, kit.body_points = (lambda: lo_hi), (lambda: V)
    try:
        rig = built("arm")
    finally:
        kit.bounds, kit.body_points = real
    object_mode()
    pieces = A.ADJ.get("last_report", {}).get("pieces")
    check("a pile with a group left: its loose piece follows, the group is as it was", pieces == (1, 1)
          and arms_of(parts[5], rig) and weights(parts[5]).get("DEF-forearm.L") == was, pieces=pieces,
          groups=parts[5].vertex_groups.keys())


# --------------------------------------------------------------------------------------------- dense meshes
def dense_body():
    """the test body, subdivided beyond the size that is bound through a proxy"""
    body = kit.open_body3d()
    bm = bmesh.new()
    bm.from_mesh(body.data)
    while len(bm.verts) <= module("build").BIND_PROXY_MIN_VERTS:
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True, smooth=1.0)
    bm.to_mesh(body.data)
    bm.free()
    body.modifiers.clear()
    bpy.context.view_layer.update()
    return body


@section
def dense_mesh():
    if not (bpy.app.build_options.mod_remesh and bpy.app.build_options.openvdb):
        T.SKIPPED.append("dense meshes: this build has no voxel Remesh")
        return
    made = {}
    for how in ("proxy", "direct"):
        body = dense_body()
        n = len(body.data.vertices)
        paint(body, "mine", step=7)
        was = weights(body)["mine"]
        drop.FORCE_BIND = None if how == "proxy" else "auto"          # None: by size
        try:
            t = time.perf_counter()
            rig = built("spine", "arm", "leg")
            seconds = time.perf_counter() - t
        finally:
            drop.FORCE_BIND = None
        reps = A.ADJ["last_reports"]
        object_mode()
        # above 20000 vertices the weights are written in steps of 1/64, so the sum is 1 only about
        ok, span = sums_one(rig, body, 0.025)
        check("dense, %s: bound, sums to one, the artist's group untouched" % how,
              ok and weights(body)["mine"] == was, sums=span, vertices=n)
        modes = [r["bind"]["mode"] for r in reps]
        check("dense, %s: the way it was bound" % how, all(("proxy" in m) == (how == "proxy") for m in modes),
              modes=modes)
        names = sorted(b.name for b in rig.data.bones if b.use_deform)
        W = np.zeros((n, len(names)))
        column = {g.index: names.index(g.name) for g in body.vertex_groups if g.name in names}
        for v in body.data.vertices:
            for g in v.groups:
                if g.group in column:
                    W[v.index, column[g.group]] = g.weight
        made[how] = (names, W, seconds, sum(r["bind"]["ms"] for r in reps) / 1000.0, n)
    (na, A_, ta, ba, n), (nb, B_, tb, bb, _n) = made["proxy"], made["direct"]
    if check("dense: the same bones both ways", na == nb):
        same = float((A_.argmax(axis=1) == B_.argmax(axis=1)).mean())
        diff = float(np.abs(A_ - B_).max(axis=1).mean())
        line = ("DENSE %d vertices: Build %.2f s through the proxy (bind %.2f s), %.2f s direct (bind %.2f s); "
                "same strongest bone on %.1f %% of the vertices, mean largest weight difference %.3f"
                % (n, ta, ba, tb, bb, 100 * same, diff))
        print(line, file=sys.__stderr__)
        check("dense: the proxy bind is close to the direct one", same > 0.9 and diff < 0.1, result=line)


@section
def many_vertices_let_go():
    """above 20000 vertices weights are written in steps: one that becomes 0 has to leave the group there as well, or a
    hand of a very dense mesh keeps the whole weight of the spine beside its own and follows by half"""
    n = 21000
    me = bpy.data.meshes.new("many")
    me.from_pydata([(0.0, 0.0, 0.001 * i) for i in range(n)], [], [])
    ob = bpy.data.objects.new("many", me)
    ob.vertex_groups.new(name="g").add(list(range(n)), 1.0, 'REPLACE')
    module("build")._write_group(ob, "g", list(range(n)), [0.0, 0.5, 1.0] * (n // 3))
    w = weights(ob)["g"]
    check("many vertices: a weight of 0 leaves the group", len(w) == n // 3 * 2 and w.get(1) == 0.5 and w.get(2) == 1.0,
          left=len(w))
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)


@section
def proxy_failure():
    proxy, build = module("proxy"), module("build")
    for tag, mod, attr in (("the remesh", proxy, "build"), ("the proxy bind", build, "bind_via_proxy")):
        body = kit.open_body3d()
        paint(body, "mine")
        kit.new_armature()
        drop.FORCE_BIND = "proxy"
        snap = kit.shot()
        with failing(mod, attr, after=False) as raised:
            said = fails(lambda: (kit.add("leg", "L"), kit.build_all()))
        drop.FORCE_BIND = None
        check("proxy, %s raises: a message" % tag, bool(raised) and bool(said) and "\n" not in said, said=said)
        check("proxy, %s raises: the mesh is untouched" % tag, not kit.diff(snap, kit.shot()),
              differences=kit.diff(snap, kit.shot())[:6])


# ------------------------------------------------------------------------------------------ two bodies in one mesh
# the middle of a limb of the test body's left side (body in the middle); the right side is mirrored
AIM = dict(arm=(0.3325, 0.006, 1.4125), leg=(0.093, -0.006, 0.7125), spine=(0.0, 0.0, 1.2))
FOUR = (("arm", "L"), ("arm", "R"), ("leg", "L"), ("leg", "R"))


def bodies_at(places):
    """the test body at each of the places (x, y, size) in one mesh object -> (object, vertices of one body)"""
    body = kit.open_body3d()
    body.modifiers.clear()
    bm = bmesh.new()
    bm.from_mesh(body.data)
    one = bm.verts[:] + bm.edges[:] + bm.faces[:]
    n = len(bm.verts)
    made = [bmesh.ops.duplicate(bm, geom=one)["geom"] for _ in places[1:]]
    for (x, y, size), geom in zip(places, [one] + made):
        verts = [v for v in geom if isinstance(v, bmesh.types.BMVert)]
        bmesh.ops.scale(bm, verts=verts, vec=(size, size, size))
        bmesh.ops.translate(bm, verts=verts, vec=(x, y, 0.0))
    bm.to_mesh(body.data)
    bm.free()
    body.data.update()
    bpy.context.view_layer.update()
    return body, n


def drop_on(places, at, kind, side=None):
    """a limb dropped on the body number `at`: seen from the front, from behind on a body that stands behind another"""
    x, y, size = places[at]
    way = Vector((0.0, -1.0 if y > min(q[1] for q in places) else 1.0, 0.0))
    aim = Vector(AIM[kind])
    aim.x *= -1.0 if side == "R" else 1.0
    d = kit.definition(kind)
    st = kit.state(d, kind, Vector((x, y, 0.0)) + aim * size - way * 5.0, way,
                   sockets=kit.sockets_of(bpy.context.edit_object, d))
    if st.get("kind") != "ok":
        raise RuntimeError("no drop for %s %s on body %d: %s" % (kind, side, at, st.get("reason")))
    st["attach"] = None
    drop.prepare_build(bpy.context, st)
    A.add_new(bpy.context, st, d)


def limb_weights(body, n, count):
    """of the last Build, for each limb: its weight on every vertex, the sum of its deform bones -> (suffixed name of
    its first bone, array count x n)"""
    out = []
    names = [g.name for g in body.vertex_groups]
    for rep in A.ADJ["last_reports"]:
        if rep["part"] == "spine":
            continue
        mine = set(rep["deform_bones"])
        w = np.zeros(n * count)
        for v in body.data.vertices:
            w[v.index] = sum(g.weight for g in v.groups if names[g.group] in mine)
        out.append((rep["deform_bones"][0], w.reshape(count, n)))
    return out


def four_limbs(places, at, spine):
    """a new armature, a spine on the body in `spine` (empty: none) and both arms and legs of the body `at`, built ->
    (object, vertices of one body, limb_weights)"""
    body, n = bodies_at(places)
    kit.new_armature()
    bpy.context.edit_object.data.use_mirror_x = False
    for b in spine:
        drop_on(places, b, "spine")
    for kind, side in FOUR:
        drop_on(places, at, kind, side)
    kit.build_all()
    return body, n, limb_weights(body, n, len(places))


def like_alone(tag, made, alone, at, same=True):
    """every limb holds the vertices of its body as on that body alone, and none of another body. same: the two builds
    have the same spines, so the weights themselves compare"""
    for (name, w), (_name, a) in zip(made, alone):
        held, want = int((w[at] > 0.001).sum()), int((a[0] > 0.001).sum())
        other = int((np.delete(w, at, axis=0) > 0.001).sum())
        diff = float(np.abs(w[at] - a[0]).mean())
        # room for a few vertices: the body stands elsewhere in the mesh than the one alone
        ok = abs(held - want) <= 0.1 * want and diff < 0.05 if same else held >= 0.9 * want
        check("%s, %s: as on that body alone" % (tag, name), ok and not other, vertices=held, alone=want,
              difference=round(diff, 4), on_other_bodies=other)


@section
def two_bodies_in_one_mesh():
    """each limb is bound against the midline of its own body, not against the middle of the mesh"""
    layouts = (("2.0 m apart", [(0.0, 0.0, 1.0), (2.0, 0.0, 1.0)]),
               # 0.8 m in X, and behind: side by side the arms would pass through each other and make one body
               ("0.8 m apart", [(0.0, 0.0, 1.0), (0.8, 0.8, 1.0)]))
    for tag, places in layouts:
        for spine, word in ((None, "no spine"), (0, "a spine on the first"), (1, "a spine on the second")):
            for at in (0, 1):
                name = "%s, %s, body %d" % (tag, word, at)
                _body, _n, made = four_limbs(places, at, () if spine is None else (spine,))
                own = spine == at
                _body, _n, alone = four_limbs([places[at]], 0, (0,) if own else ())
                like_alone(name, made, alone, at, same=own or spine is None)
    places = [(0.0, 0.0, 1.0), (1.7, 0.0, 0.7), (-2.4, 0.0, 1.4)]
    for at in range(3):
        _body, _n, made = four_limbs(places, at, ())
        _body, _n, alone = four_limbs([places[at]], 0, ())
        like_alone("three sizes, body %d" % at, made, alone, at)


@section
def the_other_body_keeps_its_weights():
    """limbs built on the second body leave every weight of the first as it was"""
    places = [(0.0, 0.0, 1.0), (2.0, 0.0, 1.0)]
    for spined in (False, True):
        body, n = bodies_at(places)
        kit.new_armature()
        bpy.context.edit_object.data.use_mirror_x = False
        if spined:
            drop_on(places, 0, "spine")
        for kind, side in FOUR:
            drop_on(places, 0, kind, side)
        kit.build_all()
        rig = bpy.data.objects[A.ADJ["last_report"]["armature"]]
        A.end_session(bpy.context)
        object_mode()

        def first():
            # the hold bone and the spine share a vertex with the limbs: only the groups of the first limbs compare
            return {g: {i: x for i, x in w.items() if i < n} for g, w in weights(body).items()}

        was = first()
        R.to_edit(rig)
        for kind, side in FOUR:
            drop_on(places, 1, kind, side)
        kit.build_all()
        now = first()
        changed = sorted(g for g in was if was[g] != now.get(g))
        check("limbs on the second body, %s: the first body's weights stay" % ("a spine" if spined else "no spine"),
              not changed and any(was.values()), changed=changed)


@section
def limbs_without_a_body():
    """two arms cut off the body are told apart as two bodies: each is held whole by its own arm, not halved at its own
    middle"""
    joints = dict(shoulder=(0.137, 0.0, 1.402), elbow=(0.422, 0.012, 1.407), wrist=(0.659, -0.002, 1.41),
                  hand_tip=(0.861, 0.0, 1.416))
    for tag, x_from in (("arms", 0.2), ("gloves", 0.45)):
        body = kit.open_body3d()
        body.modifiers.clear()
        bm = bmesh.new()
        bm.from_mesh(body.data)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if abs(v.co.x) < x_from], context='VERTS')
        bm.to_mesh(body.data)
        bm.free()
        body.data.update()
        bpy.context.view_layer.update()
        kit.new_armature()
        bpy.context.edit_object.data.use_mirror_x = False
        d = kit.definition("arm")
        for sign, side in ((1.0, "L"), (-1.0, "R")):
            st = kit.state(d, "arm", Vector((sign * 0.55, -5.0, 1.41)), Vector((0.0, 1.0, 0.0)), sockets=[])
            st["attach"], st["force_side"] = None, side
            drop.prepare_build(bpy.context, st)
            p = A.add_new(bpy.context, st, d)[0]
            p["skin"] = True
            for name, (x, y, z) in joints.items():          # placed by hand: the guess spans both arms
                p["pos"][name] = Vector((sign * x, y, z))
                p["moved"].add(name)
        kit.build_all()
        n = len(body.data.vertices)
        for (name, w), sign in zip(limb_weights(body, n, 1), (1.0, -1.0)):
            own = np.array([v.co.x * sign > 0.0 for v in body.data.vertices])
            held, other = int((w[0][own] > 0.5).sum()), int((w[0][~own] > 0.001).sum())
            check("%s only, %s: holds its whole arm" % (tag, name), held >= 0.75 * own.sum() and not other,
                  vertices=held, of=int(own.sum()), on_the_other=other)


@section
def legs_beside_a_built_spine():
    """a spine built and bound on one body says nothing about where the legs of the other body are"""
    for tag, places in (("same size", [(0.0, 0.0, 1.0), (2.0, 0.0, 1.0)]),
                        ("a small body with the spine", [(0.0, 0.0, 0.7), (2.2, 0.0, 1.4)])):
        read = []
        for spined in (False, True):
            bodies_at(places)
            kit.new_armature()
            if spined:
                drop_on(places, 0, "spine")
                kit.build_all()
                rig = bpy.data.objects[A.ADJ["last_report"]["armature"]]
                A.end_session(bpy.context)
                bpy.context.view_layer.objects.active = rig
                R.to_edit(rig)
            bpy.context.edit_object.data.use_mirror_x = False
            for side in "LR":
                drop_on(places, 1, "leg", side)
            read.append({p["label"]: {n: tuple(v) for n, v in p["pos"].items()} for p in A.pending()})
        free, beside = read
        off = max((Vector(free[k][n]) - Vector(beside[k][n])).length * 1000 for k in free for n in free[k]) \
            if free.keys() == beside.keys() else None
        check("%s: both legs of the other body are read as without the spine" % tag,
              len(free) == 2 and off is not None and off < 1.0, mm=off, legs=sorted(beside))


def extremity(body, n, places, at, kind, side):
    """the vertices of a hand (beyond the wrist) or a foot (under the ankle) of the body number `at`"""
    x, _y, size = places[at]
    co = np.array([tuple(v.co) for v in body.data.vertices])
    out = (1.0 if side == "L" else -1.0) * (co[:, 0] - x) / size
    mine = np.zeros(len(co), bool)
    mine[at * n:(at + 1) * n] = True
    return mine & (out > 0.69 if kind == "arm" else (out > 0.0) & (out < 0.3) & (co[:, 2] < 0.09 * size))


def left_behind(rig, body, n, places, at, kind, side):
    """the upper arm or thigh of the body number `at` turned 50 degrees (FK) -> (vertices of its hand or foot more than
    20 mm off a rigid turn with it, the vertices asked about)"""
    mine = extremity(body, n, places, at, kind, side)
    x, y, size = places[at]
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix()
        if "ik" in pb.keys():
            pb["ik"] = 0.0
    rig.update_tag()
    bpy.context.scene.frame_set(bpy.context.scene.frame_current)
    bpy.context.view_layer.update()
    was = kit.points()[body.name]
    stem = "fk_%s.%s" % ("upper_arm" if kind == "arm" else "thigh", side)
    pb = min((b for b in rig.pose.bones if b.name.startswith(stem)),
             key=lambda b: (rig.matrix_world @ b.head - Vector((x, y, b.head.z))).xy.length)
    head = rig.matrix_world @ pb.head
    angle = math.radians(-50.0 if side == "L" else 50.0)
    turn = (Matrix.Translation(head) @ Matrix.Rotation(angle, 4, 'Y' if kind == "arm" else 'X')
            @ Matrix.Translation(-head))
    pb.matrix = rig.matrix_world.inverted() @ turn @ rig.matrix_world @ pb.matrix
    bpy.context.view_layer.update()
    want = np.array([tuple(turn @ Vector(p)) for p in was[mine]])
    off = np.linalg.norm(kit.points()[body.name][mine] - want, axis=1)
    pb.matrix_basis = Matrix()
    bpy.context.view_layer.update()
    return int((off > 0.02 * size).sum()), int(mine.sum())


def posed_limbs(places, at, spined, level=0):
    """both arms and legs of the body number `at` built, with a spine on it or none, and posed one after the other ->
    {limb: left_behind}. level: how often the mesh is subdivided first"""
    body, n = bodies_at(places)
    if level:
        bm = bmesh.new()
        bm.from_mesh(body.data)
        # body by body: the vertices of one stay together
        parts = []
        for k in range(len(places)):
            one = bmesh.new()
            one.from_mesh(body.data)
            one.verts.ensure_lookup_table()
            bmesh.ops.delete(one, geom=[v for v in one.verts if not k * n <= v.index < (k + 1) * n], context='VERTS')
            for _ in range(level):
                bmesh.ops.subdivide_edges(one, edges=one.edges[:], cuts=1, use_grid_fill=True, smooth=1.0)
            parts.append(one)
        bm.clear()
        for one in parts:
            me = bpy.data.meshes.new("one")
            one.to_mesh(me)
            one.free()
            bm.from_mesh(me)
            bpy.data.meshes.remove(me)
        bm.to_mesh(body.data)
        bm.free()
        body.data.update()
        bpy.context.view_layer.update()
        n = len(body.data.vertices) // len(places)
    kit.new_armature()
    bpy.context.edit_object.data.use_mirror_x = False
    if spined:
        drop_on(places, at, "spine")
    for kind, side in FOUR:
        drop_on(places, at, kind, side)
    kit.build_all()
    rig = bpy.data.objects[A.ADJ["last_report"]["armature"]]
    A.end_session(bpy.context)
    object_mode()
    return {(kind, side): left_behind(rig, body, n, places, at, kind, side) for kind, side in FOUR}


@section
def hands_and_feet_follow_posed():
    """two clean bodies in one mesh object are read as each is alone: a posed limb takes its hand or foot along. Read
    through a proxy, the fingers fell out of the arm's patch and stayed on the hold bone"""
    layouts = (("2.0 m apart", [(0.0, 0.0, 1.0), (2.0, 0.0, 1.0)], 0),
               ("0.8 m apart", [(0.0, 0.0, 1.0), (0.8, 0.8, 1.0)], 0),
               # together more vertices than are read without a proxy, each body less
               ("dense, 2.0 m apart", [(0.0, 0.0, 1.0), (2.0, 0.0, 1.0)], 2))
    for tag, places, level in layouts:
        for spined in (False, True) if not level else (True,):
            for at in (0, 1):
                made = posed_limbs(places, at, spined, level)
                # a body alone without a spine leaves some of its soles on the hold bone: the feet are compared then
                alone = {} if spined else posed_limbs([places[at]], 0, False)
                for (kind, side), (off, of) in made.items():
                    allowed = alone[kind, side][0] if kind == "leg" and not spined else 0
                    check("%s, body %d, %s, %s %s: %s" % (tag, at, "a spine" if spined else "no spine", kind, side,
                                                          "the hand follows" if kind == "arm" else "the foot follows"),
                          off <= allowed and of > 30, off=off, of=of, alone=allowed)


# --------------------------------------------------------------------------------------------------------- posing
@section
def buttons_after_a_switch():
    """a switch hides the bones of the mode it leaves: the buttons stay usable, so the way back is open"""
    kit.open_body3d()
    rig = built("spine", "arm", "leg")
    object_mode()
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    rig.data.bones.active = rig.data.bones["fk_forearm.L"]
    ran = []
    for mode in ('FK', 'IK', 'FK', 'IK'):
        bpy.context.view_layer.update()
        if not bpy.ops.bfa_rig.switch_ikfk.poll():
            break
        bpy.ops.bfa_rig.switch_ikfk(mode=mode)
        ran.append(mode)
    check("switch to and fro with the same bone active", ran == ['FK', 'IK', 'FK', 'IK'], ran=ran)
    object_mode()


def deform_matrices(rig):
    bpy.context.view_layer.update()
    return {b.name: rig.matrix_world @ b.matrix for b in rig.pose.bones if b.bone.use_deform}


def jump(a, b):
    """largest shift (mm) and turn (degrees) of a deform bone"""
    mm = max((a[n].translation - b[n].translation).length for n in a) * 1000
    turn = max(a[n].to_quaternion().rotation_difference(b[n].to_quaternion()).angle for n in a)
    return mm, np.degrees(min(turn, 2 * np.pi - turn))


@section
def snaps_keep_the_pose():
    """switching and snapping both ways: no deform bone moves, and with Auto Keying the switch and the controls get
    keys"""
    ops = module("ops")
    for kind, ik, fk in (("arm", "ik_hand.L", ("fk_upper_arm.L", "fk_forearm.L")),
                         ("leg", "ik_foot.L", ("fk_thigh.L", "fk_shin.L"))):
        kit.open_body3d()
        rig = built("spine", kind)
        object_mode()
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode='POSE')
        pb = rig.pose.bones
        rig.data.bones.active = rig.data.bones[ik]
        part = ops.active_part(bpy.context)[1]
        holder, path, fk_value, ik_value = ops.switch_info(ops.Desc(rig), part)
        worst = [0.0, 0.0]
        modes = []

        def run(action):
            was = deform_matrices(rig)
            action()
            worst[:] = [max(x, y) for x, y in zip(worst, jump(was, deform_matrices(rig)))]
            modes.append(float(ops.read_path(holder, path)))

        for at, turned in (((0, 0, 0), (0, 0, 0)), ((-0.05, -0.15, 0.1), (0.2, 0.3, 0.1)),
                           ((-0.1, -0.1, 0.2), (-0.3, 0.1, 0.4))):
            pb[ik].location = pb[ik].bone.matrix_local.to_3x3().inverted() @ Vector(at)
            pb[ik].rotation_mode = 'XYZ'
            pb[ik].rotation_euler = turned
            run(lambda: bpy.ops.bfa_rig.snap_fk_to_ik())
            pb[ik].rotation_euler.z += 0.2          # the switch has to snap by itself
            run(lambda: bpy.ops.bfa_rig.switch_ikfk(mode='FK'))
            pb[fk[0]].rotation_mode = 'XYZ'
            pb[fk[0]].rotation_euler.x += 0.3
            run(lambda: bpy.ops.bfa_rig.snap_ik_to_fk())
            pb[fk[0]].rotation_euler.y += 0.1
            run(lambda: bpy.ops.bfa_rig.switch_ikfk(mode='IK'))
        check(kind + ": switch and snap keep the pose", worst[0] < 0.1 and worst[1] < 0.1, mm_and_degrees=worst)
        check(kind + ": a switch moves the switch, a snap does not",
              modes == [ik_value, fk_value, fk_value, ik_value] * 3, modes=modes)

        bpy.context.scene.tool_settings.use_keyframe_insert_auto = True
        bpy.ops.bfa_rig.switch_ikfk(mode='FK')
        bpy.context.scene.tool_settings.use_keyframe_insert_auto = False
        keyed = {f.data_path for layer in rig.animation_data.action.layers for strip in layer.strips
                 for bag in strip.channelbags for f in bag.fcurves}
        wanted = {'pose.bones["%s"]%s' % (holder.name, path)}
        check(kind + ": Auto Keying keys the switch and the FK controls",
              wanted <= keyed and all(any('"%s"' % n in k for k in keyed) for n in fk), keyed=sorted(keyed))
        check(kind + ": an exact switch says so", ops.LAST["exact"] is True)

        # bent about the wrong axis: an IK chain cannot show that
        upper, lower = pb[fk[0]], pb[fk[1]]
        lower.rotation_mode = 'XYZ'
        M = lower.matrix.copy()
        side = (upper.tail - upper.head).cross(lower.tail - lower.head).cross(lower.tail - lower.head).normalized()
        turn = (Matrix.Translation(lower.head) @ Matrix.Rotation(0.7, 4, side) @ Matrix.Translation(-lower.head))
        lower.matrix = turn @ M
        bpy.context.view_layer.update()
        was = deform_matrices(rig)
        bpy.ops.bfa_rig.switch_ikfk(mode='IK')
        off = jump(was, deform_matrices(rig))
        check(kind + ": a pose IK cannot take is warned about", off[1] > 1.0 and ops.LAST["exact"] is False,
              mm_and_degrees=off)
        object_mode()


@section
def nothing_for_other_armatures():
    ops = module("ops")
    kit.open_body3d()
    bpy.ops.object.armature_add()
    bpy.ops.object.mode_set(mode='POSE')
    check("a hand-made armature: no panel and no usable operator",
          not ops.VIEW3D_PT_bfa_rig.poll(bpy.context) and ops.active_rig(bpy.context) is None
          and not any(o.poll() for o in (bpy.ops.bfa_rig.switch_ikfk, bpy.ops.bfa_rig.snap_fk_to_ik,
                                         bpy.ops.bfa_rig.snap_ik_to_fk, bpy.ops.bfa_rig.switch_parent)))
    object_mode()


# ------------------------------------------------------------------------------------------ built, posed, built again
@section
def rebend():
    for ch in ("flip", "side", "back", "place"):
        for how in ("none", "ik", "ik+pole"):
            R.case(ch, how)
    R.case("flip", "ik+pole", skin=False)
    R.case("flip", "ik+pole", two=True)
    R.case("ends", "none")
    R.case("flip", "ik+pole", mir=True)
    R.case("side", "ik+pole", mir=True)


def built_leg():
    body, rig, V, lo, H = R.scene()
    rig.data.use_mirror_x = False
    R.drop_leg(V, lo, H)
    kit.build_all()
    rig = R.built_rig()
    R.to_pose(rig)
    return body, rig, V, lo, H


def again(rig):
    R.to_edit(rig)
    p = next(x for x in A.parts() if x["kind"] == "built" and x["side"] == "L")
    A.select(p["uid"])
    R.change("flip", p, 0.7)
    out = kit.build_all()
    rig = R.built_rig()
    R.to_pose(rig)
    return rig, out


@section
def rebend_more():
    body, rig, V, lo, H = R.scene()
    p = R.drop_leg(V, lo, H)
    A.select(p["uid"])
    a = {n: v.copy() for n, v in p["pos"].items()}
    bpy.ops.bfa_rig.build_flip_bend()
    far = {n: round((p["pos"][n] - a[n]).length * 1000, 1) for n in a}
    check("Flip Bend moves the knee and nothing else", all((v > 1) == ("knee" in n) for n, v in far.items()),
          moved_mm=far)
    # a keyed leg
    body, rig, V, lo, H = built_leg()
    f = rig.pose.bones["ik_foot.L"]
    f.keyframe_insert("location", frame=1)
    f.location = (0, 0.2, 0.2)
    f.keyframe_insert("location", frame=20)
    bpy.context.scene.frame_set(20)
    act, slot = rig.animation_data.action, rig.animation_data.action_slot
    rig, said = again(rig)
    kept = rig.animation_data.action == act and rig.animation_data.action_slot == slot
    bpy.context.scene.frame_set(1)
    r1 = R.rest_state(rig, body, V)
    bpy.context.scene.frame_set(20)
    far = rig.pose.bones["ik_foot.L"].location.length
    check("a keyed leg: the action is back, frame 1 at rest, the keys play",
          kept and r1[0] < 0.01 and r1[1][0] < 0.1 and far > 0.2, rest=r1, said=said)
    # an artist's constraint on the foot control, to another object
    body, rig, V, lo, H = built_leg()
    e = bpy.data.objects.new("T", None)
    bpy.context.scene.collection.objects.link(e)
    e.location = (0.5, 0.5, 1)
    c = rig.pose.bones["ik_foot.L"].constraints.new('COPY_LOCATION')
    c.target = e
    bpy.context.view_layer.update()
    rig, said = again(rig)
    c = rig.pose.bones["ik_foot.L"].constraints[-1]
    on = not c.mute
    c.mute = True
    r = R.rest_state(rig, body, V)
    check("a foot control held by another object: the constraint is on again, the leg right without it",
          on and r[0] < 0.01 and r[1][0] < 0.1, rest=r)
    # an asset added to a posed armature, and what that does to the posed one
    body, rig, V, lo, H = built_leg()
    R.pose_it(rig, "ik+pole")
    was = {b.name: b.matrix_basis.copy() for b in rig.pose.bones}
    R.to_edit(rig)
    s = V[(np.abs(V[:, 2] - lo[2] - 0.3 * H) < 0.02 * H) & (V[:, 0] < 0) & (V[:, 0] > -0.2 * H)]
    R.drop_leg(V, lo, H, x=(s[:, 0].min() + s[:, 0].max()) / 2)
    kit.build_all()
    rig = R.built_rig()
    R.to_pose(rig)
    kept = all((rig.pose.bones[n].matrix_basis - m).to_translation().length < 1e-6
               for n, m in was.items() if n in rig.pose.bones)
    turn = max(np.degrees((b.bone.matrix_local.inverted() @ b.matrix).to_quaternion().angle)
               for b in rig.pose.bones if b.name.startswith("DEF-") and b.name.endswith(".R"))
    check("a second leg built while the first is posed: the first keeps its pose, the second stands at rest",
          kept and turn < 0.1, kept=kept, turn=round(float(turn), 2))
    # built again and again
    body, rig, V, lo, H = built_leg()
    pts = []
    for _ in range(4):
        rig, said = again(rig)
        pts.append(R.posed_mesh(rig, body))
    mm = float(np.linalg.norm(pts[1] - pts[3], axis=1).max()) * 1000
    check("flipped four times: the same skin every second time", mm < 20.0, mm=round(mm, 1), sums=R.sums(rig, body))


T.main("test_binding")
