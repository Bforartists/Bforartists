import bpy
fn = bpy.types.UILayout.bl_rna.functions['operator']; print("PARAMS", [p.identifier for p in fn.parameters])
icons = {i.identifier for i in bpy.types.UILayout.bl_rna.functions['label'].parameters['icon'].enum_items}
for n in ("PINNED","UNPINNED","CON_ROTLIKE","CON_ROTLIMIT","LOCKED","UNLOCKED","DECORATE_LOCKED","X","TRASH","PAUSE","CANCEL","CON_LOCLIMIT","SNAP_ON","CHECKMARK","ERROR","CHECKBOX_HLT","REC","FILE_TICK","CON_LOCKTRACK","MOD_ARMATURE","CON_TRANSFORM","TIME","NLA","ARMATURE_DATA","HOLDOUT_ON","LOOP_BACK","PLAY", "FREEZE"):
    print("ICON", n, n in icons)
print("PIE", hasattr(bpy.types.UILayout, "menu_pie"))
