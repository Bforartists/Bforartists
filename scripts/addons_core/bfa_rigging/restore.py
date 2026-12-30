# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
A build that fails leaves the scene as it was, and says so in a sentence.

A build touches several things in turn: it can make an armature, add bones, collections, custom properties and drivers
to an armature that exists, parent a mesh, add a modifier and vertex groups and rewrite weights. It runs inside an
operator that returns CANCELLED on failure, so no undo step holds the half-made rest and Ctrl+Z cannot take it out.
Snapshot() records what a build may touch before the first change and restore() puts it back.

This is the one way back for the whole add-on. Snapshot puts back a build, an Apply or a Remove that failed; it takes no
undo step while the caller holds the steps (holding()). baseline() / to_baseline() is the same record kept in the file:
the armature and its meshes as they were before the FIRST asset, so that removing the last asset leaves nothing behind.

plain_error() is the other half: an exception out of numpy or out of Blender's own operators means nothing to an artist.
The traceback goes to the console, the report says what happened and what to do.
"""
import base64
import contextlib
import json
import traceback
import zlib

import bpy
import numpy as np
from bpy.app.translations import pgettext_n as n_, pgettext_rpt as rpt_
from mathutils import Matrix, Vector

_HELD = [0]
BASE = "bfa_rig_baseline"          # on the armature data


@contextlib.contextmanager
def holding():
    """inside: a restore takes no undo step of its own"""
    _HELD[0] += 1
    try:
        yield
    finally:
        _HELD[0] -= 1


GENERIC = n_("the asset could not be built here and nothing was changed. Try another spot on the limb, or apply "
             "the mesh's modifiers first (details in the system console)")


def plain_error(ex):
    """the text for the report: our own refusals are sentences already (RuntimeError, one line, not one of Blender's
    "Error: ..."), everything else is replaced by the generic sentence, with the traceback printed. So is the traceback
    of an error that one of our sentences stands for"""
    text = str(ex).strip()
    if type(ex) is RuntimeError and text and "\n" not in text and not text.startswith("Error:"):
        if ex.__cause__ is not None:
            traceback.print_exception(ex.__cause__)
        return text
    traceback.print_exception(type(ex), ex, ex.__traceback__)
    return rpt_(GENERIC)


CHANNELS = ("location", "rotation_quaternion", "rotation_axis_angle", "rotation_euler", "scale")


class Fresh(set):
    """names of the bones that start from their rest pose after a Build; `posed` = the bones that had a pose before it
    """
    posed = frozenset()


@contextlib.contextmanager
def at_rest(rig):
    """the armature stands in its rest pose while assets are built into it. The pole angle is searched by posing the
    leg's IK and comparing it with the rest bones, and pieces are hung on bones where they stand: on a posed armature
    the search found a wrong angle (a posed leg whose bend was changed came out up to 180 degrees twisted) and pieces
    kept the pose for good. What moves bones from outside the pose is held back too: the action, the NLA and constraints
    to other objects. X-Axis Mirror is off meanwhile: with it every bone written also moves and rolls its twin, so of a
    pair the side built first was turned over after its pole angle was found. Yields a set: the pose of the bones named
    in it is not put back (they stand elsewhere now, so the old channels mean nothing there). After an error every pose
    comes back."""
    if rig is None:
        yield Fresh()
        return
    name, stay = rig.name, Fresh()
    was = {b.name: {c: tuple(getattr(b, c)) for c in CHANNELS} for b in rig.pose.bones}
    stay.posed = frozenset(b.name for b in rig.pose.bones
                           if any(abs(x - (i == j)) > 1e-5
                                  for i, row in enumerate(b.matrix_basis) for j, x in enumerate(row)))
    away = [(b.name, c.name) for b in rig.pose.bones for c in b.constraints
            if not c.mute and getattr(c, "target", None) not in (None, rig)]
    ad, held = rig.animation_data, None
    if ad is not None and not ad.use_tweak_mode:          # in tweak mode the action cannot be changed
        held = (ad.action, ad.action_slot, ad.use_nla)
        ad.action, ad.use_nla = None, False
    for b, c in away:
        rig.pose.bones[b].constraints[c].mute = True
    mirrored, rig.data.use_mirror_x = rig.data.use_mirror_x, False
    for b in rig.pose.bones:
        b.location, b.scale = (0, 0, 0), (1, 1, 1)
        b.rotation_quaternion, b.rotation_axis_angle, b.rotation_euler = (1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0)
    bpy.context.view_layer.update()
    try:
        yield stay
    except Exception:
        stay.clear()
        raise
    finally:
        rig = bpy.data.objects.get(name)
        if rig is not None:
            rig.data.use_mirror_x = mirrored
            for b, c in away:
                if b in rig.pose.bones and c in rig.pose.bones[b].constraints:
                    rig.pose.bones[b].constraints[c].mute = False
            for b, chans in was.items():
                if b in rig.pose.bones and b not in stay:
                    for c, v in chans.items():
                        setattr(rig.pose.bones[b], c, v)
            if held is not None and rig.animation_data is not None:
                rig.animation_data.action = held[0]
                if held[0] is not None and held[1] is not None:
                    rig.animation_data.action_slot = held[1]
                rig.animation_data.use_nla = held[2]
            bpy.context.view_layer.update()


def _drivers(ob):
    ad = ob.animation_data
    return {(f.data_path, f.array_index) for f in ad.drivers} if ad else set()


def _weights(mesh):
    """per vertex the (group name, weight) pairs, exactly: a vertex that is in a group with weight 0 stays in it"""
    names = [g.name for g in mesh.vertex_groups]
    return [tuple((names[g.group], g.weight) for g in v.groups) for v in mesh.data.vertices]


def _restore_weights(mesh, snap):
    now = _weights(mesh)
    for i, (was, is_) in enumerate(zip(snap, now)):
        if sorted(was) == sorted(is_):
            continue
        keep = {n for n, _w in was}
        for n, _w in is_:
            if n not in keep:
                mesh.vertex_groups[n].remove([i])
        for n, w in was:
            mesh.vertex_groups[n].add([i], w, 'REPLACE')


def _own(o):
    """what flat_attach changes of a piece besides parent and groups: its mesh data (a cut drawing gets a copy) and
    muted constraints"""
    mesh = o.type == 'MESH'
    return dict(data=o.data.name if mesh else None, fake=o.data.use_fake_user if mesh else False,
                muted={c.name: c.mute for c in o.constraints})


def _give_back_own(o, rec):
    if rec.get("data") and o.data.name != rec["data"] and rec["data"] in bpy.data.meshes:
        cut = o.data
        o.data = bpy.data.meshes[rec["data"]]
        o.data.use_fake_user = rec["fake"]
        if cut.users == 0:
            bpy.data.meshes.remove(cut)
    for c in o.constraints:
        if c.name in rec.get("muted", {}):
            c.mute = rec["muted"][c.name]


class Snapshot:
    def __init__(self, context, state, opts):
        tube = state.get("tube") or {}
        self.mode = context.mode
        self.edit_objects = [o.name for o in context.objects_in_mode] if context.mode == 'EDIT_ARMATURE' else []
        for name in self.edit_objects:          # the copy below must hold the edit bones as they are now
            bpy.data.objects[name].update_from_editmode()
        # part of the bone selection is kept on the object: the copy of the data below does not hold all of it
        self.bones_selected = {name: {b.name: (b.select, b.select_head, b.select_tail)
                                      for b in bpy.data.objects[name].data.edit_bones} for name in self.edit_objects}
        self.active = context.view_layer.objects.active.name if context.view_layer.objects.active else None
        self.selected = [o.name for o in context.view_layer.objects if o.select_get()]

        # armatures that can be built into: the socket's, the one that deforms the mesh, the one being edited
        rigs = set(self.edit_objects)
        rigs.update(s["armature"] for s in state.get("sockets") or ())
        if state.get("attach"):
            rigs.add(state["attach"]["rig"])
        self.rigs = []
        for name in rigs:
            ob = bpy.data.objects.get(name)
            if ob is None or ob.type != 'ARMATURE':
                continue
            self.rigs.append(dict(name=name, data_name=ob.data.name, backup=ob.data.copy(), drivers=_drivers(ob),
                                  animated=ob.animation_data is not None,
                                  in_front=ob.show_in_front,
                                  constraints={pb.name: [c.name for c in pb.constraints] for pb in ob.pose.bones},
                                  # moved when a built asset is adjusted
                                  poles={(pb.name, c.name): c.pole_angle
                                         for pb in ob.pose.bones for c in pb.constraints if c.type == 'IK'}))

        # meshes: parent, modifiers and group names of every one (a flat character's pieces are parented too); the
        # weights of the ones that are skinned, and only when they have groups that could be overwritten
        weighed = set()
        for o in [tube.get("obj")] + list(tube.get("objs") or ()):
            if o is not None:
                weighed.add(o.name)
        self.objects = {}
        for o in bpy.data.objects:
            if o.type == 'ARMATURE':
                continue
            rec = dict(parent=o.parent.name if o.parent else None, parent_type=o.parent_type, parent_bone=o.parent_bone,
                       # not the world matrix: on an object with constraints that one holds what they add
                       inverse=o.matrix_parent_inverse.copy(), basis=o.matrix_basis.copy(),
                       modifiers=[m.name for m in o.modifiers],
                       groups=[g.name for g in o.vertex_groups] if o.type == 'MESH' else [], weights=None,
                       active_group=o.vertex_groups.active_index if o.type == 'MESH' else -1, **_own(o))
            if o.type == 'MESH' and o.name in weighed and len(o.vertex_groups):
                rec["weights"] = _weights(o)
            self.objects[o.name] = rec
        # last: the backups above are data of their own and must count as old
        self.ids = {kind: {i.name for i in getattr(bpy.data, kind)} for kind in ("objects", "armatures", "meshes")}

    def restore(self, context):
        """put everything back. Takes an undo step (needed after the armature data was swapped, or the next Ctrl+Z
        crashes) unless the caller holds the steps"""
        if context.view_layer.objects.active is not None and context.view_layer.objects.active.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        # an armature can still be in Edit Mode without being the active one; its data cannot be swapped then (below)
        for r in self.rigs:
            ob = bpy.data.objects.get(r["name"])
            if ob is not None and ob.mode != 'OBJECT':
                context.view_layer.objects.active = ob
                bpy.ops.object.mode_set(mode='OBJECT')
        for name, rec in self.objects.items():
            o = bpy.data.objects.get(name)
            if o is None:
                continue
            for m in [m for m in o.modifiers if m.name not in rec["modifiers"]]:
                o.modifiers.remove(m)
            _give_back_own(o, rec)
            if o.type == 'MESH':
                for g in [g for g in o.vertex_groups if g.name not in rec["groups"]]:
                    o.vertex_groups.remove(g)
                if rec["weights"] is not None:
                    _restore_weights(o, rec["weights"])
                if o.vertex_groups.active_index != rec["active_group"] >= 0:
                    o.vertex_groups.active_index = rec["active_group"]
            parent = bpy.data.objects.get(rec["parent"]) if rec["parent"] else None
            if o.parent != parent or o.parent_type != rec["parent_type"] or o.parent_bone != rec["parent_bone"]:
                o.parent = parent
                if parent is not None:
                    o.parent_type = rec["parent_type"]
                    o.parent_bone = rec["parent_bone"]
                o.matrix_parent_inverse = rec["inverse"]
                o.matrix_basis = rec["basis"]
        for r in self.rigs:
            ob = bpy.data.objects.get(r["name"])
            if ob is None:
                continue
            if ob.animation_data:
                for f in [f for f in ob.animation_data.drivers if (f.data_path, f.array_index) not in r["drivers"]]:
                    ob.animation_data.drivers.remove(f)
                if not r["animated"]:
                    ob.animation_data_clear()
            used = ob.data
            used.user_remap(r["backup"])          # the armature data as it was: bones, parents, collections, properties
            # not swapped: removing the data would delete the artist's armature object with it
            if ob.data == used:
                bpy.data.armatures.remove(r["backup"])
                r["backup"] = None
                continue
            bpy.data.armatures.remove(used)
            r["backup"].name = r["data_name"]
            r["backup"] = None
            ob.show_in_front = r["in_front"]
        for name in {o.name for o in bpy.data.objects} - self.ids["objects"]:
            bpy.data.objects.remove(bpy.data.objects[name])
        for kind in ("armatures", "meshes"):
            coll = getattr(bpy.data, kind)
            for name in {i.name for i in coll} - self.ids[kind]:
                if name in coll and coll[name].users == 0:
                    coll.remove(coll[name])
        context.view_layer.update()
        for r in self.rigs:
            ob = bpy.data.objects.get(r["name"])
            if ob is None:
                continue
            for pb in ob.pose.bones:
                keep = r["constraints"].get(pb.name)
                if keep is not None:
                    for c in [c for c in pb.constraints if c.name not in keep]:
                        pb.constraints.remove(c)
                for c in pb.constraints:
                    if (pb.name, c.name) in r["poles"]:
                        c.pole_angle = r["poles"][(pb.name, c.name)]
        for o in context.view_layer.objects:
            o.select_set(o.name in self.selected)
        if self.active and self.active in context.view_layer.objects:
            context.view_layer.objects.active = context.view_layer.objects[self.active]
        if self.rigs and not _HELD[0]:
            # an undo step that knows the swapped armature data, made in Object Mode so that it holds the whole file.
            # Without it the next Ctrl+Z reuses the armature object with a pointer to data it does not know and
            # Bforartists crashes. The price: the first Ctrl+Z after a failed drop changes nothing, the second takes
            # back the artist's last step.
            bpy.ops.ed.undo_push(message="Armature Asset (not built)")
        if self.edit_objects:
            for name in self.edit_objects:
                if name in context.view_layer.objects:
                    context.view_layer.objects[name].select_set(True)
            bpy.ops.object.mode_set(mode='EDIT')
            for name, bones in self.bones_selected.items():
                ob = bpy.data.objects.get(name)
                for b in ob.data.edit_bones if ob is not None else ():
                    b.select, b.select_head, b.select_tail = bones.get(b.name, (False, False, False))
        elif self.mode == 'POSE':
            active = context.view_layer.objects.active
            if active is not None and active.type == 'ARMATURE':
                bpy.ops.object.mode_set(mode='POSE')

    def discard(self):
        for r in self.rigs:
            if r["backup"] is not None:
                bpy.data.armatures.remove(r["backup"])
                r["backup"] = None


# --------------------------------------------------------------------------------------------- weights taken (Remove)
# A bind scales the weights around the new bones down. Nothing else gives them back when an asset is removed while
# others stay (the arm would stand still when the spine moves), and the last Remove would put the weights of the first
# day back over what the artist painted since. So every asset remembers the difference it made
TOOK = "bfa_rig_took"          # on the asset's collection


def rig_weights(rig, o, skip=()):
    """{bone name: weight per vertex} of the armature's deforming bones"""
    bones = rig.data.bones
    names = {g.index: g.name for g in o.vertex_groups
             if g.name in bones and bones[g.name].use_deform and g.name not in skip}
    out = {k: np.zeros(len(o.data.vertices), np.float32) for k in names.values()}
    for v in o.data.vertices:
        for g in v.groups:
            if g.group in names:
                out[names[g.group]][v.index] = g.weight
    return out


