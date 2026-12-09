"""Knee pole response on sky: IK solver type, and the thigh rotation for repeated nudges of different size and sign, via the frozen Measurer.nudge (same path as the measurement)."""
import bpy, sys, json
import numpy as np
sys.path.insert(0, "D:/bfa_spikes_work/7171-measure/per_rig/sky/review/code"); sys.path.insert(1, "D:/bfa_spikes_work/7171-measure/code")
import rigload, measure_frozen as MF
rigload.open_rig("sky"); rig = rigload.find_armature(None); bpy.context.view_layer.objects.active = rig; pb = rig.pose.bones
out = dict(ik_solver=rig.pose.ik_solver, ik_param={k: getattr(rig.pose.ik_param, k) for k in dir(rig.pose.ik_param) if not k.startswith("_") and isinstance(getattr(rig.pose.ik_param, k, None), (int, float, str, bool))} if rig.pose.ik_param else None)
ikc = []
for p in pb:
    for c in p.constraints:
        if c.type == 'IK': ikc.append(dict(bone=p.name, target=c.subtarget, pole=c.pole_subtarget, pole_angle=c.pole_angle, chain=c.chain_count, iterations=c.iterations, use_tail=c.use_tail, use_stretch=c.use_stretch, influence=c.influence))
out["ik_constraints"] = ikc
h0, _ = MF.state_hash(rig)
m = MF.Measurer(rig); fro = json.load(open("D:/bfa_spikes_work/7171-measure/results/devF_sky.json"))["meta"]; m.setup(fro.get("extra_tracked") or None); m.hide_on()
names = m.deform_names; it = names.index("DEF_thigh.L")
try:
    R0, H0 = m.baseline(); height = fro["height"]; m.eps_r = fro["eps_r"]; m.eps_t = fro["eps_t"]
    ls = height / m.Wscale; rows = []
    for ctrl in ("knee_pole.L", "IK_foot.L"):
        for frac in (0.0025, 0.005, 0.01, 0.01, 0.01, 0.02, 0.03, 0.05):
            for sign in (1, -1):
                rv, dp = m.nudge(ctrl, "loc", 0, R0, H0, frac * ls, sign)
                rows.append((ctrl, frac, sign, round(float(np.linalg.norm(rv[it])), 5)))
    # repeat the exact frozen order: axis 0,1,2 then again axis 0
    for ax in (0, 1, 2, 0, 0):
        rv, dp = m.nudge("knee_pole.L", "loc", ax, R0, H0, 0.01 * ls, 1); rows.append(("knee_pole.L seq", ax, 1, round(float(np.linalg.norm(rv[it])), 5)))
    out["rows"] = rows
finally:
    m.hide_off()
h1, _ = MF.state_hash(rig); out["unchanged"] = h0 == h1
json.dump(out, open("D:/bfa_spikes_work/7171-measure/per_rig/sky/review/results/pole_probe.json", "w"), indent=1, default=repr)
print("POLE", out["ik_solver"], len(ikc), "unchanged", h0 == h1)
for r in rows: print("ROW", r)
