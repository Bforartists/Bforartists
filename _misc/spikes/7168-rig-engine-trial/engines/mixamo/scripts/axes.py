import bpy, sys
rig = [o for o in bpy.data.objects if o.type=="ARMATURE" and o.name.startswith("MX RIG")][0]
print("RIGSCALE", tuple(rig.scale), tuple(rig.rotation_euler), tuple(rig.location))
for n in sys.argv[sys.argv.index("--")+1:]:
    b = rig.pose.bones[n]; m = (rig.matrix_world @ b.bone.matrix_local).to_3x3()
    print("AX", n, "rotmode", b.rotation_mode, "lock_loc", tuple(b.lock_location), "lock_rot", tuple(b.lock_rotation), "X", [round(v,2) for v in m.col[0]], "Y", [round(v,2) for v in m.col[1]], "Z", [round(v,2) for v in m.col[2]], "head", [round(v,3) for v in (rig.matrix_world@b.bone.head_local)])
