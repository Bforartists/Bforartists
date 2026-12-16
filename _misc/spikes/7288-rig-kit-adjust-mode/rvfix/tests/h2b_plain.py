# SPDX-License-Identifier: GPL-2.0-or-later
"""Review H2b: a kit rig saved after Adjust Rig, opened WITHOUT the add-on (plain Blender or Bforartists): drivers valid, the keyed pose plays and deforms the mesh,
an IK pose deforms the mesh. Run with the file on the command line. Writes review/results/h2b_plain_<app>.json."""
import bpy, json, os, sys
import numpy as np
from mathutils import Vector
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
app = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "app"
res = dict(app=app, version=bpy.app.version_string, file=os.path.basename(bpy.data.filepath), addon_loaded="bfa_rigging" in sys.modules)
rig = bpy.data.objects.get("BIPED Light Rig")
body = bpy.data.objects.get("BIPED Light")
res["rig"] = rig is not None
dr = rig.animation_data.drivers if rig.animation_data else []
res["drivers"] = len(dr)
res["drivers_invalid"] = [fc.data_path for fc in dr if not fc.driver.is_valid]


def coords():
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(dg); me = ev.to_mesh()
    n = len(me.vertices); c = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", c); ev.to_mesh_clear()
    return c.reshape(n, 3)


bpy.context.scene.frame_set(1)
c1 = coords()
bpy.context.scene.frame_set(20)
c20 = coords()
res["keyed_pose_moves_mesh_mm"] = round(float(np.linalg.norm(c20 - c1, axis=1).max()) * 1000, 1)
res["fk_forearm_L_frame20"] = [round(x, 3) for x in rig.pose.bones["fk_forearm.L"].rotation_euler]
bpy.context.scene.frame_set(1)
ik = rig.pose.bones["ik_hand.R"]
c0 = coords()
ik.location = Vector(ik.location) + Vector((0.0, 0.0, 0.15))
bpy.context.view_layer.update()
c2 = coords()
res["ik_pose_moves_mesh_mm"] = round(float(np.linalg.norm(c2 - c0, axis=1).max()) * 1000, 1)
print("RESULT", json.dumps(res))
json.dump(res, open(os.path.join(R, "results", "h2b_plain_%s.json" % app), "w"), indent=1)
