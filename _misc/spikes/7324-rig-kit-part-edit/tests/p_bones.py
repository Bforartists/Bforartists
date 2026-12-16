import bpy
rig=[o for o in bpy.data.objects if o.type=='ARMATURE'][0]
for n in ("DEF-thigh.L","DEF-shin.L","DEF-foot.L","DEF-toe.L","DEF-thigh.R","DEF-shin.R","DEF-foot.R","DEF-toe.R","spine_hips"):
    b=rig.data.bones[n]; print("B",n,[round(x,3) for x in b.head_local],[round(x,3) for x in b.tail_local])
