# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Refit a skinned, keyed arm without overwriting painted weights (#7201)."""

import json
import os
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy_extras.anim_utils
import kit_tool as kit
from kit_tool import A, Vector, bpy, check, section
from bfa_rigging import restore


def weights(mesh):
    return ({g.name: g.lock_weight for g in mesh.vertex_groups}, restore._weights(mesh))


def channels(action, slot):
    bag = bpy_extras.anim_utils.action_get_channelbag_for_slot(action, slot)
    return [(fc.data_path, fc.array_index, [tuple(k.co) for k in fc.keyframe_points]) for fc in bag.fcurves]


def refit_arm(keep):
    body = kit.open_body3d()
    rig = kit.new_armature()
    rig.data.use_mirror_x = False
    # Keeping refit weights must not change how the first Build binds a mesh.
    if hasattr(bpy.context.scene, "bfa_rig_preserve_refit_weights"):
        check("preserve refit weights is off by default",
              not bpy.context.scene.bfa_rig_preserve_refit_weights)
        bpy.context.scene.bfa_rig_preserve_refit_weights = keep
    arm, _note = kit.add("arm", "L")
    check("bind offered", arm.get("skin_info", {}).get("offered"))
    arm["skin"] = True
    if not check("initial Build", kit.build_op() == {'FINISHED'}):
        return
    rig = bpy.context.edit_object
    bpy.ops.object.mode_set(mode='OBJECT')
    rig = bpy.context.view_layer.objects.active
    coll = A.asset_colls(rig)[0]
    names = sorted(n for n in json.loads(coll["bfa_rigging_bones"]) if rig.data.bones[n].use_deform and body.vertex_groups.get(n))
    if not check("skin uses ordinary deform groups", len(names) >= 2):
        return
    group = body.vertex_groups[names[0]]
    indices = [v.index for v in body.data.vertices if any(g.group == group.index and g.weight > 0.1 for g in v.groups)]
    if not check("has weighted vertices to paint", len(indices) >= 4):
        return
    # Make sparse, distinctly hand-painted weights, including a stored zero.
    group.add(indices[:2], 0.173, 'REPLACE')
    group.add(indices[2:3], 0.0, 'REPLACE')
    group.remove(indices[3:4])
    body.vertex_groups[names[1]].lock_weight = True
    body.vertex_groups.active_index = group.index
    active_group = body.vertex_groups.active.name
    before = weights(body)
    # A separate object with same-named painted groups is not a target.
    other = body.copy()
    other.data = body.data.copy()
    other.name = "Unrelated painted mesh"
    bpy.context.scene.collection.objects.link(other)
    other.modifiers.clear()
    other.parent = None
    other.location.x += 6.0
    other_before = weights(other)
    control = rig.pose.bones["fk_forearm.L"]
    control.rotation_mode = 'XYZ'
    for frame, value in ((1, 0.1), (9, 0.7), (17, -0.3)):
        control.rotation_euler.z = value
        control.keyframe_insert(data_path="rotation_euler", frame=frame)
    act, slot = rig.animation_data.action, rig.animation_data.action_slot
    keys = channels(act, slot)
    # A separate NLA strip is preserved as well as the active Action.
    nla_action = act.copy()
    track = rig.animation_data.nla_tracks.new()
    strip = track.strips.new("Existing take", 31, nla_action)
    strip.mute = True
    nla_state = (track.name, strip.name, strip.action, strip.frame_start, strip.frame_end, strip.mute)
    bpy.context.scene.frame_set(9)
    bpy.ops.object.mode_set(mode='EDIT')
    kit.back_to_edit()
    p = next(x for x in A.parts() if x["kind"] == "built" and x["variant"] == "arm")
    A.select(p["uid"])
    A.push_history()
    old = p["pos"]["elbow"].copy()
    wanted = old + Vector((0.01, 0.02, 0.03))
    A.move_anchor(p["uid"], "elbow", wanted)
    check("refit waits for Apply", len(A.pending()) == 1)
    # getattr keeps the test able to show the baseline's overwrite behavior.
    if hasattr(bpy.context.scene, "bfa_rig_preserve_refit_weights"):
        bpy.context.scene.bfa_rig_preserve_refit_weights = keep
    if not check("refit Apply finishes", kit.build_op() == {'FINISHED'}):
        return
    rig = bpy.context.edit_object
    err = (rig.matrix_world @ rig.data.edit_bones["fk_forearm.L"].head - wanted).length
    check("refit moves rest joint", err < 1e-5, error_mm=err * 1000)
    bpy.ops.object.mode_set(mode='OBJECT')
    check("painted groups and memberships kept" if keep else "automatic reweight remains available",
          (weights(body) == before) == keep)
    if keep:
        check("active painted group retained", body.vertex_groups.active.name == active_group)
    check("unrelated mesh weights unchanged", weights(other) == other_before)
    ad = rig.animation_data
    check("same Action and slot", ad.action == act and ad.action_slot == slot)
    check("same animation channels and keyframes", channels(ad.action, ad.action_slot) == keys)
    t = ad.nla_tracks[0]
    s = t.strips[0]
    check("NLA strip retained", (t.name, s.name, s.action, s.frame_start, s.frame_end, s.mute) == nla_state)
    check("same rig modifier", any(m.type == 'ARMATURE' and m.object == rig for m in body.modifiers))
    for frame, value in ((1, 0.1), (9, 0.7), (17, -0.3)):
        bpy.context.scene.frame_set(frame)
        check("keyed rotation evaluates after refit at %d" % frame,
              abs(rig.pose.bones["fk_forearm.L"].rotation_euler.z - value) < 1e-5)


@section
def preserve():
    refit_arm(True)


@section
def old_behavior():
    refit_arm(False)



def refused_refit(missing_binding):
    body = kit.open_body3d()
    rig = kit.new_armature()
    rig.data.use_mirror_x = False
    arm, _note = kit.add("arm", "L")
    arm["skin"] = True
    if not check("refusal fixture built", kit.build_op() == {'FINISHED'}):
        return
    rig = bpy.context.edit_object
    name = rig.name
    kit.back_to_edit()
    bpy.context.scene.bfa_rig_preserve_refit_weights = True
    p = next(x for x in A.parts() if x["kind"] == "built" and x["variant"] == "arm")
    A.select(p["uid"])
    A.push_history()
    A.move_anchor(p["uid"], "elbow", p["pos"]["elbow"] + Vector((0.01, 0.02, 0.03)))
    if missing_binding:
        body.modifiers.clear()
    else:
        rig.data.edit_bones["DEF-forearm.twist.L"].name = "Renamed twist"
    rig.update_from_editmode()
    rest = {b.name: (tuple(b.head_local), tuple(b.tail_local)) for b in rig.data.bones}
    before = weights(body)
    try:
        result = kit.build_op()
        refused = result == {'CANCELLED'}
    except RuntimeError as ex:
        refused = ("no longer bound" if missing_binding else "missing or renamed") in str(ex)
    check("missing binding refuses Apply" if missing_binding else "incompatible mapping refuses Apply", refused)
    rig = bpy.data.objects[name]
    rig.update_from_editmode()
    check("refusal leaves rest bones unchanged",
          rest == {b.name: (tuple(b.head_local), tuple(b.tail_local)) for b in rig.data.bones})
    check("refusal leaves painted memberships unchanged", weights(body) == before)


@section
def missing_bone_refused():
    refused_refit(False)


@section
def missing_binding_refused():
    refused_refit(True)


kit.main("test_refit_weights")
