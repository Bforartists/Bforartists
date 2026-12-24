import bpy
src=[o for o in bpy.data.objects if o.type=='ARMATURE' and o.name.startswith("RIG")][0]
ad=src.animation_data
print("DRV", len(ad.drivers), src.name)
for fc in list(ad.drivers)[:60]:
    if ".L" in fc.data_path:
        print(fc.data_path, [ (v.name, v.type, [(t.id.name if t.id else None, t.data_path, t.bone_target) for t in v.targets[:1]]) for v in fc.driver.variables][:2])
