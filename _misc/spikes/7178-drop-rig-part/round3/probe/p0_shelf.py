"""Live probe: which asset shelf is active in the 3D View in Object Mode once the round 2 module is registered. Quits by itself."""
import bpy, sys, os, json
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(W), "7178_drop_part_v2", "code"))
import bfa_rig_drop
bfa_rig_drop.register()
out = {"steps": []}
def shelf_info():
    win = bpy.context.window_manager.windows[0]
    for area in win.screen.areas:
        if area.type == 'VIEW_3D':
            area.spaces.active.show_region_asset_shelf = True
            regs = {r.type: (r.x, r.y, r.width, r.height) for r in area.regions}
            reg = [r for r in area.regions if r.type == 'ASSET_SHELF']
            name = None
            if reg:
                with bpy.context.temp_override(window=win, area=area, region=reg[0]):
                    sh = getattr(bpy.context, "asset_shelf", None)
                    name = sh.bl_idname if sh else None
            return {"active_shelf": name, "regions": regs, "mode": bpy.context.mode}
step = [0]
def tick():
    step[0] += 1
    try:
        if step[0] == 1:
            out["steps"].append(shelf_info()); return 1.5
        if step[0] == 2:
            out["steps"].append(shelf_info())
            out["types"] = [c.__name__ for c in bpy.types.AssetShelf.__subclasses__()]
            # hypothesis test: switch the built-in object shelf's poll off and look again
            bpy.types.VIEW3D_AST_object.poll = classmethod(lambda cls, context: False)
            for a in bpy.context.window_manager.windows[0].screen.areas: a.tag_redraw()
            return 1.5
        if step[0] == 3:
            out["steps"].append(shelf_info())
            bpy.ops.screen.screenshot(filepath=os.path.join(W, "probe", "p0_shelf.png"))
            return 0.5
    except Exception as e:
        out["error"] = repr(e)
    json.dump(out, open(os.path.join(W, "probe", "p0_shelf.json"), "w"), indent=1)
    bpy.ops.wm.quit_blender()
    return None
bpy.app.timers.register(tick, first_interval=3.0)
