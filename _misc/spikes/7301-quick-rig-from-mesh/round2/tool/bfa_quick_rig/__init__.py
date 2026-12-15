# SPDX-License-Identifier: GPL-2.0-or-later
"""Quick Rig from Mesh (#7301): research prototype of the Armature Tools family (#7289).

Purpose
    Select a mesh that no template fits (a rubber duck, a bare tree, an octopus, a tail), press one button, get a rig that can be
    posed at once, with bendy bones (Quick Bendy Bone, #7292) or the Puppet Pose prototype.

Pipeline (one file per step, so a C++ port can follow it; the numbers of every step are in FINDINGS.md)
    skeleton_contract.py   centre line by mesh contraction (limbs, sheets, trees, several objects)
    skeleton_voxel.py      centre line by voxel thinning (fat blobs)
    graph.py               true radii, joining of touching pieces, root, rooted tree, junctions placed where limbs leave their parent
    chains.py              chains through junctions, straightening, bone length, symmetry, names, bones
    weights.py             smooth weights, rigid pieces
    pieces.py              assemblies of separate rigid parts (chair, lamp, robot arm): one bone per part, joints at the contacts (round 2)
    build.py               armature, vertex groups, Armature modifier, remove
    pipeline.py            the steps as one function without Blender data creation (tests call it)
    ops.py, ui.py          operators and menus

Result is plain data: bones in one bone collection `Deform`, vertex groups, an Armature modifier. No drivers, no handlers: the file opens and renders the same
in plain Blender. Round 2: the armature data carries three custom properties of the rig description convention (`bfa_rig_version`, `bfa_rig_prov`,
`bfa_rig_origin`) so the rig is recognised after its bones were renamed; plain Blender keeps and ignores them.
"""
bl_info = {
    "name": "Quick Rig from Mesh",
    "author": "Bforartists research prototype",
    "version": (0, 2, 0),
    "blender": (4, 2, 0),
    "location": "3D View > Object menu, Add > Armature, sidebar Tool tab",
    "description": "Posable rig from a mesh in one click (#7301)",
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
