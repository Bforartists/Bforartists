# SPDX-License-Identifier: GPL-2.0-or-later
"""Prints the collections, objects, parents and sizes of the v2 arm file (read-only look)."""
import bpy
from mathutils import Vector
for c in bpy.data.collections:
    print("COLL", c.name, len(c.objects), len(c.children))
for o in bpy.data.objects:
    if o.type == 'MESH':
        print("MESH", o.name, len(o.data.vertices), "parent", o.parent.name if o.parent else None, "ptype", o.parent_type, [c.name for c in o.users_collection], "scale", tuple(round(x,3) for x in o.scale), "mods", [m.type for m in o.modifiers], "vg", len(o.vertex_groups))
n_e = 0
for o in bpy.data.objects:
    if o.type == 'EMPTY':
        n_e += 1
        print("EMPTY", o.name, "parent", o.parent.name if o.parent else None, tuple(round(x,3) for x in o.matrix_world.translation), [c.name for c in o.users_collection])
print("n empties", n_e)
for o in bpy.data.objects:
    if o.type not in ('MESH','EMPTY'):
        print("OTHER", o.type, o.name)
