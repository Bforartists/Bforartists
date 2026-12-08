import bpy,sys
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
for fc in rig.animation_data.drivers:
    if fc.data_path in ('pose.bones["thigh.l"].constraints["rotIK"].influence','pose.bones["leg.l"].constraints["locIK"].influence','pose.bones["toes_01.l"].constraints["ik_rot"].influence'):
        dr=fc.driver; print("DR",fc.data_path,dr.type,repr(dr.expression),[(v.name,v.type,[t.data_path for t in v.targets][:1],) for v in dr.variables],[(m.type) for m in fc.modifiers], "mute",fc.mute, "val",rig.path_resolve(fc.data_path))