def skinned_to(rig):
    return [o for o in bpy.data.objects
            if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)]


def _bones_of(coll):
    return set(json.loads(coll.get("bfa_rigging_bones", "[]")))


def _took(coll):
    """{mesh: {bone: difference per vertex}}"""
    out = {}
    for name, rec in json.loads(coll.get(TOOK, "{}")).items():
        out[name] = {}
        for bone, (at, d) in rec["d"].items():
            a = np.zeros(rec["n"], np.float32)
            a[_unpack(at).astype(np.int64)] = _unpack(d)
            out[name][bone] = a
    return out


def _store(coll, took):
    rec = {}
    for name, d in took.items():
        d = {b: (np.nonzero(np.abs(a) > 1e-5)[0], a) for b, a in d.items()}
        if any(len(at) for at, _a in d.values()):
            # float32 holds an index exactly up to 16 million
            packed = {b: (_pack(at), _pack(a[at])) for b, (at, a) in d.items() if len(at)}
            rec[name] = dict(n=len(next(iter(d.values()))[1]), d=packed)
    if rec:
        coll[TOOK] = json.dumps(rec, separators=(",", ":"))
    elif TOOK in coll:
        del coll[TOOK]


def note_taken(rig, coll, before):
    """after a bind: before = {mesh name: rig_weights before it}"""
    from . import build
    own, took = _bones_of(coll) | {b.name for b in rig.data.bones if build.is_hold(b.name)}, _took(coll)
    for name, was in before.items():
        o = bpy.data.objects.get(name)
        now = rig_weights(rig, o, own)
        rec = took.setdefault(name, {})
        for b in (set(was) | set(now)) - own:
            zero = np.zeros(len(o.data.vertices), np.float32)
            rec[b] = rec.get(b, zero) + was.get(b, zero) - now.get(b, zero)
    _store(coll, took)


