import bpy
ic=[i.identifier for i in bpy.types.UILayout.bl_rna.functions['operator'].parameters['icon'].enum_items]
print(len(ic)); print([i for i in ic if any(k in i for k in ('BONE','STRETCH','BEND','CURVE','IPO','SPRING','ARMATURE','SNAKE','REMOVE','DELETE','ADD'))])
