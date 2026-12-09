import bpy, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rigload
info = rigload.open_rig("mrb")
rig = rigload.find_armature()
arm = rig.data
out = dict(info=info, rig=rig.name, objects=[(o.name, o.type, o.hide_viewport, o.hide_get() if hasattr(o,'hide_get') else None, o.parent.name if o.parent else None) for o in bpy.data.objects],
           actions=[(a.name, a.users) for a in bpy.data.actions], anim=bool(rig.animation_data and rig.animation_data.action),
           display_type=arm.display_type, pose_position=arm.pose_position)
out["collections"] = [dict(name=c.name, visible=c.is_visible, vis_self=c.is_visible, bones=[b.name for b in c.bones], parent=c.parent.name if c.parent else None) for c in arm.collections_all]
drv = {}
if rig.animation_data:
    for d in rig.animation_data.drivers:
        drv.setdefault(d.data_path, []).append(dict(idx=d.array_index, expr=d.driver.expression, type=d.driver.type, vars=[(v.name, v.type, [(t.id.name if t.id else None, t.bone_target, t.data_path, t.transform_type, t.transform_space) for t in v.targets]) for v in d.driver.variables]))
out["drivers"] = drv
bones = []
for pb in rig.pose.bones:
    b = pb.bone
    bones.append(dict(name=b.name, parent=b.parent.name if b.parent else None, connected=b.use_connect, deform=b.use_deform, hide=b.hide, hide_select=b.hide_select,
        colls=[c.name for c in b.collections], shape=pb.custom_shape.name if pb.custom_shape else None, shape_scale=pb.custom_shape_scale_xyz[:] if hasattr(pb,'custom_shape_scale_xyz') else None,
        locks=dict(loc=list(pb.lock_location), rot=list(pb.lock_rotation), rotw=pb.lock_rotation_w, sc=list(pb.lock_scale)), rmode=pb.rotation_mode,
        head=list(b.head_local), tail=list(b.tail_local), roll_matrix=[list(r) for r in b.matrix_local],
        inherit_rot=b.use_inherit_rotation, inherit_scale=b.inherit_scale, local_loc=b.use_local_location,
        cons=[dict(name=c.name, type=c.type, tgt=getattr(c,'target',None).name if getattr(c,'target',None) else None, sub=getattr(c,'subtarget',None), infl=c.influence, mute=c.mute,
                   extra={k:(list(getattr(c,k)) if hasattr(getattr(c,k),'__len__') and not isinstance(getattr(c,k),str) else getattr(c,k)) for k in ('map_from','map_to','from_min_x_rot','from_max_x_rot','to_min_x_rot','to_max_x_rot','to_min_y_rot','to_max_y_rot','to_min_z_rot','to_max_z_rot','from_min_y_rot','from_max_y_rot','from_min_z_rot','from_max_z_rot','chain_count','use_x','use_y','use_z','owner_space','target_space','mix_mode','use_limit_x','use_limit_y','use_limit_z','min_x','max_x','min_y','max_y','min_z','max_z','map_to_x_from','map_to_y_from','map_to_z_from','mix_mode_rot','from_min_x','from_max_x','from_min_y','from_max_y','from_min_z','from_max_z','to_min_x','to_max_x','to_min_y','to_max_y','to_min_z','to_max_z','pole_target','pole_subtarget','use_tail','use_stretch','influence','head_tail','euler_order','influence','map_to_x_from','map_to_y_from','map_to_z_from') if hasattr(c,k)}) for c in pb.constraints],
        props={k:(v if isinstance(v,(int,float,str)) else str(v)) for k,v in pb.items() if not k.startswith('_')},
        ik=dict(stretch=pb.ik_stretch, lock_ik=[pb.lock_ik_x,pb.lock_ik_y,pb.lock_ik_z]),
        rot=list(pb.rotation_euler) if pb.rotation_mode not in('QUATERNION','AXIS_ANGLE') else list(pb.rotation_quaternion), loc=list(pb.location)))
out["bones"] = bones
out["arm_props"] = {k:str(v) for k,v in arm.items()}; out["obj_props"]={k:str(v) for k,v in rig.items()}
json.dump(out, open("D:/bfa_spikes_work/7171-measure/per_rig/mrb/results/rigdump.json","w"), indent=1, default=str)
print("DUMPED", len(bones))
