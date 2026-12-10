"""Diagnosis: a 1 mm / 0.1 mm hand drag on keyed starts. Which controls were written and keyed, and which control moves most at the other frames."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *
F = list(range(1, 22)); KF = [1, 6, 11, 16, 21]
ax = np.array([0.2, 1.0, 0.3]); ax = ax / np.linalg.norm(ax); deg = [0, 100, 200, 300, 400]
q = [tuple(Quaternion(Vector(ax), math.radians(d))) for d in deg]
starts = {
    "quat body IK": ("ik", [("rmode", BODY, "QUATERNION"), ("key", BODY, "rotation_quaternion", -1, list(zip(KF, q)), "BEZIER")]),
    "euler body roll IK": ("ik", [("key", BODY, "rotation_euler", -1, list(zip(KF, [(0, 0, 0), (0, 0, 100), (0, 0, 200), (0, 0, 300), (0, 0, 400)])), "BEZIER")]),
    "euler body turn+tilt FK": ("fk", [("key", BODY, "rotation_euler", -1, list(zip(KF, [(0, 0, 0), (10, 30, 0), (20, 60, 0), (10, 30, 0), (0, 0, 0)])), "BEZIER")]),
}
out = {}
for nm, (mode, ops) in starts.items():
    for mm in (1.0, 0.1):
        for df in (11, 13):
            reset(mode); apply(ops); sc.frame_set(df)
            A = frames_cap(F); sc.frame_set(df)
            r, _, ctr = drag("hand", role_disp("hand") * mm / (np.linalg.norm(role_disp("hand")) * 1e3), n=1, key=True)
            B = frames_cap(F); sc.frame_set(df)
            worst = {}
            for f in F:
                for c in WATCH:
                    d = cdiff(A[f], B[f], c)
                    if d[0] > worst.get(c, (0, 0, 0))[0]: worst[c] = (d[0], d[1], f)
            top = sorted(worst.items(), key=lambda kv: -kv[1][0])[:5]
            mesh = {f: float(np.linalg.norm(A[f]["mesh"] - B[f]["mesh"], axis=1).max()) for f in F}
            key = "%s|%gmm|f%d" % (nm, mm, df)
            out[key] = dict(written=r["written"], miss=r["miss_mm"], mesh_per_frame=mesh, top_controls=[(c, v) for c, v in top])
            log("DIAG %-36s written %2s | mesh at drag frame %.2f, other frames max %.2f | top moves: %s" % (key, len(r["written"] or []), mesh[df], max(v for f, v in mesh.items() if f != df),
                                                                                    ", ".join("%s %.1f mm/%.1f deg @%d" % (c, v[0], v[1], v[2]) for c, v in top)))
dump("diag_tiny.json", out)
