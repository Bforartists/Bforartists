import bpy, sys, os
p = os.path.join(bpy.utils.system_resource('SCRIPTS'), "presets", "keyconfig", "Bforartists.py")
print(os.path.exists(p), bpy.utils.keyconfig_set(p))
wm = bpy.context.window_manager
wm.keyconfigs.update()
for n in ("addon", "default", "active", "user"):
    k = getattr(wm.keyconfigs, n); print(n, k and k.name, k and len(k.keymaps), "Object Non-modal" in k.keymaps if k else None)
km = wm.keyconfigs.user.keymaps.get("Object Non-modal")
print([(i.type, i.shift, i.properties.mode) for i in km.keymap_items if i.idname == "object.mode_set"] if km else None)
