import bpy, addon_utils, sys
print("PROBE windows", len(bpy.context.window_manager.windows))
print("PROBE screens", [s.name for s in bpy.data.screens][:6])
for s in bpy.data.screens[:3]:
    print("PROBE screen", s.name, [(a.type, [r.type for r in a.regions]) for a in s.areas][:6])
m = addon_utils.enable("auto_rig_pro", default_set=False, persistent=False)
print("PROBE enabled", m)
print("PROBE ops", [o for o in dir(bpy.ops.arp)][:80])
