import bpy
print("DOC", bpy.ops.action.select_by_type.__doc__ if hasattr(bpy.ops.action.select_by_type,'__doc__') else None)
print("RNA", bpy.ops.action.select_by_type.get_rna_type().properties.keys())
for p in bpy.ops.action.select_by_type.get_rna_type().properties: print("P", p.identifier, getattr(p,'enum_items',None) and list(p.enum_items.keys()))
print("DSfilters", [p.identifier for p in bpy.types.DopeSheet.bl_rna.properties])