def give_back(rig, coll):
    """before an asset goes: the weights it took go back to the bones they came from. What another asset holds at a
    vertex stays with it, and is owed from then on by that one"""
    from . import build
    own, took = _bones_of(coll), _took(coll)
    others = [c for c in rig.data.collections_all
              if c != coll and "bfa_rigging_anchors" in c and "bfa_rigging_bones" in c]
    owed = {c.name: _took(c) for c in others}
    base = json.loads(rig.data.get(BASE, "{}")).get("meshes", {})
    for o in skinned_to(rig):
        n, now = len(o.data.vertices), rig_weights(rig, o)
        was_whole = sum(now.values(), np.zeros(n)) > 0.99
        rest = {b: a for b, a in now.items() if b not in own and not build.is_hold(b)}
        new = {b: a.copy() for b, a in rest.items()}
        back = {b: d for b, d in took.get(o.name, {}).items() if len(d) == n and b not in own and b in rig.data.bones}
        for b, d in back.items():
            new[b] = np.maximum(new.get(b, np.zeros(n, np.float32)) + np.minimum(d, 0.0), 0.0)
        theirs = {c.name: sum((a for b, a in rest.items() if b in _bones_of(c)), np.zeros(n)) for c in others}
        held = sum(theirs.values(), np.zeros(n))
        gain = sum((np.maximum(d, 0.0) for d in back.values()), np.zeros(n))
        room = np.where(held > 1e-4, np.clip(1.0 - sum(new.values(), np.zeros(n)), 0.0, None), np.inf)
        share = np.minimum(1.0, room / np.maximum(gain, 1e-9))
        for b, d in back.items():
            new[b] = new[b] + np.maximum(d, 0.0) * share
            left = np.maximum(d, 0.0) * (1.0 - share)
            for c in others:
                here = (theirs[c.name] > 1e-4) & (left > 1e-5)
                rec = owed[c.name].setdefault(o.name, {})
                rec[b] = rec.get(b, np.zeros(n, np.float32)) + np.where(here, left, 0.0)
                left = np.where(here, 0.0, left)
        # what still is short on a mesh the artist skinned (an asset had moved weight onto the bones that go) goes to
        # the armature's own bones, as they had it
        skin = {b: np.maximum(_unpack(w), 0.0) for b, w in base.get(o.name, {}).get("weights", {}).items()
                if b in rig.data.bones}
        if skin and all(len(w) == n for w in skin.values()):
            short = np.clip(np.minimum(sum(now.values(), np.zeros(n)), 1.0) - sum(new.values(), np.zeros(n)), 0.0, None)
            whole = np.maximum(sum(skin.values(), np.zeros(n)), 1e-9)
            for b, w in skin.items():
                new[b] = new.get(b, np.zeros(n)) + short * w / whole
        for b, a in new.items():
            at = np.nonzero(np.abs(a - rest.get(b, np.zeros(n))) > 1e-6)[0]
            if len(at):
                build._write_group(o, b, at, a[at])
        # only the kit skins this mesh: what nobody holds now stands still, as after a first Build
        if others and not base.get(o.name, {}).get("weights"):
            free = np.clip(1.0 - sum(new.values(), np.zeros(n)), 0.0, 1.0)
            held_now = now.get(build.hold_of(rig.data), np.zeros(n))
            at = np.nonzero(was_whole & (np.abs(free - held_now) > 1e-4))[0]
            if len(at):          # the hold bone is made only when there is something for it to hold
                build._write_group(o, build.ensure_hold(rig, {g.name for g in o.vertex_groups}), at, free[at])
    for c in others:
        for rec in owed[c.name].values():
            for b in own & set(rec):
                del rec[b]
        _store(c, owed[c.name])


