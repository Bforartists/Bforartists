import bpy, numpy as np
arm=[o for o in bpy.data.objects if o.type=='ARMATURE'][0]; Mw=np.array(arm.matrix_world)
print("DBG scale", Mw[:3,:3].diagonal(), "loc", Mw[:3,3])
ext=[]
for b in arm.data.bones:
    if b.name.split(":")[-1] in ("Hips","Spine2","Neck","Head","HeadTop_End","LeftShoulder","RightShoulder","LeftToe_End","RightToe_End"):
        H=Mw[:3,:3]@np.array(b.head_local)+Mw[:3,3];T=Mw[:3,:3]@np.array(b.tail_local)+Mw[:3,3]; print("DBG",b.name,b.use_deform,np.round(H,3),np.round(T,3))
