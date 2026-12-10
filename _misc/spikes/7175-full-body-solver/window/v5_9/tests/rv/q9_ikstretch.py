"""Q9: Rigify IK legs, a stretched leg (foot_ik pulled down by hand), feet pinned, hips dragged down. Why the stretched foot slides: location-only pin vs location + rotation pin,
and the solver's foot rotation during the drag (the kit's relative IK-target write turns the press lever control-head minus model-foot by the foot's rotation, puppet.py:705-709).
bforartists -b <rigify copy> --python q9_ikstretch.py -- <code dir> <out dir> <tag>"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import r5
A = sys.argv[sys.argv.index("--") + 1:]
CODE, OUT, TAG = A[0], A[1], A[2]
G = r5.init(CODE, "rigify", OUT); C, R, S, J, CT = G["C"], G["R"], G["S"], G["J"], G["CT"]
from skel_gen import rot_angle_deg
out = dict(code=CODE, cases=[])
for stretch in (0.0, 0.05, 0.10, 0.15):
    for kind in ("loc", "loc+rot"):
        r5.reset("ik")
        if stretch: r5.move(CT["footik_R"], -R.up * stretch)
        for k in ("foot_L", "foot_R"):
            C.toggle(J[k], "PIN_LOC")
            if kind == "loc+rot": C.toggle(J[k], "PIN_ROT")
        P0 = r5.rigP_world(); jr = S.idx[J["foot_R"]]
        o = r5.drag(J["hips"], -R.up * 0.10, n=12)
        d = o["d"]; W0 = d.pose0.W[jr]; W1 = d.sess.pose.W[jr]
        off = float(np.linalg.norm(d.offP[jr]) / R.K * 1e3) if hasattr(d, "offP") else None
        row = dict(stretch_mm=stretch * 1e3, pins=kind, press_offset_foot_R_mm=off, model_foot_R_turn_deg=round(float(rot_angle_deg(W1, W0)), 1),
                   foot_R_slip_mm=round(float(np.linalg.norm(o["P_after"][jr] - P0[jr]) * 1e3), 1), foot_L_slip_mm=round(float(np.linalg.norm(o["P_after"][S.idx[J["foot_L"]]] - P0[S.idx[J["foot_L"]]]) * 1e3), 1),
                   hips_moved_mm=round(float(np.linalg.norm(o["P_after"][S.idx[J["hips"]]] - P0[S.idx[J["hips"]]]) * 1e3), 1), foot_R_max_frame_mm=round(float(o["steps"][:, jr].max()), 1))
        if off is not None: row["predicted_lever_mm"] = round(2 * off * math.sin(math.radians(row["model_foot_R_turn_deg"]) / 2), 1)
        out["cases"].append(row); print(TAG, json.dumps(row), flush=True)
r5.dumpj("q9_%s.json" % TAG, out)
bpy.ops.wm.quit_blender()