# --------------------------------------------------------------------------------------------- before the first asset
def _pack(a):
    return base64.b64encode(zlib.compress(np.asarray(a, np.float32).tobytes())).decode("ascii")


def _unpack(s):
    return np.frombuffer(zlib.decompress(base64.b64decode(s)), np.float32)


_CHANNELS = ("location", "rotation_euler", "rotation_quaternion", "rotation_axis_angle", "scale")


# an object let go lies where it was when no corner of it is off by more than this share of the largest object let go
OWN_NUMBERS = 2.5e-4


def _channels(o):
    return [list(getattr(o, n)) for n in _CHANNELS]


def _own_numbers(context, let_go):
    """letting go of a bone or a parent keeps an object in its place through its matrix, which leaves a rounding (and
    what the IK solve is off by at rest) in its location, rotation and scale, turns a mirrored scale into another one
    and misses a parent by vertices: an object nobody has moved gets exactly its own numbers back. Places are compared,
    not numbers, and by the size of the objects. let_go: [(object, its world matrix before it was let go, its channels
    before the first asset)]"""
    def put(o, channels):
        for n, value in zip(_CHANNELS, channels):
            setattr(o, n, value)

    near = OWN_NUMBERS * max((max(o.dimensions) for o, _world, _was in let_go), default=0.0)
    kept = [_channels(o) for o, _world, _was in let_go]
    for o, _world, was in let_go:
        put(o, was)
    context.view_layer.update()
    for (o, world, _was), now in zip(let_go, kept):
        if max((world @ Vector(c) - o.matrix_world @ Vector(c)).length for c in o.bound_box) > near:
            put(o, now)          # the artist has moved it since


