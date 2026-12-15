# SPDX-License-Identifier: GPL-2.0-or-later
"""Quick Bendy Bone (#7292): research prototype of the Armature Tools family (#7289).

Purpose
    Turns a selected chain of plain bones into bendy bones with head and tail controls (shared between neighbouring
    units), or grows one more unit from the active bone. Also: change segments and ease of all selected bendy
    bones at once, and take a unit back to plain bones.

Files
    recipe.py  decisions only (chains, unit borders, segments, weight shares, names), no bpy data, port this first
    rig.py     writes the plan: edit bones, constraints, bone collections, shapes, vertex groups; Remove; Edit
    ops.py     the operators and their redo panel
    ui.py      menu entries and the sidebar section

Round 2 (this folder) changes: Convert from Pose Mode uses the pose selection; Remove takes a unit when its bendy bone or both its
controls are selected; Units: Per Bone moves the F-curves of the old bones to the new controls; Follow Chain Curve fits the ease so the
drawn curve follows a curved old chain. Round 1 is in old\bfa_quick_bendy_r1.

Result is plain data: bones, constraints, bone collections, vertex groups. No custom data types, no drivers,
no handlers. The file opens and renders the same in plain Blender.
"""
bl_info = {
    "name": "Quick Bendy Bone",
    "author": "Bforartists research prototype",
    "version": (0, 2, 0),
    "blender": (4, 2, 0),
    "location": "3D View > Armature menu (Edit Mode), Pose menu, sidebar Item tab",
    "description": "Chain to bendy bones with shared head and tail controls (#7292)",
    "category": "Rigging",
}

import bpy

from . import ops, ui

_classes = ops.classes + ui.classes


def register():
    for c in _classes:
        bpy.utils.register_class(c)
    ui.register()


def unregister():
    ui.unregister()
    for c in reversed(_classes):
        bpy.utils.unregister_class(c)
