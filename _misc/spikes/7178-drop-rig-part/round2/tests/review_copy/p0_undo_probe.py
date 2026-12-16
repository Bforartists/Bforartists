"""Probe: can the undo system run headless? (ed.undo_push to start it, then ed.undo with a window/screen override)"""
import bpy
wm = bpy.context.window_manager
print("PROBE windows", len(wm.windows), [w.screen.name for w in wm.windows])
bpy.ops.ed.undo_push(message="start")
o = bpy.data.objects.new("probe_empty", None)
bpy.context.scene.collection.objects.link(o)
bpy.ops.ed.undo_push(message="add empty")
print("PROBE before undo", "probe_empty" in bpy.data.objects)
w = wm.windows[0] if wm.windows else None
try:
    if w is not None:
        with bpy.context.temp_override(window=w, screen=w.screen):
            print("PROBE poll", bpy.ops.ed.undo.poll())
            bpy.ops.ed.undo()
    else:
        bpy.ops.ed.undo()
    print("PROBE after undo", "probe_empty" in bpy.data.objects)
except Exception as ex:
    print("PROBE undo failed:", ex)
