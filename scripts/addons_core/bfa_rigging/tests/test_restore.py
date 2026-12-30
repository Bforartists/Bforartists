# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
A build that fails leaves the scene as it was (#7201).

A build is made to fail at several points: with the first bones made, with constraints and drivers in place, when the
bones are done, after pieces were parented, and after the way back into Edit Mode. Each time the whole scene is compared
with the one before: objects, bones, weights, modifiers, parents, constraints, drivers, bone collections, custom
properties, selection and mode. Also checked: the record of the state before the first asset, which gives that state
back when the assets are removed.

Run it from the repository root:
    bforartists -b --factory-startup --python-exit-code 1 \
        --python scripts/addons_core/bfa_rigging/tests/test_restore.py
"""

import contextlib
import json
import os
import sys

sys.dont_write_bytecode = True          # no __pycache__ beside the sources
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
from mathutils import Vector

import kit_test as T
import test_drop_state as S          # the body, the drops and the sockets
from bfa_rigging import attach, build, drop, entry, refit, restore

T._SECTIONS.clear()          # the sections of test_drop_state are not this test's


class Boom(Exception):
    pass


# --------------------------------------------------------------------------------------------- the whole scene
def value(v):
    if isinstance(v, float):
        return round(v, 5) + 0.0
    if isinstance(v, (bool, int, str)) or v is None:
        return v
    if isinstance(v, bpy.types.ID):
        return (type(v).__name__, v.name)
    if hasattr(v, "to_dict"):
        return value(v.to_dict())
    if isinstance(v, dict):
        return {k: value(x) for k, x in v.items()}
    if isinstance(v, set):
        return sorted(v)
    return [value(x) for x in v]


def props(owner):
    return {k: value(owner[k]) for k in owner.keys()}


def rna(owner, skip=()):
    out = {}
    for p in owner.bl_rna.properties:
        if p.identifier in skip or p.identifier == "rna_type" or p.type == 'COLLECTION':
            continue
        v = getattr(owner, p.identifier)
        if p.type == 'POINTER':
            v = v.name if isinstance(v, bpy.types.ID) else None
        out[p.identifier] = value(v)
    return out


def drivers(owner):
    ad = owner.animation_data
    if ad is None:
        return []
    return sorted((d.data_path, d.array_index, d.driver.expression,
                   [[t.data_path for t in v.targets] for v in d.driver.variables]) for d in ad.drivers)


def constraints(owner):
    return [rna(c, skip=("is_valid", "error_location", "error_rotation")) for c in owner.constraints]


def object_state(o):
    d = dict(type=o.type, data=o.data.name if o.data else None, parent=o.parent.name if o.parent else None,
             parent_type=o.parent_type, parent_bone=o.parent_bone, inverse=value(o.matrix_parent_inverse),
             world=value(o.matrix_world), basis=value(o.matrix_basis), props=props(o), drivers=drivers(o),
             in_front=o.show_in_front, selected=o.select_get(), constraints=constraints(o),
             modifiers=[(m.name, m.type, m.object.name if getattr(m, "object", None) else None) for m in o.modifiers])
    if o.type == 'MESH':
        names = [g.name for g in o.vertex_groups]
        d["groups"] = names
        d["weights"] = [sorted((names[g.group], value(g.weight)) for g in v.groups) for v in o.data.vertices]
    if o.type == 'ARMATURE':
        d["pose"] = {p.name: dict(props=props(p), constraints=constraints(p), rotation_mode=p.rotation_mode,
                                  location=value(p.location), rotation=value(p.rotation_quaternion),
                                  euler=value(p.rotation_euler), scale=value(p.scale),
                                  shape=p.custom_shape.name if p.custom_shape else None,
                                  locks=value(p.lock_location) + value(p.lock_rotation) + value(p.lock_scale),
                                  color=p.color.palette)
                     for p in o.pose.bones}
    return d


def armature_state(a):
    return dict(
        props=props(a), drivers=drivers(a), mirror=a.use_mirror_x, users=a.users,
        bones={b.name: dict(head=value(b.head_local), tail=value(b.tail_local), matrix=value(b.matrix_local),
                            parent=b.parent.name if b.parent else None, connect=b.use_connect, deform=b.use_deform,
                            props=props(b), envelope=value((b.envelope_distance, b.head_radius, b.tail_radius)),
                            inherit_scale=b.inherit_scale, hide=b.hide)
               for b in a.bones},
        collections={c.name: dict(parent=c.parent.name if c.parent else None, visible=c.is_visible, props=props(c),
                                  bones=sorted(b.name for b in c.bones)) for c in a.collections_all})


def scene_state():
    view = bpy.context.view_layer
    edited = [o for o in view.objects if o.type == 'ARMATURE' and o.mode == 'EDIT']
    for o in edited:
        o.update_from_editmode()
    bones = {o.name: dict(selected=sorted((b.name, b.select, b.select_head, b.select_tail) for b in o.data.edit_bones),
                          active=o.data.edit_bones.active.name if o.data.edit_bones.active else None) for o in edited}
    return dict(
        objects={o.name: object_state(o) for o in bpy.data.objects},
        armatures={a.name: armature_state(a) for a in bpy.data.armatures},
        data={kind: sorted(i.name for i in getattr(bpy.data, kind))
              for kind in ("objects", "armatures", "meshes", "actions", "curves", "collections")},
        mode=bpy.context.mode, active=view.objects.active.name if view.objects.active else None, edit_bones=bones)


def same(name, before):
    after = scene_state()
    diff = S.differences(before, after)
    return T.check(name + ": the scene is as it was", not diff, count=len(diff), first=diff[:8])


# --------------------------------------------------------------------------------------------- making a build fail
@contextlib.contextmanager
def failing(module, attr, after=False, calls=1, first=None):
    """
    `module.attr` raises at its call number `calls`; after: the real function runs before that. first(): runs just
    before the raise. Yields a list that holds True once it raised.
    """
    real, seen, raised = getattr(module, attr), [], []

    def stand_in(*args, **kw):
        seen.append(True)
        if len(seen) < calls:
            return real(*args, **kw)
        if after:
            real(*args, **kw)
        if first is not None:
            first()
        raised.append(True)
        raise Boom(attr)

    setattr(module, attr, stand_in)
    try:
        yield raised
    finally:
        setattr(module, attr, real)


# name -> (module, function, keywords of failing()), in the order the recipe builder runs
POINTS = {
    "bones half made": (build, "_ev", dict(calls=15)),          # in Edit Mode
    "pose half set": (build, "_conv", dict(calls=12)),
    "constraints and drivers made": (build, "write_description", {}),
    "rig described": (build, "write_description", dict(after=True)),
    "poles fitted": (build, "fit_poles", dict(after=True)),
    "bones done": (attach, "set_envelopes", dict(after=True)),
}


def fail_build(name, asset, aim, point, rig=None, opts=None, **extra):
    """a drop whose build fails at `point`: the error reaches the caller and the scene is as it was"""
    module, attr, kw = point
    d = S.definition(asset)
    st = S.state(d, aim, rig)
    if not T.check(name + ": a state to build", st.get("kind") == "ok", reason=st.get("reason")):
        return
    before = scene_state()
    with failing(module, attr, **dict(kw, **extra)) as raised:
        try:
            drop.build_from_state(bpy.context, st, d, opts=dict(skin=False) if opts is None else opts)
            T.check(name + ": the error reaches the caller", False)
        except Boom:
            T.check(name + ": the error reaches the caller", bool(raised))
    same(name, before)


def artists_things(body):
    """what the artist has on the mesh: a group, a modifier and a custom property"""
    g = body.vertex_groups.new(name="my_group")
    g.add(list(range(0, 400)), 0.25, 'REPLACE')
    g.add(list(range(400, 500)), 0.0, 'REPLACE')
    body["mine"] = 3
    body.modifiers.new("my_smooth", 'SMOOTH')


def pieces():
    """two small meshes on the arm, to be parented; one has a parent of its own already"""
    out = []
    for i, x in enumerate((0.3, 0.6)):
        me = bpy.data.meshes.new("piece")
        me.from_pydata([(-0.02, -0.02, 0), (0.02, -0.02, 0), (0.02, 0.02, 0)], [], [(0, 1, 2)])
        o = bpy.data.objects.new("piece_%d" % i, me)
        o.location = (x, 0.0, 1.41)
        bpy.context.scene.collection.objects.link(o)
        out.append(o)
    holder = bpy.data.objects.new("holder", None)
    holder.location = (0.1, 0.2, 0.3)
    bpy.context.scene.collection.objects.link(holder)
    bpy.context.view_layer.update()
    # the artist's own offset: the piece stands beside its own place, which must not be taken for its place
    lead = bpy.data.objects.new("lead", None)
    lead.location = (0.0, 0.0, 0.01)
    bpy.context.scene.collection.objects.link(lead)
    c = out[0].constraints.new('COPY_LOCATION')
    c.target, c.use_offset = lead, True
    out[1].parent = holder
    out[1].matrix_parent_inverse = holder.matrix_world.inverted()
    bpy.context.view_layer.update()
    return out


def character(mode='OBJECT'):
    """the test body and an armature of the artist's own with a spine of the kit in it, left in `mode`"""
    body = S.open_body()
    artists_things(body)
    rig = S.hand_made_rig()
    rig["mine"] = "object"
    rig.data["mine"] = "data"
    eb = rig.data.edit_bones["tail_of_my_own"]
    eb["mine"] = 1.5
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.data.collections.new("Mine").assign(rig.data.bones["tail_of_my_own"])
    pb = rig.pose.bones["tail_of_my_own"]
    pb["slider"] = 0.5
    pb.constraints.new('LIMIT_ROTATION').name = "my limit"
    pb.rotation_mode = 'XYZ'
    pb.rotation_euler = (0.2, 0.0, 0.1)
    rig.driver_add("location", 2).driver.expression = "0"
    body.select_set(False)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    S.build("Spine", S.AIM["spine"], rig)
    for b in rig.data.edit_bones:
        b.select = b.select_head = b.select_tail = b.name == "tail_of_my_own"
    next(b for b in rig.data.edit_bones if b.name != "tail_of_my_own" and not b.children).select_tail = True
    rig.data.edit_bones.active = rig.data.edit_bones["tail_of_my_own"]
    if mode != 'EDIT':
        bpy.ops.object.mode_set(mode=mode)
    bpy.context.view_layer.update()
    return body, rig


def socket(rig, kind="limb_root", side="L"):
    return S.socket_point(rig.name, S.socket_bones(rig.name)[(kind, side)])


# --------------------------------------------------------------------------------------------- sections
@T.section
def new_armature():
    for label, point in POINTS.items():
        body = S.open_body()
        artists_things(body)
        fail_build("new armature, %s" % label, "Arm", S.AIM["arm_L"], point)
    body = S.open_body()
    artists_things(body)
    fail_build("new armature, a spine", "Spine", S.AIM["spine"], POINTS["bones done"])


@T.section
def edited_armature():
    for label, point in POINTS.items():
        _body, rig = character('EDIT')
        fail_build("edited armature, %s" % label, "Arm", socket(rig), point, rig)
    _body, rig = character('EDIT')
    back = (entry, "back_to_edit", dict(after=True))
    fail_build("edited armature, back in Edit Mode", "Arm", socket(rig), back, rig)
    _body, rig = character('OBJECT')
    other = bpy.data.objects.new("Second", bpy.data.armatures.new("Second"))
    bpy.context.scene.collection.objects.link(other)
    for o in (other, rig):
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode='EDIT')
    other.data.edit_bones.new("x").tail = (0.0, 0.0, 1.0)
    fail_build("two armatures in Edit Mode", "Arm", socket(rig), back, rig)
    T.check("two armatures in Edit Mode: both still are", rig.mode == other.mode == 'EDIT')
    _body, rig = character('EDIT')
    fail_build("edited armature, a leg", "Leg", socket(rig, "leg_root", "R"), POINTS["bones done"], rig)


