import bpy, sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np, rigload
import measure_frozen as MF
info = rigload.open_rig("mrb"); rig = rigload.find_armature()
m = MF.Measurer(rig); m.setup(json.load(open("D:/bfa_spikes_work/7171-measure/per_rig/mrb/tmp/extra_mrb.json")))
cands, cst = m.candidates(); m.hide_on()
R0, H0 = m.baseline(); names = m.deform_names; height,_,_ = m.height(H0)
eps_r = 2e-5; loc_step = 0.01 * height / m.Wscale
drift = []
for c in cands:
    for kind in ("rot", "loc"):
        for i in range(3):
            if not c[kind][i]: continue
            step = 0.05 if kind == "rot" else loc_step
            rv, dp = m.nudge(c["name"], kind, i, R0, H0, step, +1)
            R, H = m.pose_of(m.evaluate())      # after restore
            hist = [float(np.abs(MF.rotvecs(R, R0)).max())]
            for k_ in range(4):
                R, H = m.pose_of(m.evaluate()); hist.append(float(np.abs(MF.rotvecs(R, R0)).max()))
            if hist[0] > eps_r: print("SETTLE", c["name"], kind, i, hist)
            if hist[0] > eps_r:
                bpy.context.scene.frame_set(bpy.context.scene.frame_current)
                R, H = m.pose_of(m.evaluate()); print("AFTER frame_set", c["name"], float(np.abs(MF.rotvecs(R, R0)).max()))
                rig.update_tag(); bpy.context.view_layer.update()
                R, H = m.pose_of(m.evaluate()); print("AFTER update_tag", c["name"], float(np.abs(MF.rotvecs(R, R0)).max()))
                p_ = rig.pose.bones[c["name"]]; print("   loc now", list(p_.location))
            R, H = m.pose_of(m.evaluate())
            d = float(np.abs(MF.rotvecs(R, R0)).max()); dh = float(np.abs(H - H0).max())
            moved = np.linalg.norm(rv, axis=1) > eps_r
            if d > eps_r or dh > 1e-6 * height:
                drift.append((c["name"], kind, i, d, dh, [names[k] for k in np.where(np.linalg.norm(MF.rotvecs(R, R0), axis=1) > eps_r)[0]][:6]))
print("N drift events", len(drift))
for x in drift[:20]: print("DRIFT", x)
m.hide_off()
