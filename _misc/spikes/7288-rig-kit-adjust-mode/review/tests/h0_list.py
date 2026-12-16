# SPDX-License-Identifier: GPL-2.0-or-later
"""Review: list the mesh objects of the open file with base and evaluated vertex counts."""
import bpy
dg = bpy.context.evaluated_depsgraph_get()
for o in bpy.data.objects:
    if o.type == 'MESH':
        ev = o.evaluated_get(dg); me = ev.to_mesh(); print("MESH", repr(o.name), len(o.data.vertices), len(me.vertices), [m.type for m in o.modifiers]); ev.to_mesh_clear()