def baseline(context, rig):
    """call before anything is built into `rig`: recorded once, while the armature has no asset"""
    arm = rig.data
    if BASE in arm or any("bfa_rigging_anchors" in c for c in arm.collections_all):
        return
    if rig.mode == 'EDIT':
        rig.update_from_editmode()
    deform = {b.name for b in arm.bones if b.use_deform}
    meshes = {}
    for o in bpy.data.objects:
        if o.type != 'MESH':
            continue
        rec = dict(parent=o.parent.name if o.parent else None, parent_type=o.parent_type, parent_bone=o.parent_bone,
                   inverse=[list(r) for r in o.matrix_parent_inverse],
                   modifiers=[m.name for m in o.modifiers], groups=[g.name for g in o.vertex_groups],
                   channels=_channels(o), **_own(o))
        # the weights of groups a bind may touch: the ones named like a deforming bone this armature has already (a
        # hand-made armature that skins the mesh)
        keep = [g for g in o.vertex_groups if g.name in deform]
        if keep:
            w = np.full((len(keep), len(o.data.vertices)), -1.0, np.float32)
            column = {g.index: k for k, g in enumerate(keep)}
            for v in o.data.vertices:
                for g in v.groups:
                    if g.group in column:
                        w[column[g.group], v.index] = g.weight
            rec["weights"] = {g.name: _pack(w[k]) for k, g in enumerate(keep)}
        meshes[o.name] = rec
    record = dict(bones=[b.name for b in arm.bones], colls=[c.name for c in arm.collections_all],
                  props=list(arm.keys()),
                  object_props=list(rig.keys()), in_front=rig.show_in_front, starter=arm.get("bfa_rigging_starter"),
                  meshes=meshes)
    arm[BASE] = json.dumps(record, separators=(",", ":"))


