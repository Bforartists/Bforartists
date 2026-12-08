import bpy, sys
rig = bpy.data.objects["RIG LEG Single"]
for n in ["foot_ik.L","toe_ik.L","thigh_ik_target.L","thigh_fk.L","shin_fk.L","foot_fk.L","toe_fk.L"]:
    b = rig.pose.bones[n]; m = (rig.matrix_world @ b.bone.matrix_local).to_3x3()
    print("AX", n, "X", [round(v,2) for v in m.col[0]], "Y", [round(v,2) for v in m.col[1]], "Z", [round(v,2) for v in m.col[2]])
