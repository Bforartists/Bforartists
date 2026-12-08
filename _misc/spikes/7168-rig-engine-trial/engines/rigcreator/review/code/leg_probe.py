# leg_single: IK stretch settings and toe tip height under a pitch of the foot control (both directions).
import bpy, math, json, sys
from mathutils import Quaternion, Vector
out_path = sys.argv[sys.argv.index("--") + 1:][0]
rig = bpy.data.objects["RC RIG LEG Single"]; vl = bpy.context.view_layer; pb = rig.pose.bones
res = {}
ik = [(p.name, c.name, c.chain_count, c.use_stretch, c.use_tail, c.use_rotation, c.pole_subtarget, c.subtarget) for p in pb for c in p.constraints if c.type == 'IK']
res["ik_constraints"] = ik
res["ik_stretch_per_bone"] = {p.name: p.ik_stretch for p in pb if p.ik_stretch > 0}
res["custom_props"] = {p.name: list(p.keys()) for p in pb if p.keys()} | ({"object": list(rig.keys())} if rig.keys() else {})
res["drivers"] = len(rig.animation_data.drivers) if rig.animation_data else 0
T = pb["cont_ik_thigh.L.003"]
def tip(name):
    vl.update(); ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get()); m = ev.matrix_world @ ev.pose.bones[name].matrix
    return ev.matrix_world @ ev.pose.bones[name].tail, ev.matrix_world @ ev.pose.bones[name].head
mesh = next(o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers))
def mesh_minz():
    vl.update(); e = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = e.to_mesh(); z = min((mesh.matrix_world @ v.co).z for v in me.vertices); e.to_mesh_clear(); return z
def state():
    t, h = tip("toe.L"); fh = tip("foot.L")[1]
    return {"toe_tip_z_mm": round(t.z * 1000, 1), "ankle_z_mm": round(fh.z * 1000, 1), "mesh_min_z_mm": round(mesh_minz() * 1000, 1)}
res["rest"] = state()
res["foot_len_ankle_to_toe_tip_mm"] = round((tip("toe.L")[0] - tip("foot.L")[1]).length * 1000, 1)
for ang in (25, -25):
    T.rotation_mode = 'QUATERNION'; T.rotation_quaternion = Quaternion((1, 0, 0), math.radians(ang))
    res["pitch_%+d_local_X" % ang] = state()
T.rotation_quaternion = (1, 0, 0, 0)
# which way is "toe down"? rotate the control about the world X through the ankle and compare
json.dump(res, open(out_path, "w"), indent=1, default=str); print("RES", json.dumps(res, default=str))
