import bpy, math, sys
from mathutils import Matrix
ob=bpy.data.objects['CLOUD RIG BIPED Light']; pb=ob.pose.bones
out=open(sys.argv[-1],'w')
def setp(**kw):
    for k,v in kw.items(): pb['Properties'][k]=v
def zero():
    for p in pb:
        p.location=(0,0,0); p.rotation_quaternion=(1,0,0,0); p.rotation_euler=(0,0,0); p.scale=(1,1,1)
    bpy.context.view_layer.update()
DEF=[b.name for b in ob.data.bones if b.use_deform]
def rots():
    return {n:(ob.matrix_world@pb[n].matrix).to_3x3().normalized() for n in DEF}
tests=[('FK-Spine',0),('FK-Chest',0),('HipsLower-Spine',0),('HIP-Spine',0),('TORSO-Spine',0),('FK-Neck',0),('FK-Head',0),('FK-Shoulder.L',0),('FK-UpperArm.L',0),('FK-Forearm.L',0),('FK-Hand.L',0),('FK-Thigh.L',0),('FK-Knee.L',0),('FK-Foot.L',0),('FK-Toes.L',0),('CHST-Spine',1),('IK-Hand.L',1),('IK-Foot.L',1)]
for sp in (0,1):
  for name,_ in tests:
    for ax in range(3):
        zero(); setp(Spine_ik=float(sp),ik_left_arm=0.0,ik_left_leg=0.0,ik_right_arm=0.0,ik_right_leg=0.0)
        if name in('IK-Hand.L',): setp(ik_left_arm=1.0)
        if name in('IK-Foot.L',): setp(ik_left_leg=1.0)
        bpy.context.view_layer.update(); r0=rots()
        p=pb[name]; 
        if p.rotation_mode!='QUATERNION':
            e=[0,0,0]; e[ax]=0.2; p.rotation_euler=e
        else:
            e=[0,0,0]; e[ax]=0.2; from mathutils import Euler; p.rotation_quaternion=Euler(e).to_quaternion()
        bpy.context.view_layer.update(); r1=rots()
        s=[]
        for n in DEF:
            q=(r1[n]@r0[n].inverted()).to_quaternion(); a=math.degrees(q.angle)
            if a>0.5: s.append('%s %.1f'%(n,a))
        out.write('spine_ik=%d %s axis%d mode=%s: %s\n'%(sp,name,ax,p.rotation_mode,'; '.join(s)))
out.close()
