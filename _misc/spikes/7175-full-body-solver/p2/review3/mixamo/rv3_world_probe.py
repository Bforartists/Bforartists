"""Review 3: does the world-space measurement honour the object matrix? Inventory facts (bones, deform, constraints, drivers, meshes, size).
Run: bforartists.exe -b --factory-startup --disable-autoexec --python rv3_world_probe.py"""
import bpy, sys, os, json, math
import numpy as np
from mathutils import Vector, Matrix
HERE = os.path.dirname(os.path.abspath(__file__)); SP = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(SP, "p2")); sys.path.insert(0, SP)
import rigio
rigio.RIGS["mixamo"] = dict(path=r"D:\LIBRARY\RIGS\Mixamo\xbot.fbx", kind="fbx")
info = rigio.open_rig("mixamo"); rig = rigio.find_armature(); vl = bpy.context.view_layer
print("OPEN", info)
print("OBJECTS", [(o.name, o.type, o.parent.name if o.parent else None) for o in bpy.data.objects])
print("rig loc/rot/scale", tuple(rig.location), tuple(round(math.degrees(a), 3) for a in rig.rotation_euler), tuple(rig.scale), "delta", tuple(rig.delta_location), tuple(rig.delta_rotation_euler), tuple(rig.delta_scale))
bs = rig.data.bones; pb = rig.pose.bones
print("BONES", len(bs), "deform", sum(b.use_deform for b in bs), "constraints", sum(len(p.constraints) for p in pb),
      "drivers", sum(len(o.animation_data.drivers) for o in (rig, rig.data) if o.animation_data), "custom shapes", sum(p.custom_shape is not None for p in pb))
dg = bpy.context.evaluated_depsgraph_get()
allv = []
for o in bpy.data.objects:
    if o.type != 'MESH': continue
    ev = o.evaluated_get(dg); me = ev.to_mesh(); n = len(me.vertices)
    co = np.zeros(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    M = np.array(ev.matrix_world); w = co @ M[:3, :3].T + M[:3, 3]; allv.append(w)
    print("MESH", o.name, "verts", len(o.data.vertices), "evaluated", n, "mods", [(m.type, m.object.name if getattr(m, "object", None) else None) for m in o.modifiers],
          "world bbox min", np.round(w.min(0), 4), "max", np.round(w.max(0), 4))
    ev.to_mesh_clear()
W = np.vstack(allv); print("CHARACTER world height (mesh) %.4f m, x span %.4f, y span %.4f" % (W[:, 2].max() - W[:, 2].min(), np.ptp(W[:, 0]), np.ptp(W[:, 1])))
Mw = np.array(rig.matrix_world)
hd = {b.name: Mw[:3, :3] @ np.array(b.head_local) + Mw[:3, 3] for b in bs}
print("head end world z", round(float((Mw[:3, :3] @ np.array(bs["mixamorig:Head"].tail_local) + Mw[:3, 3])[2]), 4), "HeadTop_End head z", round(float(hd["mixamorig:HeadTop_End"][2]), 4),
      "toe_end tail z", round(float((Mw[:3, :3] @ np.array(bs["mixamorig:LeftToeBase"].tail_local) + Mw[:3, 3])[2]), 4), "foot head z", round(float(hd["mixamorig:LeftFoot"][2]), 4))
print("facing: toe - foot (world)", np.round(hd["mixamorig:LeftToeBase"] - hd["mixamorig:LeftFoot"], 4))
# random pose on all bones + object matrix check: numpy Mw @ pose head (the spike's read_joint) vs evaluated object matrix_world @ head
rng = np.random.default_rng(1)
for p in pb:
    p.rotation_mode = 'QUATERNION'
    ax = rng.normal(size=3); ax /= np.linalg.norm(ax); a = rng.uniform(-0.4, 0.4)
    p.rotation_quaternion = (math.cos(a / 2), *(math.sin(a / 2) * ax))
pb["mixamorig:Hips"].location = (3.0, -5.0, 7.0)
vl.update(); dg = bpy.context.evaluated_depsgraph_get(); rev = rig.evaluated_get(dg)
worst = 0.0
for p in pb:
    a = Mw[:3, :3] @ np.array(p.head) + Mw[:3, 3]
    b = np.array(rev.matrix_world @ rev.pose.bones[p.name].head)
    worst = max(worst, float(np.linalg.norm(a - b)))
print("read_joint formula vs evaluated matrix_world @ head, all bones, random pose: max diff %.3e m" % worst)
# a skinned vertex follows: the vertex of Beta_Surface nearest to the LeftHand head at rest, compared with the posed hand head (world)
print("done")
