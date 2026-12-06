import bpy, os
bpy.ops.wm.open_mainfile(filepath=os.path.join(os.path.dirname(os.path.abspath(__file__)), "p5_shot.blend"))
ob = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.override_library][0]
print("override props:", [(p.rna_path, [op.operation for op in p.operations]) for p in ob.override_library.properties])
ad = ob.animation_data
print("tweak", ad.use_tweak_mode, "action", ad.action and ad.action.name, "slot", ad.action_slot and ad.action_slot.identifier, "blend", ad.action_blend_type, "tmp storage", ad.action_tweak_storage)
