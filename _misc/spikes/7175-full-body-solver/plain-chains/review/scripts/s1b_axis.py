"""Straight chain dragged exactly along its own axis: start pose made in memory (exact rest) against the pose read from the rig (what a tool does)."""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/review/scripts"))
from variants import *
S_ = args()[0]
R, m = build(S_ + "_axis"); S = R.S; ix = S.idx
base = {"C1": "upper", "C2": "tail1"}[S_]; end = {"C1": "hand.tip", "C2": "tail6.tip"}[S_]
R.map["pins"]["parts"]["base"] = [base]; solver = R.make_solver()
out = []
for frac in (0.9, 0.7, 0.5):
    for src in ("rest_pose (exact, as the tester)", "read from the rig (as a tool)"):
        for pinned in (["base"], []):
            zero_pose(R)
            pose = R.rest_pose() if src.startswith("rest") else R.read_pose()[0]
            rvmax = float(np.abs(pose.rv).max())
            P0 = S.P0; t = P0[ix[base]] + frac * (P0[ix[end]] - P0[ix[base]])
            r = drag(R, solver, ix[end], t, pinned, pose=pose)
            out.append(dict(frac=frac, start=src, pinned=pinned, rv_max_rad=rvmax, rig_miss_mm=r["miss"], puppet_miss_mm=r["puppet_miss"]))
            print(S_, frac, src, pinned, "rv max %.2e rad" % rvmax, "miss %.2f mm" % r["miss"])
dump(RV + "out/s1b_axis_%s.json" % S_, out)
