import bpy, sys, json
sys.path.insert(0, "D:/bfa_spikes_work/7171-measure/per_rig/sky/code")
import rigload
rigload.open_rig("sky")
rig = rigload.find_armature(None)
out = {}
sets=[]
for s in rig["selection_sets"]:
    sets.append(dict(name=s.get("name"), bones=[b.get("name") for b in s.get("bone_ids",[])]))
out["selection_sets"]=sets
act = rig.animation_data.action
chs=[]
def fcs(a):
    if hasattr(a,'fcurves'): return list(a.fcurves)
    r=[]
    for l in a.layers:
        for s in l.strips:
            for cb in s.channelbags: r+=list(cb.fcurves)
    return r
for f in fcs(act): chs.append((f.data_path,f.array_index,len(f.keyframe_points)))
out["action_channels"]=chs
out["frame_range"]=list(act.frame_range)
out["frame"]=bpy.context.scene.frame_current
out["rotmode"]={pb.name:pb.rotation_mode for pb in rig.pose.bones if pb.rotation_mode!='QUATERNION'}
out["mesh_vgroups"]=[(o.name,len(o.vertex_groups)) for o in bpy.data.objects if o.type=='MESH']
# bone group colour & the widgets
json.dump(out, open("D:/bfa_spikes_work/7171-measure/per_rig/sky/results/rig_dump2.json","w"), indent=1, default=repr)
print("OK")
