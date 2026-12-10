import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, rv
OUT = sys.argv[sys.argv.index("--") + 1]
G = rv.init("steps", OUT); C = G["C"]
bpy.ops.ed.undo_push(message="a")
def t(l):
    try: bpy.ops.ed.undo(); print("DBG", l, "undo ok", flush=True)
    except Exception as e: print("DBG", l, "FAIL", str(e)[:80], flush=True)
t("after init")
bpy.ops.ed.undo_push(message="b"); rv.at(17); bpy.ops.puppet.pie_action(what="KEY_CONTACT_LOC", joint="mixamorig:LeftFoot"); t("after pie")
print("DBG ctx", bpy.context.screen, bpy.context.window, bpy.context.area, bpy.context.mode)