@T.section
def other_modes():
    for mode in ('OBJECT', 'POSE'):
        _body, rig = character(mode)
        fail_build("%s mode, onto a socket" % mode.title(), "Arm", socket(rig), POINTS["bones done"])
        T.check("%s mode: still there" % mode.title(), bpy.context.mode == mode, mode=bpy.context.mode)


@T.section
def parented():
    body = S.open_body()
    parts = pieces()
    point = (attach, "parent_objects", dict(after=True))
    fail_build("after parenting", "Arm", S.AIM["arm_L"], point, opts=dict(skin=False, parent_objects=parts))
    _body, rig = character('EDIT')
    parts = pieces()
    fail_build("after parenting, edited armature", "Arm", socket(rig), point, rig,
               opts=dict(skin=False, parent_objects=parts))
    d = S.definition("Arm")
    body = S.open_body()
    parts = pieces()
    st = S.state(d, S.AIM["arm_L"])
    drop.build_from_state(bpy.context, st, d, opts=dict(skin=False, parent_objects=parts))
    holder = bpy.data.objects["holder"]          # a piece with a parent of its own goes along with its top
    T.check("parenting does happen when nothing fails",
            parts[0].parent_type == holder.parent_type == 'BONE' and parts[1].parent == holder)


@T.section
def mesh_written():
    """what a bind writes on a mesh is taken back too: groups, weights, the modifier and the parent"""
    for label, mode in (("new armature", None), ("edited armature", 'EDIT')):
        if mode is None:
            body, rig = S.open_body(), None
            artists_things(body)
            aim = S.AIM["arm_L"]
        else:
            body, rig = character(mode)
            aim = socket(rig)

        def write(body=body):
            body.vertex_groups["my_group"].add(list(range(0, 50)), 0.9, 'REPLACE')
            body.vertex_groups["my_group"].remove(list(range(50, 100)))
            body.vertex_groups.new(name="DEF-upper_arm.L").add(list(range(100)), 1.0, 'REPLACE')
            body.modifiers.new("Armature", 'ARMATURE')
            body.parent = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
            body.matrix_world = body.matrix_world.Translation((0.5, 0.0, 0.0))

        fail_build("mesh written, %s" % label, "Arm", aim, POINTS["bones done"], rig, first=write)


