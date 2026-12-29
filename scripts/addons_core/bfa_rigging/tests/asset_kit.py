# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Shared by the tests of Make Armature Asset (#7201): an armature of the artist's own, its asset details, and a picture of
the scene as the artist and the file know it. Not a test by itself.
"""

import json

import kit_tool as kit
from kit_tool import A, Vector, bpy, drop

from bfa_rigging import asset_details as P, states, guided_steps as W

OTHER = (("other", (0, 0, 0), (0, 0, 0.3)), ("other2", (0, 0, 0.3), (0, 0, 0.6)))


def props(x):
    out = {}
    for k in x.keys():
        v = x[k]
        out[k] = v.to_dict() if hasattr(v, "to_dict") else v.to_list() if hasattr(v, "to_list") else v
    return json.dumps(out, sort_keys=True, default=str)


def shot():
    """the scene as an artist and the file know it"""
    if bpy.context.edit_object:
        bpy.context.edit_object.update_from_editmode()
    objects = bpy.context.view_layer.objects
    out = dict(mode=bpy.context.mode, active=getattr(objects.active, "name", None),
               tool=kit.tool()._tool_idname(bpy.context.workspace),
               selected=sorted(o.name for o in objects if o.select_get()),
               hidden=sorted(o.name for o in bpy.data.objects if o.hide_viewport))
    for name in ("actions", "collections", "meshes", "armatures", "objects"):
        out["all " + name] = sorted(i.name for i in getattr(bpy.data, name))
    for o in bpy.data.objects:
        d = dict(parent=(o.parent.name if o.parent else None, o.parent_type, o.parent_bone),
                 world=[round(x, 5) for r in o.matrix_world for x in r],
                 mods=[(m.name, m.type, getattr(getattr(m, "object", None), "name", None)) for m in o.modifiers],
                 cons=[(c.name, c.mute) for c in o.constraints], props=props(o))
        if o.type == 'MESH':
            d.update(mesh(o))
        if o.type == 'ARMATURE':
            d.update(armature(o))
        out["ob:" + o.name] = d
    return out


def mesh(o):
    names = [g.name for g in o.vertex_groups]
    weights = tuple((v.index, names[g.group], round(g.weight, 6))
                    for v in o.data.vertices for g in sorted(v.groups, key=lambda g: names[g.group]))
    return dict(data=o.data.name, groups=names, active_group=o.vertex_groups.active_index, weights=hash(weights))


def armature(o):
    edit = o.data.edit_bones if o.mode == 'EDIT' else ()
    colls, drafts = [], []
    for c in o.data.collections_all:
        colls.append((c.name, props({k: c[k] for k in c.keys() if k != "bfa_rigging_contract"})))
        drafts.append("bfa_rigging_contract " + props({k: c[k] for k in c.keys() if k == "bfa_rigging_contract"}))
    bones = sorted((b.name, b.parent.name if b.parent else None, tuple(round(x, 5) for x in b.head_local),
                    tuple(round(x, 5) for x in b.tail_local)) for b in o.data.bones)
    pose = sorted((b.name, tuple(round(x, 5) for x in b.location), tuple(c.name for c in b.constraints))
                  for b in o.pose.bones)
    return dict(bones=bones, bonesel=sorted(b.name for b in edit if b.select), colls=colls, drafts=drafts,
                active_bone=getattr(o.data.edit_bones.active, "name", None) if o.mode == 'EDIT' else None,
                dprops=props(o.data), pose=pose, drivers=len(o.animation_data.drivers) if o.animation_data else 0)


def differ(a, b):
    out = []
    for k in sorted(set(a) | set(b)):
        if a.get(k) != b.get(k):
            if isinstance(a.get(k), dict) and isinstance(b.get(k), dict):
                out += ["%s.%s: %s -> %s" % (k, j, str(a[k].get(j))[:90], str(b[k].get(j))[:90])
                        for j in a[k] if a[k].get(j) != b[k].get(j)]
            else:
                out.append("%s: %s -> %s" % (k, str(a.get(k))[:120], str(b.get(k))[:120]))
    return out


def fresh():
    kit.open_body3d()


def own(name="Own", x=1.0, z=1.43, extra=()):
    """a chain of three bones made by hand, selected, with the Make Armature Asset tool"""
    arm = bpy.data.armatures.new(name)
    ob = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(ob)
    if bpy.context.object is not None and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for o in bpy.context.view_layer.objects:
        o.select_set(o == ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    prev = None
    for n, h, t in (("a", (0.22, 0, z), (0.45, 0.02, z)), ("b", (0.45, 0.02, z),
                    (0.68, 0, z)), ("c", (0.68, 0, z), (0.82, 0, z))):
        e = arm.edit_bones.new(n)
        e.head, e.tail = h, t
        if prev:
            e.parent, e.use_connect = prev, True
        prev = e
    for n, h, t in extra:
        e = arm.edit_bones.new(n)
        e.head, e.tail = h, t
    for e in arm.edit_bones:
        e.select = e.select_head = e.select_tail = e.name in "abc"
    kit.tool().activate(bpy.context, kit.tool().MAKE_ID)
    return ob


def details():
    """Start, and past the guided steps where the add-on has them: the asset details with the first answers"""
    bpy.ops.bfa_rig.make_asset()
    if W.active():
        bpy.ops.bfa_rig.guided_leave()
    return P.active()


def entries(rig=None):
    return [(e["name"], e["state"], len(e["bones"])) for e in states.entries(rig or bpy.context.edit_object)]


def save(name=None):
    if name:
        P.PE["c"]["name"] = name
    r = bpy.ops.bfa_rig.asset_mark()          # it takes its own undo steps
    if P.active():
        P.end_session(bpy.context, quiet=True)
    return list(r)


def select_bones(names):
    for b in bpy.context.edit_object.data.edit_bones:
        b.select = b.select_head = b.select_tail = b.name in names
    bpy.context.edit_object.data.edit_bones.active = bpy.context.edit_object.data.edit_bones.get(
        names[0]) if names else None


def place(defn, x, z):
    """a drop of `defn` at x, z seen from the front"""
    rig = bpy.context.edit_object
    rig.update_from_editmode()
    st = kit.state(defn, defn["contract"]["variants"][0]["id"], Vector((x, -20.0, z)), Vector((0.0, 1.0, 0.0)))
    st["attach"] = None
    drop.prepare_build(bpy.context, st)
    kit.tool().sync(force=True)
    return A.add_new(bpy.context, st, defn)
