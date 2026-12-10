import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import rv_common as RC
A = sys.argv[sys.argv.index("--") + 1:]
G = RC.init(A[0], "rigify", A[1]); C, R, S, J, PW = G["C"], G["R"], G["S"], G["J"], G["PW"]
R.reset_pose("ik"); R.vl.update(); C.init_snap = C.snap_all()
pb = R.pb["torso"]; pb.location = (0, 0, -0.08); R.vl.update()
bpy.ops.ed.undo_push(message="a")
P0 = R.joint_world()[0].copy()
pb.location = (0, 0.1, -0.08); R.vl.update(); bpy.ops.ed.undo_push(message="b")
P1 = R.joint_world()[0].copy()
bpy.ops.ed.undo(); R.rebind(); Pa = R.joint_world()[0].copy()
R.vl.update(); Pa2 = R.joint_world()[0].copy()
bpy.ops.ed.redo(); R.rebind(); Pb = R.joint_world()[0].copy(); R.vl.update(); Pb2 = R.joint_world()[0].copy()
f = lambda a, b: float(np.abs(a - b).max() / R.K * 1e3)
print("PROBE undo: before-update vs P0 %.1f, after-update %.1f; redo: before-update vs P1 %.1f, after %.1f" % (f(Pa, P0), f(Pa2, P0), f(Pb, P1), f(Pb2, P1)))
bpy.ops.wm.quit_blender()
