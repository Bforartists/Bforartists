import bpy, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rigload
info = rigload.open_rig("doll")
rig = rigload.find_armature(None)
arm = rig.data
out = dict(info=info, rig=rig.name, objects=[(o.name, o.type, o.hide_viewport, o.hide_select, o.hide_get() if hasattr(o,'hide_get') else None, o.parent.name if o.parent else None) for o in bpy.data.objects],
           collections=[(c.name, c.is_visible, c.is_solo if hasattr(c,'is_solo') else None, [b.name for b in c.bones]) for c in arm.collections_all],
           pose_position=arm.pose_position, display_type=arm.display_type, props={k: str(rig[k]) for k in rig.keys()}, aprops={k: str(arm[k]) for k in arm.keys()},
           action=(rig.animation_data.action.name if rig.animation_data and rig.animation_data.action else None), nla=[t.name for t in rig.animation_data.nla_tracks] if rig.animation_data else None,
           actions=[a.name for a in bpy.data.actions], ndrivers=len(rig.animation_data.drivers) if rig.animation_data else 0)
bones = []
dw = {}
for ob in bpy.data.objects:
    if ob.type == 'MESH':
        gname = {vg.index: vg.name for vg in ob.vertex_groups}
        for v in ob.data.vertices:
            for g in v.groups:
                if g.weight > 1e-4: dw[gname[g.group]] = dw.get(gname[g.group], 0) + 1
for pb in rig.pose.bones:
    b = pb.bone
    bones.append(dict(name=b.name, parent=b.parent.name if b.parent else None, head=tuple(round(x,4) for x in b.head_local), tail=tuple(round(x,4) for x in b.tail_local),
        roll=None, deform=b.use_deform, hide=b.hide, select=getattr(b,'select',None), hide_select=getattr(b,'hide_select',None), colls=[c.name for c in b.collections], colls_vis=[c.is_visible for c in b.collections],
        shape=pb.custom_shape.name if pb.custom_shape else None, shape_scale=pb.custom_shape_scale_xyz[:] if pb.custom_shape else None, rotmode=pb.rotation_mode, lock_rot=tuple(pb.lock_rotation), lock_loc=tuple(pb.lock_location), lock_scale=tuple(pb.lock_scale), lock_rot_w=pb.lock_rotation_w,
        loc=tuple(pb.location), rq=tuple(pb.rotation_quaternion), re=tuple(pb.rotation_euler),
        cons=[(c.type, c.name, c.influence, c.mute, getattr(c,'target',None).name if getattr(c,'target',None) else None, getattr(c,'subtarget',None), getattr(c,'chain_count',None), getattr(c,'pole_subtarget',None), getattr(c,'use_stretch',None)) for c in pb.constraints],
        connect=b.use_connect, inherit_rot=b.use_inherit_rotation, inherit_scale=b.inherit_scale, wverts=dw.get(b.name, 0), props={k: str(pb[k]) for k in pb.keys()}, ik_lock=(pb.lock_ik_x, pb.lock_ik_y, pb.lock_ik_z), ik_stretch=pb.ik_stretch,
        bbone_segments=b.bbone_segments))
out["bones"] = bones
drv = []
if rig.animation_data:
    for fc in rig.animation_data.drivers:
        drv.append(dict(path=fc.data_path, idx=fc.array_index, type=fc.driver.type, expr=fc.driver.expression, vars=[(v.name, v.type, [(t.id.name if t.id else None, t.data_path, t.bone_target, t.transform_type, t.transform_space) for t in v.targets]) for v in fc.driver.variables], mods=[m.type for m in fc.modifiers]))
out["drivers"] = drv
out["meshes"] = [(o.name, len(o.data.vertices), [m.type + ":" + str(getattr(m,'object',None) and m.object.name) for m in o.modifiers], len(o.vertex_groups)) for o in bpy.data.objects if o.type=='MESH']
json.dump(out, open("D:/bfa_spikes_work/7171-measure/per_rig/doll/results/rigdump.json","w"), indent=1, default=repr)
print("dumped", len(bones))
