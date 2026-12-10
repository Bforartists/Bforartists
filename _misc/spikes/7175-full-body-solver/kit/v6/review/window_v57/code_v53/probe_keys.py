"""M51 probe: which plain letter keys are bound in the keymaps that are live in Pose Mode (run in a window: keymaps are empty in background mode)"""
import bpy, json, sys
def go():
    wm = bpy.context.window_manager; kc = wm.keyconfigs.active; out = dict(keyconfig=kc.name, hits={})
    for km in kc.keymaps:
        for it in km.keymap_items:
            if it.active and len(it.type) == 1 and it.type.isalpha() and not (it.ctrl or it.shift or it.alt or it.oskey or it.any):
                out["hits"].setdefault(it.type, []).append((km.name, it.idname, it.value))
    json.dump(out, open(sys.argv[sys.argv.index("--") + 1], "w"), indent=1)
    bpy.ops.wm.quit_blender(); return None
bpy.app.timers.register(go, first_interval=3.0)
