"""Review 2: does this build re-open a file it saved itself when that file holds a Toolbar editor (BFA-only space)?
Saves only into review2/work."""
import bpy, os
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "work", "selfsave_toolbar.blend")
types = sorted({a.type for s in bpy.data.screens for a in s.areas})
print("area types in factory startup:", types)
scr = bpy.data.screens[0]
has_tb = any(a.type == 'TOOLBAR' for s in bpy.data.screens for a in s.areas)
if not has_tb:
    # turn one area of the first screen into a Toolbar editor
    a = scr.areas[0]
    try:
        a.type = 'TOOLBAR'; print("set area to TOOLBAR")
    except Exception as e:
        print("cannot set TOOLBAR:", e)
bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
for kw in (dict(load_ui=False), dict(load_ui=True)):
    try:
        bpy.ops.wm.open_mainfile(filepath=out, **kw); print("SELF OPEN OK", kw)
    except Exception as e:
        print("SELF OPEN FAIL", kw, str(e).replace("\n", " ")[:200])
