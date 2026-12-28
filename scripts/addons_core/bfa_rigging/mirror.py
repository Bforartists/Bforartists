# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
The armature's own X-Axis Mirror option applied to armature assets, and removing a built asset. So far only the removal
is here: the mirroring functions say that there is no other side.
"""
import json

import bpy

from . import adjust as A
from . import attach
from . import build as build_part
from . import drop


# BFA - slice 8 (#7201): the mirroring functions from on() to pair_built() are inert until then
def on():
    return False


def twin_of(_p):
    return None


def partner_for(_context, _rig, _p):
    return None, ""


def follow(_p, _name):
    pass


def pair_built(_rig):
    pass


def centre_of(_rig, _model):
    return 0.0


def model_middle(_rig, _meshes, _pts):
    return 0.0


def reflect(_rig, pos, _centre=0.0):
    return pos


# --------------------------------------------------------------------------------------------- removing a built asset
def remove_built(context, rig, coll_names):
    """_remove_built all or nothing (restore.py); with the last asset gone the armature and its meshes are as before
    the first one"""
    from . import restore
    meshes = [o for o in bpy.data.objects
              if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)]
    snap = restore.Snapshot(context, dict(attach=dict(rig=rig.name), tube=dict(objs=meshes)), {})
    try:
        with restore.holding():
            restore.absorb(rig)
            done = _remove_built(context, rig, coll_names)
            if A.asset_colls(rig):
                restore.note_left(rig)
            if done and not A.asset_colls(rig):
                edit = context.mode == 'EDIT_ARMATURE'
                others = [o.name for o in context.objects_in_mode if o != rig] if edit else []
                restore.to_baseline(context, rig)
                if edit:
                    from . import entry
                    entry.back_to_edit(context, rig, [], others=others)
    except Exception:
        snap.restore(context)
        raise
    snap.discard()
    return done


def _remove_built(context, rig, coll_names):
    """takes built assets out of the armature: their bones, collections, drivers and vertex groups; objects parented to
    those bones let go and stay where they are. Bones of other assets that hung from them hang from the next bone up.
    -> labels removed. The caller's operator makes it one undo step."""
    from . import restore
    edit = context.mode == 'EDIT_ARMATURE'
    others = [o.name for o in context.objects_in_mode if o != rig] if edit else []
    if rig.mode == 'EDIT':
        rig.update_from_editmode()
    if context.object is not None and context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    done = []
    for name in coll_names:
        coll = rig.data.collections_all.get(name)
        if coll is None:
            continue
        bones = [b for b in json.loads(coll.get("bfa_rigging_bones", "[]")) if b in rig.data.bones]
        deform = [b for b in bones if rig.data.bones[b].use_deform]
        # the collections this asset filled
        held = {c.name for b in bones for c in rig.data.bones[b].collections}
        restore.give_back(rig, coll)
        for o, _b in attach.release_children(rig, bones):
            mw = o.matrix_world.copy()
            o.parent, o.parent_type = None, 'OBJECT'
            o.matrix_world = mw
        for o in bpy.data.objects:
            if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers):
                for g in [o.vertex_groups.get(n) for n in deform]:
                    if g is not None:
                        o.vertex_groups.remove(g)
        context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode='EDIT')
        ebs = rig.data.edit_bones
        gone = set(bones)
        for eb in ebs:
            par = eb.parent
            while par is not None and par.name in gone:
                par = par.parent
            if eb.name not in gone and par is not eb.parent:
                eb.use_connect = False
                eb.parent = par
        for n in bones:
            if n in ebs:
                ebs.remove(ebs[n])
        bpy.ops.object.mode_set(mode='OBJECT')
        if rig.animation_data:
            drivers = rig.animation_data.drivers
            for fc in [f for f in drivers if any(('"%s"' % n) in f.data_path for n in bones)]:
                drivers.remove(fc)
        build_part.remove_part_collection(rig.data, coll)
        build_part.remove_emptied(rig.data, held, json.loads(rig.data.get(restore.BASE, "{}")).get("colls", ()))
        done.append(name)
    if done and not A.asset_colls(rig) and restore.BASE not in rig.data and rig.data.get("bfa_rig_prov") == "kit":
        # built by an earlier version, so there is no record to go back to: the kit's tags and the trunk's middle and
        # top that drops remember go with the last asset
        for k in ("bfa_rig_version", "bfa_rig_prov", "bfa_rig_source", "bfa_rig_body", "bfa_rigging_kit",
                  "bfa_rig_trunk_xc", "bfa_rig_trunk_zc"):
            if k in rig.data:
                del rig.data[k]
    drop.LAST_BUILT.clear()
    if edit:
        from . import entry
        context.view_layer.objects.active = rig
        entry.back_to_edit(context, rig, [], others=others)
    return done
