import bpy,sys
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
for n in sys.argv[sys.argv.index("--")+1].split(","):
    b=rig.data.bones[n]; print("HP",n,[round(x,3) for x in b.head_local],[round(x,3) for x in b.tail_local])
