"""Windowed: open demo, Image Editor + Outliner(Blender File). env: DEMO, OUT (png prefix), CLICK_X, CLICK_Y (window coords of browse button, optional)
Step 1 screenshot of layout, optionally step 2 click the browse button and screenshot with the popup open."""
import os, bpy
demo = os.environ["DEMO"]; out = os.environ["OUT"]
cx = os.environ.get("CLICK_X"); cy = os.environ.get("CLICK_Y")
bpy.ops.wm.open_mainfile(filepath=demo)
win = bpy.context.window_manager.windows[0]
scr = win.screen
state = {"n": 0}

def area_of(t):
    return [a for a in scr.areas if a.type == t]

def step():
    n = state["n"]; state["n"] += 1
    if n == 0:
        views = area_of('VIEW_3D'); 
        big = max(scr.areas, key=lambda a: a.width * a.height)
        big.type = 'IMAGE_EDITOR'
        big.spaces.active.image = bpy.data.images["Matte_01"]
        pr = area_of('PROPERTIES')[0]; pr.type = 'OUTLINER'
        oul = pr
        oul.spaces.active.display_mode = 'LIBRARIES'
        for a in area_of('PROPERTIES') + area_of('TIMELINE'):
            pass
        win.screen.areas  # keep
        state["img_area"] = big; state["oul"] = oul
        return 0.5
    if n == 1:
        oul = state["oul"]
        reg = [r for r in oul.regions if r.type == 'WINDOW'][0]
        with bpy.context.temp_override(window=win, area=oul, region=reg):
            for _ in range(4):
                bpy.ops.outliner.show_one_level(open=True)
        oc = os.environ.get("OUL_CLICK")
        if oc:
            x, y = [int(v) for v in oc.split(",")]
            win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
            win.event_simulate(type='LEFTMOUSE', value='PRESS', x=x, y=y)
            win.event_simulate(type='LEFTMOUSE', value='RELEASE', x=x, y=y)
        return 0.5
    if n == 2:
        bpy.ops.screen.screenshot(filepath=out + "_layout.png")
        a = state["img_area"]
        print("IMG AREA", a.x, a.y, a.width, a.height, "win", win.width, win.height)
        for r in a.regions: print(" region", r.type, r.x, r.y, r.width, r.height)
        o = state["oul"]; print("OUL", o.x, o.y, o.width, o.height)
        if cx is None:
            bpy.ops.wm.quit_blender()
            return None
        x, y = int(cx), int(cy)
        win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
        return 0.5
    if n == 3:
        x, y = int(cx), int(cy)
        win.event_simulate(type='LEFTMOUSE', value='PRESS', x=x, y=y)
        win.event_simulate(type='LEFTMOUSE', value='RELEASE', x=x, y=y)
        return 1.0
    if n == 4:
        bpy.ops.screen.screenshot(filepath=out + "_dropdown.png")
        return 0.5
    if n == 5:
        bpy.ops.wm.quit_blender()
        return None
bpy.app.timers.register(step, first_interval=1.5)
