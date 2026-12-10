"""which hand-made control change is read wrongly: apply one change at a time to the FK copy, compare the kit's read (clamped and unclamped) with the rig, and run a touch (press, no movement)"""
import sys, os, math, json
CODE = os.environ["PUPPET_CODE"]
for p in (CODE + "/solver", CODE): sys.path.insert(0, p)
import numpy as np, bpy, mathutils, puppet as pp
mp = sys.argv[sys.argv.index("--") + 1]
R = pp.Rig(mp, os.environ["TEMP"]); S = R.S
SOLV = R.make_solver("puppet")
def mesh():
    dg = bpy.context.evaluated_depsgraph_get(); ob = bpy.data.objects[R.map["meshes"][0]].evaluated_get(dg); a = np.empty(len(ob.data.vertices) * 3); ob.data.vertices.foreach_get("co", a); return a.reshape(-1, 3) @ np.array(ob.matrix_world)[:3, :3].T
def rot(c, axis, deg):
    pb_ = R.pb[c]; q = mathutils.Quaternion(axis, math.radians(deg))
    if pb_.rotation_mode == 'QUATERNION': pb_.rotation_quaternion = q @ pb_.rotation_quaternion
    else: pb_.rotation_euler = (q @ pb_.rotation_euler.to_quaternion()).to_euler(pb_.rotation_mode)
cases = [("Ctrl_ForeArm_FK_Right", (1, 0, 0), 10), ("Ctrl_ForeArm_FK_Right", (1, 0, 0), 20), ("Ctrl_ForeArm_FK_Right", (0, 1, 0), 90), ("Ctrl_ForeArm_FK_Right", (0, 0, 1), 8), ("Ctrl_Leg_FK_Left", (0, 1, 0), 10), ("Ctrl_Leg_FK_Left", (1, 0, 0), 8), ("Ctrl_Leg_FK_Left", (0, 0, 1), 10)]
for c, ax, d in cases:
    R.clear_animation(); R.reset_pose("fk"); R.vl.update(); rot(c, ax, d); R.vl.update()
    P_rig = R.joint_world()[0]; pc = R.read_pose()[0]; pu = R.read_pose(clamp=False)[0]
    dc = np.linalg.norm(np.asarray(pc.P) - P_rig, axis=1) * 1e3; du = np.linalg.norm(np.asarray(pu.P) - P_rig, axis=1) * 1e3
    X0 = mesh(); dj = S.idx["hand_end_R"] if "Arm" in c or "Hand" in c else S.idx["head_end"]
    sess = pp.DragSession(R, SOLV, "fk", pinned=[]).press(pc.copy(), dj, pin_specs=[dict(joint=n, kind="both") for n in ("foot_L", "foot_R")], locks=[], authored=False)
    for _ in range(3): sess.step(R.to_world(P_rig[dj]))
    sess.release(); touch = float(np.linalg.norm(mesh() - X0, axis=1).max() * 1e3)
    print("CASE %-24s axis %s %4d deg: read clamped vs rig %6.1f mm (%s), unclamped %6.1f mm, touch %6.1f mm" % (c, ax, d, dc.max(), S.names[int(dc.argmax())], du.max(), touch))
