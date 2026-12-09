"""Is the 4e-3 rad 'IK residue' an IK solver effect or the dependency-cycle lag in the state baseline? MrBHead, headless."""
import bpy, sys, os, json
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np, rigload, measure_frozen as MF
EXTRA = json.load(open("D:/bfa_spikes_work/7171-measure/tmp/extra_mrb.json"))
info = rigload.open_rig("mrb"); rig = rigload.find_armature(); bpy.context.view_layer.objects.active = rig
m = MF.Measurer(rig); m.setup(EXTRA); cands, _ = m.candidates(); m.hide_on()
R0, H0 = m.baseline(); names = m.deform_names
out = {}
for mode in ("single eval baseline (as collect)", "baseline after two tagged evaluations"):
    for sw, ax, val in (("L_armIK_FKSwitch", 2, 0.1), ("L_legIK_FKSwitch", 0, -0.1)):
        p = rig.pose.bones[sw]; s = tuple(p.location); l = list(s); l[ax] = val; p.location = l; rig.update_tag()
        if mode.startswith("baseline after"): m.evaluate(); rig.update_tag()
        R1, H1 = m.pose_of(m.evaluate())
        res = {}
        for ctrl, ax2 in (("jaw", 0), ("L_arm", 0), ("L_forearm", 2), ("L_thigh", 0), ("L_shin", 0), ("head", 0), ("jaw", 1)):
            rv, dp = m.nudge(ctrl, "rot", ax2, R1, H1, 0.05)
            a = np.linalg.norm(rv, axis=1)
            res["%s rot%d" % (ctrl, ax2)] = {names[i]: round(float(a[i]), 5) for i in np.argsort(-a)[:4] if a[i] > 2e-5}
        p.location = s; rig.update_tag(); m.evaluate(); rig.update_tag(); m.evaluate()
        out["%s | %s" % (mode, sw)] = res
        print("==", mode, "|", sw)
        for k, v in res.items(): print("    nudge %-14s -> top moved bones %s" % (k, v))
json.dump(out, open("D:/bfa_spikes_work/7171-measure/per_rig/mrb/review/results/live_ikdead.json", "w"), indent=1)
m.hide_off()