@T.section
def own_rig_written():
    """what a build can change on the artist's armature object and on other objects, outside the armature data"""
    body, rig = character('OBJECT')
    rig.show_in_front = False
    S.build("Leg", socket(rig, "leg_root", "L"))
    rig.show_in_front = False
    parts = pieces()
    knee, ik = next((p.name, c.name) for p in rig.pose.bones for c in p.constraints if c.type == 'IK')

    def write():
        rig.pose.bones[knee].constraints[ik].pole_angle += 0.5
        next(p for p in rig.pose.bones if not p.constraints).constraints.new('COPY_ROTATION')
        rig.driver_add("location", 0).driver.expression = "1"
        rig.show_in_front = True
        parts[0].constraints[0].mute = True

    fail_build("armature object written", "Arm", socket(rig), POINTS["bones done"], rig, first=write)
    # an armature that has no animation data gets none
    S.open_body()
    rig = S.hand_made_rig()
    fail_build("armature without drivers", "Arm", S.AIM["arm_L"], POINTS["bones done"], rig)
    T.check("armature without drivers: no animation data left", rig.animation_data is None)


@T.section
def undo_after():
    """the undo history is usable after a failed build into an armature: one step knows the swapped data"""
    _body, rig = character('OBJECT')
    bpy.ops.ed.undo_push(message="start")
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("later", None))
    bpy.ops.ed.undo_push(message="add")
    before = scene_state()
    fail_build("undo", "Arm", socket(rig), POINTS["bones done"], rig)
    bpy.ops.ed.undo()
    diff = S.differences(before, scene_state())
    T.check("undo: the first step changes nothing", not diff, count=len(diff), first=diff[:8])
    bpy.ops.ed.undo()
    T.check("undo: the second takes the artist's last step back", "later" not in bpy.data.objects
            and "tail_of_my_own" in bpy.data.objects["Own"].data.bones)