def absorb(rig):
    """before a Build or a Remove: a weight on the armature's own bones that is not the one the kit left there was
    painted by the artist since: it goes into the record, so that the last Remove does not put the old one back over it
    """
    arm = rig.data
    base = json.loads(arm.get(BASE, "{}"))
    for name, rec in base.get("meshes", {}).items():
        o, left = bpy.data.objects.get(name), rec.pop("left", None)
        if o is None or not left:
            continue
        now = rig_weights(rig, o)
        for g, packed in rec["weights"].items():
            w = _unpack(packed)
            if g in left and g in now and len(w) == len(now[g]):
                rec["weights"][g] = _pack(np.where(np.abs(now[g] - _unpack(left[g])) > 0.01, now[g], w))
    if base:
        arm[BASE] = json.dumps(base, separators=(",", ":"))


def note_left(rig):
    """after a Build or a Remove: the weights the kit leaves on the armature's own bones (see absorb)"""
    arm = rig.data
    base = json.loads(arm.get(BASE, "{}"))
    for name, rec in base.get("meshes", {}).items():
        o = bpy.data.objects.get(name)
        if o is not None and rec.get("weights"):
            now = rig_weights(rig, o)
            rec["left"] = {g: _pack(now[g]) for g in rec["weights"] if g in now}
    if base:
        arm[BASE] = json.dumps(base, separators=(",", ":"))


