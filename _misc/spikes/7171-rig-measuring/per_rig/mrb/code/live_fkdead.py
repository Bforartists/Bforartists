import bpy, sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np, rigload
import measure_frozen as MF
info = rigload.open_rig("mrb"); rig = rigload.find_armature()
m = MF.Measurer(rig); m.setup(json.load(open("D:/bfa_spikes_work/7171-measure/per_rig/mrb/tmp/extra_mrb.json")))
cands, cst = m.candidates(); m.hide_on()
pb = rig.pose.bones; names = m.deform_names; idx = {n: i for i, n in enumerate(names)}
def st(vals):
    for b, (ax, v) in vals.items():
        l = list(pb[b].location); l[ax] = v; pb[b].location = l
    rig.update_tag(); m.evaluate()
for label, vals in (("FK (default)", {"L_legIK_FKSwitch": (0, 0.0), "L_armIK_FKSwitch": (2, 0.0)}), ("IK", {"L_legIK_FKSwitch": (0, -0.1), "L_armIK_FKSwitch": (2, 0.1)}), ("half 0.5", {"L_legIK_FKSwitch": (0, -0.05), "L_armIK_FKSwitch": (2, 0.05)})):
    st(vals); R0, H0 = m.pose_of(m.evaluate())
    for ctrl, ax, kind, amt in (("L_thigh", 0, 'rot', 0.1), ("L_shin", 2, 'rot', 0.1), ("L_arm", 0, 'rot', 0.1), ("L_forearm", 2, 'rot', 0.1), ("L_thighIK", 0, 'rot', 0.1), ("L_footCont", 2, 'loc', 0.05), ("L_handIK", 2, 'loc', 0.05)):
        rv, dp = m.nudge(ctrl, kind, ax, R0, H0, amt)
        mv = {names[i]: round(float(np.linalg.norm(rv[i])), 3) for i in np.where(np.linalg.norm(rv, axis=1) > 2e-5)[0]}
        print(label, ctrl, kind, ax, "-> max angle %.3f" % np.linalg.norm(rv, axis=1).max(), "max head shift %.3f" % np.linalg.norm(dp, axis=1).max(), list(mv.items())[:5])
    for b in vals: pass
m.hide_off()