@T.section
def broken_recipe():
    """a recipe that Bforartists itself refuses half way, with nothing patched: the bones are already there"""
    for label, where in (("first constraint", 0), ("last constraint", None)):
        _body, rig = character('OBJECT')
        d = S.definition("Arm")
        cons = d["recipes"]["arm"]["constraints"]
        bad = dict(cons[0], type='NO_SUCH_CONSTRAINT', name="bad")
        cons.insert(len(cons) if where is None else where, bad)
        st = S.state(d, socket(rig))
        before = scene_state()
        try:
            drop.build_from_state(bpy.context, st, d, opts=dict(skin=False))
            T.check("%s: the error reaches the caller" % label, False)
        except TypeError as ex:
            T.check("%s: the error reaches the caller" % label, restore.plain_error(ex) == restore.GENERIC)
        same(label, before)


@T.section
def armature_builder():
    """the other builder, which copies an asset's own armature and refits it (the shipped assets are recipes, so the
    asset is cut from a build here, as in test_build)"""
    for label, point in (("first constraint copied", (refit, "copy_constraint", {})),
                         ("constraints half copied", (refit, "copy_constraint", dict(calls=4))),
                         ("poles fitted", (refit, "fit_poles", dict(after=True)))):
        for target in ("new armature", "own armature"):
            name = "armature builder, %s, %s" % (target, label)
            S.B.empty_scene()
            src, c = S.B.source_asset("arm")
            rig = S.hand_made_rig() if target == "own armature" else None
            bpy.ops.object.mode_set(mode='OBJECT') if bpy.context.mode != 'OBJECT' else None
            bpy.context.view_layer.update()
            before = scene_state()
            snap = restore.Snapshot(bpy.context, dict(attach=dict(rig=rig.name) if rig else None), {})
            with failing(point[0], point[1], **point[2]) as raised:
                try:
                    refit.build_armature_part(c, c["variants"][0]["id"], src, S.B.placed("arm", 1, 0), armature=rig,
                                              socket_bone="tail_of_my_own" if rig else None, seed=2)
                    T.check(name + ": it fails", False)
                except Boom:
                    T.check(name + ": it fails", bool(raised))
                    snap.restore(bpy.context)
            same(name, before)


