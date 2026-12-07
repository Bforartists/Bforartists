import bpy, json, sys
bpy.ops.wm.open_mainfile(filepath="D:/bfa_spikes_work/7171-measure/rigs/rigify_human.blend", load_ui=False, use_scripts=False)
rig = bpy.data.objects["rig"]; arm = rig.data
out = dict(collections=[], bones={})
for c in arm.collections_all:
    out["collections"].append(dict(name=c.name, visible=c.is_visible, visible_self=getattr(c,"is_visible_ancestors",None), parent=c.parent.name if c.parent else None, bones=[b.name for b in c.bones], props={k: (v if isinstance(v,(int,float,str)) else str(v)) for k,v in c.items()}))
for pb in rig.pose.bones:
    b = pb.bone
    out["bones"][pb.name] = dict(parent=b.parent.name if b.parent else None, connected=b.use_connect, deform=b.use_deform, hide=b.hide, hide_select=b.hide_select,
        colls=[c.name for c in b.collections], vis=any(c.is_visible for c in b.collections), shape=pb.custom_shape.name if pb.custom_shape else None,
        lock_rot=list(pb.lock_rotation), lock_loc=list(pb.lock_location), lock_scale=list(pb.lock_scale), rmode=pb.rotation_mode,
        cons=[(c.type, c.name, round(c.influence,3), getattr(c,'subtarget',None)) for c in pb.constraints], props={k: (v if isinstance(v,(int,float,str)) else str(v)) for k,v in pb.items() if not k.startswith('_')},
        head=list(b.head_local), tail=list(b.tail_local), roll_len=b.length, color=pb.color.palette, bone_color=b.color.palette)
out["rig_props"] = {k: (v if isinstance(v,(int,float,str)) else str(v)) for k,v in rig.items()}
out["actions"] = [a.name for a in bpy.data.actions]
out["pose_position"] = arm.pose_position
out["rigui"] = [t.name for t in bpy.data.texts]
json.dump(out, open("D:/bfa_spikes_work/7171-measure/per_rig/rigify/results/rig_dump.json","w"), indent=1)
print("DUMPED", len(out["bones"]))
