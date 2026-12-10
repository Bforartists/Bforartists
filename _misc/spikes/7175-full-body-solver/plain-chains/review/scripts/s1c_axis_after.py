"""Same axis drag on C1, but after another drag and a reset to rest (as in a working session)."""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/review/scripts"))
from variants import *
R, m = build("C1_axis2"); S = R.S; ix = S.idx
R.map["pins"]["parts"]["base"] = ["upper"]; solver = R.make_solver()
t_axis = np.array([0.49, 0.0, 1.4])
for first in (None, np.array([0.08, -0.05, 1.4]), np.array([0.3, -0.4, 1.6])):
    zero_pose(R)
    if first is not None: drag(R, solver, ix["hand.tip"], first, ["base"]); zero_pose(R)
    pose = R.read_pose()[0]
    Ps = J(R)
    r = drag(R, solver, ix["hand.tip"], t_axis, ["base"], pose=pose)
    print("first drag", first, "| rv max after reset %.3e rad | joints off rest %.3e mm | axis drag miss %.2f mm" % (np.abs(pose.rv).max(), mm(Ps, S.P0), r["miss"]))
    print("   quats", [tuple(round(x, 9) for x in p.rotation_quaternion) for p in R.ob.pose.bones][:1])
