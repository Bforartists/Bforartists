import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import rv_common as RC
A = sys.argv[sys.argv.index("--") + 1:]
G = RC.init(A[0], "rigify", A[1]); C, R, S, J, PW = G["C"], G["R"], G["S"], G["J"], G["PW"]
PW.register(G["MAP"], os.environ["TEMP"]); R = C.R; S = R.S; G["R"] = R; G["S"] = S
R.reset_pose("fk"); R.vl.update(); C.init_snap = C.snap_all(); C.save_pins(); bpy.ops.ed.undo_push(message="ready")
TOOL=[True]; PW.puppet_tool_now = lambda: TOOL[0]
PW.tool_sync(); m = bpy.data.objects["META BIPED Light"]
print("PROBE hidden", m.hide_get(), "flag", m.get(PW.HID_KEY))
RC.drag(J["hand_R"], RC.vec("up", 0.15), n=8); bpy.ops.ed.undo_push(message="drag A")
RC.drag(J["hand_L"], RC.vec("up", 0.15), n=8); bpy.ops.ed.undo_push(message="drag B")
TOOL[0]=False; PW.tool_sync(); print("PROBE after leave", m.hide_get(), m.get(PW.HID_KEY))
bpy.ops.ed.undo(); m = bpy.data.objects["META BIPED Light"]
print("PROBE after undo", m.hide_get(), m.get(PW.HID_KEY), "core ready", C.ready, C.R.ob.name)
