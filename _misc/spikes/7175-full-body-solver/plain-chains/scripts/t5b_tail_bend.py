"""C2 tail: bend per joint when the tip is dragged to a point inside reach (root pinned), at three distances, and when the tip is dragged with the root free."""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/scripts"))
import plain as pl, subjects as sj, numpy as np, json, math
cfg = sj.CFG["C2"]; R, m, g, p = pl.make_rig("C2", tag="_tb"); S = R.S
SHARE = len(sys.argv) > sys.argv.index("--") + 1 and sys.argv[sys.argv.index("--") + 1] == "share"
if SHARE: R.map["solver"]["share_groups"] = [["tail%d" % k for k in range(1, 7)]]   # hand-supplied: the tail is one group that shares its bend evenly
solver = sj.setup(R, cfg)
Ps = S.P0[0]; Pe = S.P0[S.idx["tail6.tip"]]; ax = (Pe - Ps) / np.linalg.norm(Pe - Ps); L = np.linalg.norm(Pe - Ps); u = np.array([1.0, 0, 0]); out = []
for frac, ang in ((0.95, 20), (0.85, 45), (0.7, 60), (0.5, 90)):
    d = ax * math.cos(math.radians(ang)) + u * math.sin(math.radians(ang)); t = Ps + d * frac * L
    for pinned, nm in ((cfg["anchor"], "root pinned"), ([], "root free")):
        pl.reset(R); r = pl.drag(R, solver, R.rest_pose(), S.idx["tail6.tip"], t, pinned); pz = r["puppet_pose"]
        bend = [round(float(np.degrees(np.linalg.norm(pz.rv[S.idx["tail%d" % k]]))), 1) for k in range(1, 7)]
        out.append(dict(distance_frac=frac, off_axis_deg=ang, pins=nm, miss_mm=r["rig_miss_mm"], bend_deg_tail1_to_6=bend, total_deg=round(sum(bend), 1)))
        print(("C2 SHARE" if SHARE else "C2") + " tip to %.2f L at %d deg, %s: miss %.2f mm bend per joint (deg) %s total %.0f" % (frac, ang, nm, r["rig_miss_mm"], bend, sum(bend)))
pl.dump(pl.W + "results/t5b_tail_bend%s.json" % ("_share" if SHARE else ""), out)
