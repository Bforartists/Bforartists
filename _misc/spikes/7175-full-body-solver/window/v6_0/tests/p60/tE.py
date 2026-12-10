"""v6.0 item 11 (logic only: no real window, no real modal events): double-click / right-click menu operator effects, badge hit-test geometry, undo. Usage: -- <out> <kind tube|plain>"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/p60"))
import h60, json, numpy as np, bpy
import puppet_v60 as V60, puppet_window as PW
from h60 import G, at
KIND = sys.argv[sys.argv.index("--")+2]; G.update(h60.init(KIND, sys.argv[sys.argv.index("--")+1])); C, R, E, S, V57 = G["C"], G["R"], G["E"], G["S"], G["V57"]; V60.set_force("KEYS"); RES = dict(kind=KIND); sc = h60.sc(); sc.frame_end = 60; h60.autokey(True)
for f in (1, 60): at(f); h60.key_all(f)
JN = "t12.tip" if KIND == "tube" else "mixamorig:LeftFoot"
at(10); before = h60.curve_dump(); cnt0 = h60.counts()
# the double-click is the operator at_cursor with PIN_LOC: emulate it through the operator with the joint given (hit-testing of the picking itself needs a window)
r = bpy.ops.puppet.toggle(what='PIN_LOC', joint=JN); after = h60.curve_dump()
chg = {k: (len(before.get(k, [])), len(after.get(k, []))) for k in set(before) | set(after) if before.get(k) != after.get(k)}
RES["double_click_result"] = list(r); RES["curves_changed"] = {str(k): v for k, v in chg.items()}; RES["non_contact_curves_changed"] = [str(k) for k in chg if "contact" not in k[0]]
RES["counts_before_after"] = (cnt0, h60.counts())
# menu operators change exactly the chosen state
for what in ("PIN_ROT", "LOCK_STOP", "LOCK_ROT", "LOCK_JOINT"):
    b0 = {c["kind"] for c in E.read() if c["jn"] == JN}; bpy.ops.puppet.toggle(what=what, joint=JN); b1 = {c["kind"] for c in E.read() if c["jn"] == JN}; RES["menu_" + what] = sorted(b1 - b0)
RES["undo"] = "not run: bpy.ops.ed.undo has no window context in background mode here"
# badge geometry: front view, character height 700 px; hit areas at UI scale 1 and 1.5
P = h60.Pw(); height = float(P[:, 2].max() - P[:, 2].min()); px = 700.0 / max(height, 1e-6); XY = np.c_[P[:, 0], P[:, 2]] * px
out = {}
for s in (1.0, 1.5):
    rows = {}
    for j in range(S.N):
        rows[j] = PW.badge_rects(XY[j][0], XY[j][1], s)
    near = []; cover_dot = 0; overlap_rows = 0; min_gap_between_hit_areas = 1e9
    for j in range(S.N):
        for k in range(S.N):
            if j == k: continue
            for (w, cx, cy, h) in rows[j]:
                if abs(XY[k][0] - cx) <= h + 3 * s and abs(XY[k][1] - cy) <= h + 3 * s: cover_dot += 1; break
    for j in range(S.N):
        for k in range(j + 1, S.N):
            a = rows[j]; b = rows[k]
            ov = any(abs(p[1] - q[1]) < p[3] + q[3] and abs(p[2] - q[2]) < p[3] + q[3] for p in a for q in b)
            overlap_rows += int(ov)
    dd = [float(np.linalg.norm(XY[j] - XY[k])) for j in range(S.N) for k in range(j + 1, S.N)]
    out[str(s)] = dict(joints=S.N, row_length_px=round(rows[0][-1][1] + rows[0][-1][3] - XY[0][0], 1), pairs_where_a_row_covers_another_joint_dot=cover_dot, pairs_of_rows_overlapping=overlap_rows, smallest_joint_distance_px=round(min(dd), 1), hit_area_px=round(2 * rows[0][0][3], 1), gap_between_badges_px=2.0 * s)
RES["badges"] = out
h60.dump("tE_%s.json" % KIND, RES); print("TE DONE")
