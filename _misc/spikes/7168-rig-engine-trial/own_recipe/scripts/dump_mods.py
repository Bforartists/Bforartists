import bpy,sys
for o in bpy.data.objects:
    if o.type=='MESH' and (o.name.startswith("RGF") or "mesh" in o.name) and not o.name.startswith("WGT"):
        print("MODS",o.name,len(o.data.vertices),len(o.vertex_groups),[(m.type,m.show_viewport,m.show_render,getattr(m,"levels",None),getattr(m,"render_levels",None),getattr(m,"use_deform_preserve_volume",None),getattr(m,"use_bone_envelopes",None)) for m in o.modifiers])
