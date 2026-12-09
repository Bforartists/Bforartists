import bpy, sys, json
sys.path.insert(0, "D:/bfa_spikes_work/7171-measure/per_rig/rain/code")
import rigload
rigload.open_rig("rain"); rig = rigload.find_armature(None)
print("TEXTS", [(t.name, len(t.as_string())) for t in bpy.data.texts])
ad = rig.data.animation_data
print("armature data drivers:", ad and len(ad.drivers), [d.data_path for d in ad.drivers][:20] if ad else None)
for t in bpy.data.texts:
    if t.name in ("rain.py","cloudrig.py"):
        s=t.as_string()
        open("D:/bfa_spikes_work/7171-measure/per_rig/rain/out/text_%s"%t.name,"w").write(s)
print("meshes:", [(o.name, len(o.data.vertices), [m.type for m in o.modifiers]) for o in bpy.data.objects if o.type=='MESH'])
print("objs hidden", [(o.name,o.hide_viewport,o.hide_get()) for o in bpy.data.objects if o.type=='MESH'][:25])
for n in ("DEF-Spine1","DEF-Spine2","DEF-Spine3","DEF-Hand.L","DEF-Thigh1.L","DEF-Forearm1.L"):
    b=rig.data.bones[n]; print(n,"bbone_segments",b.bbone_segments,"handle",b.bbone_handle_type_start,b.bbone_handle_type_end,b.bbone_custom_handle_start and b.bbone_custom_handle_start.name,b.bbone_custom_handle_end and b.bbone_custom_handle_end.name)
# which selectable-visible controls: count visible bone with shapes
vis=[b.name for b in rig.data.bones if any(c.is_visible for c in b.collections) and not b.hide]
print("visible bones in default state:", len(vis)); print(vis)
pb=rig.pose.bones
print("Properties_IKFK props", {k:pb["Properties_IKFK"][k] for k in pb["Properties_IKFK"].keys()})
print("Properties_Face props", {k:pb["Properties_Face"][k] for k in pb["Properties_Face"].keys()})
