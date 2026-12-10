import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/scripts"))
import plain as pl, numpy as np, pprint
R, m, g, p = pl.make_rig("A")
print("joints", R.S.N, "scale", R.scale, "height", R.height, "K", R.K)
rest = pl.joints(R); print("rest vs puppet", np.abs(rest - R.S.P0).max()*1e3)
pl.define_part(R, "footL", ["mixamorig:LeftFoot","mixamorig:LeftToeBase","mixamorig:LeftToe_End","mixamorig:LeftToe_End.tip"])
pl.define_part(R, "footR", ["mixamorig:RightFoot","mixamorig:RightToeBase","mixamorig:RightToe_End","mixamorig:RightToe_End.tip"])
solver = R.make_solver()
pose = R.rest_pose(); dj = R.S.idx["mixamorig:LeftHand.tip"]
tgt = R.S.P0[dj] + np.array([-0.15, -0.1, 0.1])
r = pl.drag(R, solver, pose, dj, tgt, ["footL","footR"])
print({k: v for k, v in r.items() if not k in ("puppet_pose","rig_P")})