@T.section
def sentences():
    T.check("our own refusal is kept", restore.plain_error(RuntimeError("nothing to build")) == "nothing to build")
    for ex in (Boom("x"), ValueError("shapes"), RuntimeError("Error: from an operator"), RuntimeError("two\nlines")):
        T.check("another error becomes one sentence: %r" % ex, restore.plain_error(ex) == restore.GENERIC)


def remove_bones(rig, collection):
    """take a built asset out again, as a later Remove does"""
    arm = rig.data
    names = json.loads(arm.collections_all[collection]["bfa_rigging_bones"])
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    for n in names:
        if n in arm.edit_bones:
            arm.edit_bones.remove(arm.edit_bones[n])
    bpy.ops.object.mode_set(mode='OBJECT')
    for f in [f for f in rig.animation_data.drivers if any('"%s"' % n in f.data_path for n in names)]:
        rig.animation_data.drivers.remove(f)
    held = [c.name for c in arm.collections_all]
    build.remove_part_collection(arm, arm.collections_all[collection])
    build.remove_emptied(arm, held, [])


@T.section
def baseline():
    """the record of the state before the first asset gives that state back"""
    body = S.open_body()
    artists_things(body)
    rig = S.hand_made_rig()
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.data.collections.new("Mine")
    rig.driver_add("location", 2).driver.expression = "0"
    bpy.context.view_layer.update()
    before = scene_state()
    restore.baseline(bpy.context, rig)
    T.check("baseline: recorded on the armature", restore.BASE in rig.data)
    snap = restore.Snapshot(bpy.context, dict(attach=dict(rig=rig.name)), {})
    bpy.ops.object.mode_set(mode='EDIT')
    _st, rep = S.build("Arm", S.AIM["arm_L"], rig)
    bpy.ops.object.mode_set(mode='OBJECT')
    # as a bind would leave the mesh
    body.parent = rig
    body.matrix_parent_inverse = rig.matrix_world.inverted()
    body.vertex_groups.new(name="DEF-hand.L").add([0, 1], 1.0, 'REPLACE')
    body.modifiers.new("Armature", 'ARMATURE').object = rig
    restore.note_made(rig, snap.objects)
    snap.discard()
    g = body.vertex_groups.new(name="painted_later")
    g.add([5], 0.5, 'REPLACE')
    remove_bones(rig, rep["part_collection"])
    T.check("baseline: given back", restore.to_baseline(bpy.context, rig))
    bpy.context.view_layer.update()
    after = scene_state()
    d = after["objects"][body.name]          # what the artist made since stays
    T.check("baseline: a later group stays", d["groups"][-1] == "painted_later")
    d["groups"].pop()
    d["weights"][5] = [w for w in d["weights"][5] if w[0] != "painted_later"]
    for o in ("Own", body.name):          # selection is the remover's to set
        after["objects"][o]["selected"] = before["objects"][o]["selected"]
    after["active"] = before["active"]
    diff = S.differences(before, after)
    T.check("baseline: the scene is as before the first asset", not diff, count=len(diff), first=diff[:8])


