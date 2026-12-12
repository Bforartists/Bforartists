import bpy
names = set(i.identifier for i in bpy.types.UILayout.bl_rna.functions['operator'].parameters['icon'].enum_items)
for n in ("BONE_DATA","ARMATURE_DATA","CHECKMARK","X","TOOL_SETTINGS","GIZMO","CANCEL","FILE_TICK","LOOP_BACK","ARROW_LEFTRIGHT","SNAP_ON","MOD_ARMATURE","CON_ARMATURE","OUTLINER_OB_ARMATURE","BONE_DATA","MOD_BUILD","PLAY","FLIP","RECOVER_LAST","PIVOT_BOUNDBOX","UV_SYNC_SELECT","OBJECT_ORIGIN","BONE_DATA","ARMATURE_DATA","GROUP_BONE","POSE_HLT","EDITMODE_HLT","CHECKBOX_HLT","ERROR","INFO"):
    print(n, n in names)
print(len(names))
