"""Windowed: show a multilayer EXR in the Image Editor, list layers/passes, try a brush stroke.
env: EXR, OUT (png prefix), PACK=1 to pack first, LAYER (index to select, optional)"""
import os, bpy
exr = os.environ["EXR"]; out = os.environ["OUT"]; pack = os.environ.get("PACK") == "1"
win = bpy.context.window_manager.windows[0]; scr = win.screen
big = max(scr.areas, key=lambda a: a.width * a.height)
big.type = 'IMAGE_EDITOR'
sp = big.spaces.active
im = bpy.data.images.load(exr); im.use_fake_user = True
sp.image = im
st = {"n": 0}
def log(*a): print("TRY", *a, flush=True)
def step():
    n = st["n"]; st["n"] += 1
    if n == 0:
        # dismiss the startup splash (leaving it with the mouse closes it)
        for x in (900, 500, 200, 100):
            win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=400)
        win.event_simulate(type='ESC', value='PRESS', x=100, y=400)
        win.event_simulate(type='ESC', value='RELEASE', x=100, y=400)
        return 1.5
    n -= 1
    if n == 0:
        if pack:
            im.pack()
        iu = sp.image_user
        log("type", im.type, "size", tuple(im.size), "packed", im.packed_file is not None)
        log("image_user props", [p.identifier for p in iu.bl_rna.properties if "layer" in p.identifier or "pass" in p.identifier])
        log("layer", iu.multilayer_layer, "pass", iu.multilayer_pass, "view", iu.multilayer_view if hasattr(iu, "multilayer_view") else None)
        return 1.0
    if n == 1:
        bpy.ops.screen.screenshot(filepath=out + "_view.png")
        sp.mode = 'PAINT'
        log("mode", sp.mode)
        return 1.0
    if n == 2:
        reg = [r for r in big.regions if r.type == 'WINDOW'][0]
        cx = reg.x + reg.width // 2; cy = reg.y + reg.height // 2
        win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=cx, y=cy)
        win.event_simulate(type='LEFTMOUSE', value='PRESS', x=cx, y=cy)
        for k in range(1, 30):
            win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=cx + k * 6, y=cy + k * 2)
        win.event_simulate(type='LEFTMOUSE', value='RELEASE', x=cx + 180, y=cy + 60)
        return 1.0
    if n == 3:
        log("after stroke: is_dirty", im.is_dirty)
        bpy.ops.screen.screenshot(filepath=out + "_painted.png")
        if os.environ.get("SAVE") == "1":
            reg = [r for r in big.regions if r.type == 'WINDOW'][0]
            with bpy.context.temp_override(window=win, area=big, region=reg, space_data=sp):
                try:
                    r = bpy.ops.image.save()
                    log("image.save ->", r, "is_dirty after", im.is_dirty)
                except Exception as e:
                    log("image.save failed:", str(e).strip()[:300])
        return 0.5
    if n == 4:
        bpy.ops.wm.quit_blender(); return None
bpy.app.timers.register(step, first_interval=2.0)