def note_made(rig, before):
    """after a Build: which vertex groups the builds have added to each mesh since the baseline (a bind also makes one
    for a bone that was there before, such as a hand-made one), so that the last Remove takes exactly those. and which
    parent, mesh data and muted constraints are the Build's own doing (before = Snapshot.objects): Remove took the
    artist's later ones back too"""
    arm = rig.data
    if BASE not in arm:
        return
    base = json.loads(arm[BASE])
    for name, rec in base["meshes"].items():
        o = bpy.data.objects.get(name)
        if o is not None:
            had = before.get(name, rec)["groups"]
            new = {g.name for g in o.vertex_groups if g.name not in rec["groups"] and g.name not in had}
            rec["made"] = sorted(set(rec.get("made", [])) | new)
            was = before.get(name)
            if was is not None:
                if (o.parent.name if o.parent else None, o.parent_bone) != (was["parent"], was["parent_bone"]):
                    rec["kit_parent"] = [o.parent.name if o.parent else None, o.parent_bone]
                if o.data.name != was["data"]:
                    rec["kit_data"] = o.data.name
                muted = {c.name for c in o.constraints if c.mute != was["muted"].get(c.name, c.mute)}
                rec["kit_muted"] = sorted(set(rec.get("kit_muted", [])) | muted)
    arm[BASE] = json.dumps(base, separators=(",", ":"))


