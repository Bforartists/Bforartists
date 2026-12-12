import bpy, sys
for o in bpy.data.objects:
    ad = o.animation_data
    print("INFO", o.name, o.type, o.parent.name if o.parent else None, [m.type + ":" + str(getattr(m, "object", None) and m.object.name) for m in o.modifiers],
          "act" if ad and ad.action else "-", len(o.constraints), [c.name for c in o.users_collection], o.mode)
print("INFO active", bpy.context.view_layer.objects.active, bpy.context.scene.frame_start, bpy.context.scene.frame_end)
