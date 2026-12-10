import sys, os, math
CODE = os.environ["PUPPET_CODE"]
for p in (CODE + "/solver", CODE): sys.path.insert(0, p)
import numpy as np, bpy, mathutils, puppet as pp
R = pp.Rig(sys.argv[sys.argv.index("--") + 1], os.environ["TEMP"]); S = R.S
for c, ax, d, jn in (("Ctrl_Leg_FK_Left", (1, 0, 0), 50, "foot_L"), ("Ctrl_Leg_FK_Left", (1, 0, 0), -50, "foot_L"), ("Ctrl_ForeArm_FK_Right", (0, 0, 1), 60, "hand_R"), ("Ctrl_ForeArm_FK_Right", (0, 0, 1), -60, "hand_R")):
    R.clear_animation(); R.reset_pose("fk"); R.vl.update(); P0 = R.joint_world()[0].copy()
    pb_ = R.pb[c]; q = mathutils.Quaternion(ax, math.radians(d))
    if pb_.rotation_mode == 'QUATERNION': pb_.rotation_quaternion = q @ pb_.rotation_quaternion
    else: pb_.rotation_euler = (q @ pb_.rotation_euler.to_quaternion()).to_euler(pb_.rotation_mode)
    print('MODE', c, pb_.rotation_mode); R.vl.update()
    P = R.joint_world()[0]; j = S.idx[jn]; dv = (P[j] - P0[j]) * 1000; mid = S.parent[j]
    pu = R.read_pose(clamp=False)[0]; h = float(pu.rv[mid] @ S.hinge_axis_loc[mid]); off = np.linalg.norm(pu.rv[mid] - h * S.hinge_axis_loc[mid])
    print("DIR %s %+d: %s moves fwd %.0f up %.0f lat %.0f mm; hinge coord %.1f deg (limits %.1f..%.1f), off-axis %.1f deg" % (c, d, jn, dv @ R.fwd, dv @ R.up, dv @ np.cross(R.up, R.fwd), math.degrees(h), math.degrees(S.hlo[mid]), math.degrees(S.hhi[mid]), math.degrees(off)))
