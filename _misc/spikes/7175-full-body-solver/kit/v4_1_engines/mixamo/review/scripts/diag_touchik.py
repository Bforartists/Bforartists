"""Diagnosis: in IK on a keyed quaternion body start, drags below the 4.1 touch threshold (0, 0.001 mm) repeated 10 times, with and without the remembered pose.
Which controls get written and keyed, and why (translate residual)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *
KF = [1, 6, 11, 16, 21]
ax = np.array([0.2, 1.0, 0.3]); ax = ax / np.linalg.norm(ax)
q = [tuple(Quaternion(Vector(ax), math.radians(d))) for d in (0, 100, 200, 300, 400)]
log("touch threshold mm", 1e-6 * H * 1e3)
out = []
for nm, mode, ops in (("quat body IK", "ik", [("rmode", BODY, "QUATERNION"), ("key", BODY, "rotation_quaternion", -1, list(zip(KF, q)), "BEZIER")]),
                      ("rest IK", "ik", []), ("body turn Y30 IK static", "ik", [("rot", BODY, (0, 30, 0))]), ("rest FK", "fk", [])):
    for mm in (0.0, 0.001):
        for use_mem in (False, True):
            reset(mode); apply(ops); sc.frame_set(11); n0 = R.count_keys(); mem = None; wr = []
            a = cap()
            for k in range(10):
                d = role_disp("hand") * (mm / (np.linalg.norm(role_disp("hand")) * 1e3))
                r, m, ctr = drag("hand", d, n=1, key=True, mem=mem if use_mem else None)
                mem = m; wr.append(r["written"])
            b = cap()
            row = dict(start=nm, mm=mm, memory=use_mem, keys_added=R.count_keys() - n0, written_per_touch=[len(w) for w in wr], written_names=sorted(set(sum(wr, []))),
                       mesh_mm=compare(a, b)["mesh_mm"])
            out.append(row)
            log("TOUCH10 %-24s %.3f mm memory %-5s | written per touch %s | keys added %d | mesh after 10: %.4f mm | %s" % (nm, mm, use_mem, row["written_per_touch"], row["keys_added"], row["mesh_mm"], row["written_names"]))
dump("diag_touchik.json", out)
