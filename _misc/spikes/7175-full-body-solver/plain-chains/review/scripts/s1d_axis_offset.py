"""How far off the axis must the cursor be for a straight chain to bend? C1, base pinned, target 0.7 of the length along the axis plus a sideways offset."""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/review/scripts"))
from variants import *
R, m = build("C1_axis3"); S = R.S; ix = S.idx
R.map["pins"]["parts"]["base"] = ["upper"]; solver = R.make_solver()
out = []
for off in (0.0, 1e-10, 1e-9, 1e-8, 1e-7, 1e-6, 1e-4):
    for axis in ((0, 0, 1), (0, 1, 0)):
        zero_pose(R)
        P = J(R); t = P[ix["upper"]] + 0.7 * (P[ix["hand.tip"]] - P[ix["upper"]]) + off * np.array(axis, float)
        r = drag(R, solver, ix["hand.tip"], t, ["base"])
        out.append(dict(offset_m=off, offset_axis=axis, rig_miss_mm=r["miss"])); print("offset %.0e m along %s: miss %.2f mm" % (off, axis, r["miss"]))
dump(RV + "out/s1d_axis_offset_C1.json", out)
