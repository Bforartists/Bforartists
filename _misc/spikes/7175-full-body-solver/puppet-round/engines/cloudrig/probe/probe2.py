import bpy,sys
ob=bpy.data.objects['CLOUD RIG BIPED Light']; pb=ob.pose.bones
o=open(sys.argv[-1],'w')
for n in ['TORSO-Spine','HipsLower-Spine','HIP-Spine','FK-Spine','FK-Chest','CHST-Spine','FK-Neck','FK-Head','FK-Shoulder.L','FK-UpperArm.L','FK-Forearm.L','FK-Hand.L','FK-Thigh.L','FK-Knee.L','FK-Foot.L','FK-Toes.L','IK-Hand.L','IK-Foot.L','P-POLE-Arm.L','P-POLE-Leg.L','IK-M-Toes.L','Properties']:
    p=pb[n]; b=p.bone
    m=(ob.matrix_world@b.matrix_local).to_3x3()
    o.write('%s rot_mode=%s lockrot=%s lockloc=%s lockrw=%s lim_x=%s lim_z=%s ik_x=%s\n  X=%s Y=%s Z=%s\n  par=%s cons=%s\n'%(n,p.rotation_mode,tuple(p.lock_rotation),tuple(p.lock_location),p.lock_rotation_w,
      (p.use_ik_limit_x,),(p.use_ik_limit_z,),0,[round(v,3) for v in m.col[0]],[round(v,3) for v in m.col[1]],[round(v,3) for v in m.col[2]],b.parent.name if b.parent else None,[(c.type,c.name) for c in p.constraints]))
o.write('obj matrix %s\n'%[list(r) for r in ob.matrix_world])
o.write('drivers on Properties etc: %d\n'%len(ob.animation_data.drivers) if ob.animation_data else 'nodrv')
o.write('action %s\n'%(ob.animation_data.action if ob.animation_data else None))
for k in ('ik_stretch_left_arm','ik_stretch_left_leg'):
    o.write('%s=%s\n'%(k,pb['Properties'][k]))
o.write('ik chains stretch/pole:\n')
for p in pb:
    for c in p.constraints:
        if c.type=='IK': o.write('%s tgt=%s pole=%s chain=%d use_stretch=%s ik_stretch bones %s\n'%(p.name,c.target.name if c.target else None,c.pole_subtarget,c.chain_count,c.use_stretch,[(q.name,q.ik_stretch) for q in [p]+list(p.parent_recursive)[:1]]))
        if c.type=='LIMIT_DISTANCE': o.write('LIMDIST %s tgt=%s sub=%s\n'%(p.name,c.target,c.subtarget))
o.close()
