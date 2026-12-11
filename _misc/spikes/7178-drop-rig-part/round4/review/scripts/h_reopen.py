# SPDX-License-Identifier: GPL-2.0-or-later
"""Review, headless: a saved review file opened in plain Blender (or Bforartists): text blocks, armatures with bone counts and parts, drivers that fail,
the bound meshes and whether their evaluated mesh has the vertex count of the base mesh (the rig evaluates). No GPU."""
import bpy
print("APP", bpy.app.version_string, "file", bpy.path.basename(bpy.data.filepath))
print("TEXTS", len(bpy.data.texts))
for r in [o for o in bpy.data.objects if o.type == 'ARMATURE']:
    bad = 0
    if r.animation_data:
        bad = sum(1 for d in r.animation_data.drivers if not d.driver.is_valid)
    parts = sorted(c.name for c in r.data.collections_all if "bfa_rig_kind" in c)
    print("RIG", r.name, "bones", len(r.data.bones), "parts", parts, "drivers", len(r.animation_data.drivers) if r.animation_data else 0, "invalid", bad,
          "version", r.data.get("bfa_rig_version"))
dg = bpy.context.evaluated_depsgraph_get()
for m in [o for o in bpy.data.objects if o.type == 'MESH' and any(md.type == 'ARMATURE' for md in o.modifiers)]:
    ev = m.evaluated_get(dg); me = ev.to_mesh(); n = len(me.vertices); ev.to_mesh_clear()
    print("MESH", m.name, "base", len(m.data.vertices), "evaluated", n, "groups", len(m.vertex_groups))
