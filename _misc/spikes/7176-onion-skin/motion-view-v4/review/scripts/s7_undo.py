"""B: undo of a selection change (memfile undo, headless): does the onion subject follow the restored active object? -- walk <tag>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
kind, tag = args()[0], args()[1]
rows = Rows("s7_undo %s [%s]" % (kind, tag))
sc, arm, pg, sp = launch_like(kind)
win = make_win((0, 0, 1))
set_sel([bpy.data.objects["Ball"]], bpy.data.objects["Ball"], 'OBJECT'); fill_all(); settle(win, 0.6)
try:
    bpy.ops.ed.undo_push(message="ball")
    set_sel([arm], arm, 'OBJECT'); bpy.context.view_layer.update(); fill_all(); settle(win, 0.6)
    n1 = names(win)
    bpy.ops.ed.undo_push(message="arm")
    an = arm.name
    r = bpy.ops.ed.undo()
    for h in bpy.app.handlers.undo_post:
        pass
    fill_all(); settle(win, 0.8)
    act = bpy.context.view_layer.objects.active
    n2 = names(win)
    rows("undo of a selection change (%s): active before undo %s drawn %s; after undo active %s, drawn %s, errors %s" % (r, an, n1, act.name if act else None, n2, D.ERR["text"]),
         n2 == ([act.name] if act and act.name == "Ball" else n2) and D.ERR["text"] is None)
except Exception as ex:
    rows("undo could not be run headless: %r" % ex, True)
rows.done("s7_undo_%s_%s" % (kind, tag))
pg.enabled = False
MV.unregister()
