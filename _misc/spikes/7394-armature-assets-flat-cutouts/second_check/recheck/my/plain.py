# SPDX-License-Identifier: GPL-2.0-or-later
"""plain Blender: posed characters, bones and pieces against the stored ones"""
import bpy, os, json, glob, sys
import numpy as np
D = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results", "posed")
for f in sorted(glob.glob(D + "/*.blend")):
    bpy.ops.wm.open_mainfile(filepath=f); bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE'); B = json.load(open(f[:-5] + "json")); Z = np.load(f[:-5] + "npz")
    b = max(abs(x - y) for p in rig.pose.bones for x, y in zip([v for r in rig.matrix_world @ p.matrix for v in r], B[p.name])); w = 0
    for n in Z.files:
        e = bpy.data.objects[n].evaluated_get(dg); m = e.to_mesh(); w = max(w, float(np.abs(np.array([tuple(e.matrix_world @ v.co) for v in m.vertices]) - Z[n]).max())); e.to_mesh_clear()
    print("RES", bpy.app.version_string, os.path.basename(f), "bones", len(rig.pose.bones), "of", len(B), "worst matrix entry", b, "worst point (m)", w)
