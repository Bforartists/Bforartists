"""The smallest real write: hand drags of 0 (touch), 0.001, 0.002, 0.003, 0.01, 0.1, 1 mm (one move) on keyed starts, at a key (frame 11) and between keys (13).
Keys added, controls written, mesh change at the drag frame and at the other frames 1-21, spin. Also the same drags on the pelvis-turned start."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *
F = list(range(1, 22)); KF = [1, 6, 11, 16, 21]
ax = np.array([0.2, 1.0, 0.3]); ax = ax / np.linalg.norm(ax)
q = [tuple(Quaternion(Vector(ax), math.radians(d))) for d in (0, 100, 200, 300, 400)]
E = lambda vals: list(zip(KF, vals))
starts = {
    "head Euler Z 0-200-0 FK": ("fk", [("key", "Ctrl_Head", "rotation_euler", -1, E([(0, 0, 0), (0, 0, 100), (0, 0, 200), (0, 0, 100), (0, 0, 0)]), "BEZIER")]),
    "body Euler turn+tilt FK": ("fk", [("key", BODY, "rotation_euler", -1, E([(0, 0, 0), (10, 30, 0), (20, 60, 0), (10, 30, 0), (0, 0, 0)]), "BEZIER")]),
    "body quat 0-400 IK": ("ik", [("rmode", BODY, "QUATERNION"), ("key", BODY, "rotation_quaternion", -1, E(q), "BEZIER")]),
    "spine loc keyed + shoulder moved FK": ("fk", [("loc", "Ctrl_Shoulder_Right", (0, 0.05, 0)), ("key", "Ctrl_Spine", "location", -1, E([(0, 0, 0), (0, 0, 0.02), (0, 0, 0.04), (0, 0, 0.02), (0, 0, 0)]), "BEZIER")]),
}
rows = []
for nm, (mode, ops) in starts.items():
    for mm in (0.0, 0.001, 0.002, 0.003, 0.01, 0.1, 1.0):
        for df in (11, 13):
            reset(mode); apply(ops); sc.frame_set(df)
            A = frames_cap(F); sc.frame_set(df); kt0 = key_table()
            d = role_disp("hand") * (mm / (np.linalg.norm(role_disp("hand")) * 1e3))
            r, _, ctr = drag("hand", d, n=1, key=True)
            kd = key_diff(kt0, key_table(), df)
            B = frames_cap(F); sc.frame_set(df)
            fc = frames_compare(A, B, F, df, set(ctr))
            row = dict(start=nm, mm=mm, frame=df, written=len(r["written"] or []), keys_added=kd["keys_added"], new_curves=kd["new_curves"], other_key_change=kd["other_key_change"],
                       mesh_drag_frame=fc["mesh_drag_frame"], mesh_other_max=fc["mesh_other_max"], spin=fc["spin_excess_deg"], unwritten=fc["unwritten_chan_max_all"], miss=r["miss_mm"])
            rows.append(row)
            log("SMALL %-38s %6.3f mm f%d | written %2d keys +%3d new curves %2d | mesh drag frame %.4f other %.4f | spin %.2f" % (nm, mm, df, row["written"], row["keys_added"], row["new_curves"],
                                                                                                       row["mesh_drag_frame"], row["mesh_other_max"], row["spin"]))
dump("smallest.json", dict(version=VER, threshold_mm=1e-6 * H * 1e3, rows=rows))
