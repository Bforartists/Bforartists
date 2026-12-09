import bpy, sys, json
a=sys.argv[sys.argv.index("--")+1:]
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
for n in a[0].split(","):
    b=rig.data.bones[n]; m=b.matrix_local.to_3x3()
    print("AX",n,[[round(x,2) for x in m.col[i]] for i in range(3)], "parent",b.parent.name if b.parent else None)
