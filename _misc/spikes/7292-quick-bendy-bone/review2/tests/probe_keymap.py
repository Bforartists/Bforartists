import bpy
wm = bpy.context.window_manager
for kc in (wm.keyconfigs.active, wm.keyconfigs.default, wm.keyconfigs.user):
    print("KC", kc.name if kc else None)
kc = wm.keyconfigs.user
for kmn in ("3D View", "Pose", "Object Mode", "3D View Generic", "Window", "Screen"):
    km = kc.keymaps.get(kmn)
    if not km: print("no", kmn); continue
    for kmi in km.keymap_items:
        if kmi.idname in ("transform.translate", "transform.rotate", "ed.undo", "wm.call_menu", "view3d.select_circle") and kmi.active:
            print(kmn, kmi.idname, kmi.type, kmi.value, kmi.ctrl, kmi.shift, kmi.alt, kmi.any)