def to_baseline(context, rig):
    """the last asset is gone: take away what the kit added around the assets (hold bone, empty collections, vertex
    groups, modifiers, parenting, properties). What the artist made since (own bones, groups with other names) stays.
    Object Mode on return"""
    arm = rig.data
    if BASE not in arm:
        return False
    from . import build as build_part
    base = json.loads(arm[BASE])
    if context.object is not None and context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    ours = {b.name for b in arm.bones if build_part.is_hold(b.name)} - set(base["bones"])
    starter = json.loads(base["starter"]) if base.get("starter") else None
    context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    ebs = arm.edit_bones
    for n in ours:
        if n in ebs and not ebs[n].children:
            ebs.remove(ebs[n])
    if starter is not None and not len(ebs):          # the starter bone the first build took away
        eb = ebs.new(starter["name"])
        eb.head, eb.tail, eb.roll, eb.use_deform = starter["head"], starter["tail"], starter["roll"], False
    bpy.ops.object.mode_set(mode='OBJECT')
    let_go = []
    for name, rec in base["meshes"].items():
        o = bpy.data.objects.get(name)
        if o is None:
            continue
        _give_back_own(o, dict(data=rec.get("data") if rec.get("kit_data") == o.data.name else None,
                               fake=rec.get("fake", False),
                               muted={k: v for k, v in rec.get("muted", {}).items() if k in rec.get("kit_muted", ())}))
        holds = any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)
        ours_mods = [m for m in o.modifiers if m.type == 'ARMATURE' and m.object == rig
                     and m.name not in rec["modifiers"]]
        for m in ours_mods:
            o.modifiers.remove(m)
        ours, stands = rec.get("kit_parent"), o.matrix_world.copy()
        # let go already when its bone was removed: then it has no parent now
        if (ours is not None and rec["parent"] != (o.parent.name if o.parent else None)
                and (o.parent is None or [o.parent.name, o.parent_bone] == ours)):
            old = bpy.data.objects.get(rec["parent"]) if rec["parent"] else None
            o.parent = old
            if old is not None:
                o.parent_type, o.parent_bone = rec["parent_type"], rec["parent_bone"]
                o.matrix_parent_inverse = Matrix(rec["inverse"])
            o.matrix_world = stands
        if ours is not None and rec.get("channels") is not None:
            let_go.append((o, stands, rec["channels"]))
        # another armature that deforms the mesh has its groups there too (made since this one's record): they are its
        others = {b.name for m in o.modifiers if m.type == 'ARMATURE' and m.object not in (None, rig)
                  for b in m.object.data.bones if b.use_deform}
        # the record covers every mesh of the file: on one this armature does not deform, a group named like the kit's
        # is the kit's only when it is noted as made (records of earlier versions have no such list)
        kit_groups = [g for g in o.vertex_groups if g.name not in rec["groups"] and g.name not in others
                      and (g.name.startswith("DEF-") and (holds or "made" not in rec)
                           or g.name in rec.get("made", ()))]
        for g in kit_groups:
            o.vertex_groups.remove(g)
        for gname, packed in rec.get("weights", {}).items():
            g, w = o.vertex_groups.get(gname), _unpack(packed)
            if g is None or g.lock_weight or len(w) != len(o.data.vertices):
                continue
            now = np.full(len(w), -1.0, np.float32)
            for v in o.data.vertices:
                for e in v.groups:
                    if e.group == g.index:
                        now[v.index] = e.weight
            # what the artist painted since is in the record (absorb)
            for i in np.nonzero(now != w)[0].tolist():
                if w[i] >= 0.0:
                    g.add([i], float(w[i]), 'REPLACE')
                else:
                    g.remove([i])
    _own_numbers(context, let_go)
    for c in [c for c in arm.collections_all if c.name not in base["colls"]][::-1]:
        # the artist's own empty ones stay
        if build_part.made_by_kit(arm, c) and not len(c.bones) and not len(c.children):
            arm.collections.remove(c)
    for k in [k for k in arm.keys() if k.startswith("bfa_rig") and k not in base["props"] and k != BASE]:
        del arm[k]
    if starter is not None and "bfa_rigging_starter" not in arm and starter["name"] in arm.bones:
        arm["bfa_rigging_starter"] = base["starter"]
    for k in [k for k in rig.keys()
              if k.startswith("bfa_rig") and k not in base["object_props"] and k != "bfa_rig_waiting"]:
        del rig[k]
    rig.show_in_front = base["in_front"]
    _hand_on(rig, base["meshes"])
    del arm[BASE]
    return True


def _hand_on(rig, meshes):
    """an armature built after this one took the mesh from under it, so its record names this one as the parent from
    before. With this one's assets gone, what was before this one is what counts: else the last Remove would leave the
    mesh parented to an armature with nothing in it. Only where a Build made this one the parent: a mesh the artist
    parented to it comes back to it. A record that names the other armature as the parent from before is the later one
    of the two (this one took the name of a deleted armature): nothing to hand on"""
    keys = ("parent", "parent_type", "parent_bone", "inverse", "channels")
    for other in bpy.data.objects:
        if other == rig or other.type != 'ARMATURE' or BASE not in other.data:
            continue
        base = json.loads(other.data[BASE])
        handed = [(rec, meshes[name]) for name, rec in base["meshes"].items()
                  if name in meshes and rec["parent"] == rig.name and meshes[name]["parent"] != other.name
                  and (meshes[name].get("kit_parent") or [None])[0] == rig.name]
        for rec, mine in handed:
            rec.update({k: mine[k] for k in keys if k in mine})
        if handed:
            other.data[BASE] = json.dumps(base, separators=(",", ":"))
