import bpy,sys,re
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
pat=re.compile(sys.argv[sys.argv.index("--")+1])
for b in rig.data.bones:
    if pat.search(b.name):
        pb=rig.pose.bones[b.name]; m=b.matrix_local.to_3x3()
        print("LB",b.name,"def" if b.use_deform else "", [c.name for c in b.collections][:2],"rotlock",list(pb.lock_rotation),"Z",[round(x,2) for x in m.col[2]],"X",[round(x,2) for x in m.col[0]])
