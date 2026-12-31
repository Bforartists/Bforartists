# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Check that a corrected pending arm builds at the accepted joints (#7201).

Use the existing test body and the 0.8 m welded-prop fixture described in
#7531. The plain body's points are a fixed review reference, not an anatomy
benchmark. This tests correction and Build, not the automatic limb finder.
"""

import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import numpy as np
from mathutils import Vector

import kit_tool as kit
from kit_tool import check, section
from bfa_rigging import drop, session as A


def body_with_prop(welded):
    body = kit.open_body3d()
    points = kit.body_points()
    lo, hi = points.min(0), points.max(0)
    height = hi[2] - lo[2]
    band = points[np.abs(points[:, 0] - 0.27 * height) < 0.015 * height]
    z = float((band[:, 2].min() + band[:, 2].max()) / 2)
    if welded:
        # Same welded-stick geometry and remesh as the upstream crowded fixture.
        hand = points[points[:, 0] > hi[0] - 0.05]
        hy, hz = float(hand[:, 1].mean()), float(hand[:, 2].mean())
        x0 = float(hi[0]) - 0.03
        bm = bmesh.new()
        bm.from_mesh(body.data)
        box = bmesh.ops.create_cube(bm, size=1.0)["verts"]
        lo_box = Vector((x0, hy - 0.02, hz - 0.02))
        hi_box = Vector((x0 + 0.8, hy + 0.02, hz + 0.02))
        for v in box:
            v.co = lo_box + Vector([(v.co[i] + 0.5) * (hi_box[i] - lo_box[i]) for i in range(3)])
        bm.to_mesh(body.data)
        bm.free()
        body.data.update()
        bpy.context.view_layer.update()
        body.data.remesh_voxel_size = 0.012
        bpy.context.view_layer.objects.active = body
        body.select_set(True)
        bpy.ops.object.voxel_remesh()
    return height, z


def positions(part):
    return {name: point.copy() for name, point in part["pos"].items()}


def corrected_arm(welded):
    height, z = body_with_prop(welded)
    rig = kit.new_armature()
    rig.data.use_mirror_x = False
    definition = kit.definition("arm")
    state = kit.state(definition, "arm", Vector((0.27 * height, -20.0, z)),
                      Vector((0, 1, 0)), sockets=[])
    tag = "welded prop" if welded else "plain"
    if not check(tag + ": drop leaves an adjustable arm", state.get("kind") == "ok",
                 reason=state.get("reason"), needs_adjust=state.get("needs_adjust")):
        return
    state["attach"] = None
    drop.prepare_build(bpy.context, state)
    part, note = A.add_new(bpy.context, state, definition)
    if not check(tag + ": a single arm waits", part is not None and len(A.pending_new()) == 1, note=note):
        return
    before = positions(part)
    bones_before = set(rig.data.edit_bones.keys())

    # Artist-chosen positions in metres on this centred fixture. The wrist
    # stays at the plain-body reading, rather than the end of the welded stick.
    # Move the elbow off the straight axis to ensure its bend is retained.
    chosen = dict(shoulder=Vector((0.143, -0.001, 1.410)),
                  elbow=Vector((0.435, 0.027, 1.409)),
                  wrist=Vector((0.678, -0.011, 1.409)),
                  hand_tip=Vector((0.880, -0.003, 1.405)))
    print(tag, "initial needs_adjust", state.get("needs_adjust"),
          "wrist correction mm", round((before["wrist"] - chosen["wrist"]).length * 1000, 2), flush=True)
    A.push_history()
    for name, point in chosen.items():
        A.move_anchor(part["uid"], name, point)
    p = A.pending_new()[0]
    check(tag + ": artist's markers retained before Build",
          all((p["pos"][n] - v).length < 1e-6 for n, v in chosen.items()))
    check(tag + ": no bones created during correction",
          set(rig.data.edit_bones.keys()) == bones_before)
    check(tag + ": undo returns the fitted proposal",
          bpy.ops.bfa_rig.build_undo() == {'FINISHED'} and
          all((A.pending_new()[0]["pos"][n] - v).length < 1e-6 for n, v in before.items()))
    check(tag + ": redo returns the artist's corrections",
          bpy.ops.bfa_rig.build_redo() == {'FINISHED'} and
          all((A.pending_new()[0]["pos"][n] - v).length < 1e-6 for n, v in chosen.items()))
    if not check(tag + ": Build finishes", kit.build_op() == {'FINISHED'}):
        return

    rig = bpy.context.edit_object
    bones = rig.data.edit_bones
    forearm = bones.get("fk_forearm.L")
    twist = bones.get("DEF-forearm.twist.L")
    hand = bones.get("fk_hand.L")
    if not check(tag + ": standard connected arm chain exists",
                 forearm is not None and twist is not None and hand is not None and
                 forearm.use_connect and hand.use_connect and hand.parent == forearm):
        return
    world = rig.matrix_world
    err = max((world @ forearm.head - chosen["elbow"]).length,
              (world @ forearm.tail - chosen["wrist"]).length,
              (world @ twist.tail - chosen["wrist"]).length,
              (world @ hand.head - chosen["wrist"]).length)
    check(tag + ": built FK and deform endpoints honour the accepted markers",
          err < 1e-5, error_mm=round(err * 1000, 5))


@section
def plain_body():
    corrected_arm(False)


@section
def welded_prop():
    corrected_arm(True)


kit.main("test_corrected_joint_build")
