import bpy
rig = bpy.data.objects["RC RIG BIPED Light"]
g = rig["RGC_Armature_GrupsProps"][0]
print("RAW", {k: (v if not hasattr(v,'to_dict') else v.to_dict()) for k,v in g.items()})
print("RNA", [p.identifier for p in rig.RGC_Armature_GrupsProps[0].bl_rna.properties][:80])
