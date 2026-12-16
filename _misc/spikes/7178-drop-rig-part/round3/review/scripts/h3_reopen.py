# SPDX-License-Identifier: GPL-2.0-or-later
"""Review headless H3: reopen a saved build (plain Blender or Bforartists, -Y): text blocks, armatures, description, drivers valid,
the IK arm still deforms the mesh. No add-on loaded."""
import bpy, sys, json, os
from mathutils import Vector, Matrix
out = dict(app=bpy.app.version_string, file=os.path.basename(bpy.data.filepath), texts=len(bpy.data.texts))
rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.users_scene]
out["armatures"] = {}
for r in rigs:
    drv = r.animation_data.drivers if r.animation_data else []
    bad = [f.data_path for f in drv if not f.driver.is_valid]
    out["armatures"][r.name] = dict(bones=len(r.data.bones), rig_version=r.data.get("bfa_rig_version"), drivers=len(drv), invalid_drivers=bad,
                                    parts=[c.name for c in r.data.collections_all if "bfa_rig_kind" in c])
meshes = [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' for m in o.modifiers)]
res = {}
for m in meshes:
    arm = [x.object for x in m.modifiers if x.type == 'ARMATURE'][0]
    ik = [p for p in arm.pose.bones if p.name.startswith("ik_hand")]
    if not ik:
        continue
    dg = bpy.context.evaluated_depsgraph_get()
    ev = m.evaluated_get(dg); me = ev.to_mesh(); c0 = [v.co.copy() for v in me.vertices]; ev.to_mesh_clear()
    p = ik[-1]
    p.location = Vector(p.location) + Vector((0.0, 0.0, 0.15))
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = m.evaluated_get(dg); me = ev.to_mesh(); c1 = [v.co.copy() for v in me.vertices]; ev.to_mesh_clear()
    moved = sum(1 for a, b in zip(c0, c1) if (a - b).length > 1e-3)
    res[m.name] = dict(vertices=len(c0), moved_when_ik_hand_moved=moved, ik=p.name)
out["deform"] = res
print("H3", json.dumps(out))