@T.section
def baseline_kit_things():
    """what a bind and the starter bone add to the record: all of it goes, or comes back, with the last asset"""
    body = S.open_body()
    rig = entry.new_armature(bpy.context, "Armature")
    rig.update_from_editmode()
    starter = armature_state(rig.data)["bones"]["Bone"]
    restore.baseline(bpy.context, rig)
    snap = restore.Snapshot(bpy.context, {}, {})
    _st, rep = S.build("Arm", S.AIM["arm_L"], rig)
    T.check("kit things: the starter bone is gone", "Bone" not in rig.data.edit_bones)
    bpy.ops.object.mode_set(mode='OBJECT')
    build.ensure_hold(rig)
    # a group from the time before the record of made groups, known by its name on a mesh the armature deforms, and one
    # that is known by the record
    body.modifiers.new("Armature", 'ARMATURE').object = rig
    body.vertex_groups.new(name="my_bone").add([1], 1.0, 'REPLACE')
    restore.note_made(rig, snap.objects)
    body.vertex_groups.new(name="DEF-hand.L").add([0], 1.0, 'REPLACE')
    snap.discard()
    arm = rig.data
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    remove_bones(rig, rep["part_collection"])
    arm.collections.new("Kit")[build.MADE] = 1
    arm.collections.new("Mine")
    T.check("kit things: given back", restore.to_baseline(bpy.context, rig))
    T.check("kit things: only the starter bone, as it was", list(armature_state(arm)["bones"]) == ["Bone"]
            and not S.differences(starter, armature_state(arm)["bones"]["Bone"]) and entry.STARTER_KEY in arm,
            bones=[b.name for b in arm.bones])
    T.check("kit things: no group left", not body.vertex_groups, groups=[g.name for g in body.vertex_groups])
    T.check("kit things: the kit's empty collection goes, the artist's stays",
            "Kit" not in arm.collections_all and "Mine" in arm.collections_all)


@T.section
def baseline_weights():
    """a hand-made armature that skins the mesh already: the weights of its bones come back as they were recorded"""
    body = S.open_body()
    rig = S.hand_made_rig()
    bpy.ops.object.mode_set(mode='OBJECT')
    g = body.vertex_groups.new(name="tail_of_my_own")
    g.add(list(range(50)), 0.75, 'REPLACE')
    before = object_state(body)["weights"]
    restore.baseline(bpy.context, rig)
    g.add(list(range(20)), 0.1, 'REPLACE')          # as a bind scales them down
    g.remove(list(range(20, 30)))
    g.add([60], 0.5, 'REPLACE')
    restore.to_baseline(bpy.context, rig)
    T.check("baseline weights: as recorded", object_state(body)["weights"] == before)


if __name__ == "__main__":
    T.main("test_restore")
