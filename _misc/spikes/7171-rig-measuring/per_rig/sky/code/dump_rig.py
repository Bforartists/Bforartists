import bpy, sys, json
sys.path.insert(0, "D:/bfa_spikes_work/7171-measure/per_rig/sky/code")
import rigload
rigload.open_rig("sky")
rig = rigload.find_armature(None)
a = rig.data
out = dict(name=rig.name, action=(rig.animation_data.action.name if rig.animation_data and rig.animation_data.action else None),
           n_drivers=len(rig.animation_data.drivers) if rig.animation_data else 0, hide_viewport=rig.hide_viewport, hide_get=rig.hide_get() if rig.name in bpy.context.view_layer.objects else None,
           pose_position=a.pose_position, display_type=a.display_type)
out["collections"] = {c.name: dict(visible=c.is_visible, parent=c.parent.name if c.parent else None, n=len(c.bones)) for c in a.collections_all}
out["actions"] = [(x.name, x.users) for x in bpy.data.actions]
out["custom_props"] = {k: (rig[k] if isinstance(rig[k], (int, float, str)) else repr(rig[k])) for k in rig.keys()}
B = []
for pb in rig.pose.bones:
    b = pb.bone
    d = dict(name=pb.name, parent=pb.parent.name if pb.parent else None, deform=b.use_deform, hide=b.hide, select_ok=not b.hide_select, collections=[c.name for c in b.collections],
             coll_visible=any(c.is_visible for c in b.collections), shape=pb.custom_shape.name if pb.custom_shape else None, rotmode=pb.rotation_mode,
             lock_rot=list(pb.lock_rotation), lock_loc=list(pb.lock_location), lock_scale=list(pb.lock_scale), lock_rotw=pb.lock_rotation_w,
             head=[round(x,4) for x in b.head_local], tail=[round(x,4) for x in b.tail_local], connect=b.use_connect, inherit_rot=b.use_inherit_rotation,
             cons=[(c.type, c.name, round(c.influence,3), getattr(c,'subtarget','') if hasattr(c,'subtarget') else '', c.mute) for c in pb.constraints],
             props={k: (pb[k] if isinstance(pb[k], (int, float, str)) else repr(pb[k])) for k in pb.keys()},
             color=pb.color.palette if hasattr(pb,'color') else None, bcolor=b.color.palette if hasattr(b,'color') else None)
    B.append(d)
out["bones"] = B
dr = []
if rig.animation_data:
    for f in rig.animation_data.drivers:
        dr.append((f.data_path, f.array_index, f.driver.expression, [(v.name, [(t.id.name if t.id else None, t.data_path, t.bone_target, t.transform_type) for t in v.targets]) for v in f.driver.variables]))
out["drivers"] = dr
json.dump(out, open("D:/bfa_spikes_work/7171-measure/per_rig/sky/results/rig_dump.json", "w"), indent=1, default=repr)
print("DUMPED", len(B))
