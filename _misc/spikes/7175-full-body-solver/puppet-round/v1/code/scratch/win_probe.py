import bpy, sys, os
def tick():
    w = bpy.context.window_manager.windows[0]
    print("WINDOWS", len(bpy.context.window_manager.windows), "size", w.width, w.height, "screen", w.screen.name, "workspace", w.workspace.name)
    for a in w.screen.areas: print("AREA", a.type, a.x, a.y, a.width, a.height, [ (r.type, r.x, r.y, r.width, r.height) for r in a.regions if r.type=='WINDOW'])
    print("has event_simulate", hasattr(w, "event_simulate"), "gpu backend", __import__('gpu').platform.backend_type_get(), __import__('gpu').platform.renderer_get())
    sys.stdout.flush()
    bpy.ops.wm.quit_blender()
    return None
bpy.app.timers.register(tick, first_interval=2.0)
