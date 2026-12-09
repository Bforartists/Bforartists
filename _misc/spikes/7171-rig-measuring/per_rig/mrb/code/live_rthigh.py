import bpy, sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np, rigload
import measure_frozen as MF
info = rigload.open_rig("mrb"); rig = rigload.find_armature()
m = MF.Measurer(rig); m.setup(json.load(open("D:/bfa_spikes_work/7171-measure/per_rig/mrb/tmp/extra_mrb.json")))
cands, cst = m.candidates(); m.hide_on()
R0, H0 = m.baseline(); names = m.deform_names
for rep in range(3):
    for ctrl, ax in (("R_thigh", 0), ("R_thigh", 1), ("R_thigh", 0)):
        rv, dp = m.nudge(ctrl, 'rot', ax, R0, H0, 0.05)
        mv = [(names[i], round(float(np.linalg.norm(rv[i])), 4)) for i in np.where(np.linalg.norm(rv, axis=1) > 2e-5)[0]]
        print(rep, ctrl, ax, mv)
p = rig.pose.bones["R_thigh"]; print("R_thigh quat", list(p.rotation_quaternion), "L_thigh", list(rig.pose.bones["L_thigh"].rotation_quaternion))
print([ (c.name, c.type, c.subtarget) for c in rig.pose.bones["L_thighIK"].constraints], [(c.name,c.type,c.subtarget) for c in rig.pose.bones["R_thigh"].constraints])
print("lock R_thigh", list(p.lock_rotation), p.rotation_mode)
m.hide_off()
