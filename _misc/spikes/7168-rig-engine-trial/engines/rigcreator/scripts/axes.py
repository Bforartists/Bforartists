import bpy, sys
names = sys.argv[sys.argv.index("--")+1].split(",")
rig = [o for o in bpy.data.objects if o.type=='ARMATURE' and o.name.startswith("RC RIG")][0]
print("RIG", rig.name, rig.matrix_world.to_euler(), rig.matrix_world.translation)
for n in names:
    b = rig.data.bones[n]; M = rig.matrix_world.to_3x3() @ b.matrix_local.to_3x3()
    print(n, "head", [round(x,3) for x in (rig.matrix_world@b.head_local)], "X", [round(x,2) for x in M.col[0]], "Y", [round(x,2) for x in M.col[1]], "Z", [round(x,2) for x in M.col[2]], "rotmode", rig.pose.bones[n].rotation_mode, "len", round(b.length,3))
