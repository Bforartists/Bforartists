import bpy, sys, os, json, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np, rigload
import measure_frozen as MF
info = rigload.open_rig("mrb"); rig = rigload.find_armature()
m = MF.Measurer(rig); m.setup(json.load(open("D:/bfa_spikes_work/7171-measure/per_rig/mrb/tmp/extra_mrb.json")))
cands, cst = m.candidates(); m.hide_on()
R0, H0 = m.baseline(); height, Hh, Tt = m.height(H0)
m.eps_r = 2e-5; m.eps_t = 1e-6 * height
pb = rig.pose.bones; names = m.deform_names
sw = {}
for b in ("L_legIK_FKSwitch", "R_legIK_FKSwitch", "L_armIK_FKSwitch", "R_armIK_FKSwitch"):
    p = pb[b]
    lim = [c for c in p.constraints if c.type == 'LIMIT_LOCATION'][0]
    ax = [i for i, (mn, mx) in enumerate([(lim.min_x, lim.max_x), (lim.min_y, lim.max_y), (lim.min_z, lim.max_z)]) if mx - mn > 1e-9][0]
    lo, hi = [(lim.min_x, lim.max_x), (lim.min_y, lim.max_y), (lim.min_z, lim.max_z)][ax]
    alt = hi if abs(hi) > abs(lo) else lo
    sw[b] = dict(axis=ax, lo=lo, hi=hi, default=p.location[ax], alt=alt)
print(sw)
def setstate(vals):
    for b, v in vals.items():
        l = list(pb[b].location); l[sw[b]["axis"]] = v; pb[b].location = l
    rig.update_tag(); m.evaluate()
def state_pass(label, vals):
    setstate(vals)
    R1, H1 = m.pose_of(m.evaluate())
    recs, ROT, DP = m.run_pass(cands, R1, H1, height, state_id=0)
    live = {}
    for rec, rv, dp in zip(recs, ROT, DP):
        if rec["moved"]:
            mv = [names[i] for i in np.where((np.linalg.norm(rv, axis=1) > m.eps_r) | (np.linalg.norm(dp, axis=1) > m.eps_t))[0]]
            live.setdefault(rec["ctrl"], {})["%s%d" % (rec["kind"][0], rec["axis"])] = mv
    return R1, H1, live
base_pose = None
res = {"switch": sw, "states": {}}
default = {b: sw[b]["default"] for b in sw}
R_def, H_def, live_def = state_pass("default", default)
res["states"]["default"] = {c: {k: len(v) for k, v in d.items()} for c, d in live_def.items()}
live_all = {"default": live_def}
rest_pose_diff = {}
for b in sw:
    vals = dict(default); vals[b] = sw[b]["alt"]
    R1, H1, live = state_pass(b, vals)
    rv = MF.rotvecs(R1, R_def); rest_pose_diff[b] = float(np.abs(rv).max()), float(np.abs(H1 - H_def).max())
    live_all[b] = live
    res["states"][b] = {c: {k: len(v) for k, v in d.items()} for c, d in live.items()}
vals = {b: sw[b]["alt"] for b in sw}
R1, H1, live = state_pass("all", vals); live_all["all"] = live
rv = MF.rotvecs(R1, R_def); rest_pose_diff["all"] = float(np.abs(rv).max()), float(np.abs(H1 - H_def).max())
res["states"]["all"] = {c: {k: len(v) for k, v in d.items()} for c, d in live.items()}
res["rest_pose_diff_vs_default(max rot rad, max head shift m)"] = rest_pose_diff
# differences: controls whose live status changes
diff = {}
for st in list(sw) + ["all"]:
    a = set(live_all["default"]); b2 = set(live_all[st])
    diff[st] = dict(became_live=sorted(b2 - a), became_dead=sorted(a - b2),
                    changed_channels={c: (sorted(live_all["default"][c]), sorted(live_all[st][c])) for c in a & b2 if sorted(live_all["default"][c]) != sorted(live_all[st][c])})
res["diff"] = diff
res["moved_deform_in_state"] = {st: {c: d for c, d in live_all[st].items() if c in ("L_thigh","L_footCont","L_legIK_target","L_arm","L_handIK","R_thigh","R_footCont","R_arm","R_handIK","L_shin","L_forearm")} for st in live_all}
json.dump(res, open("D:/bfa_spikes_work/7171-measure/per_rig/mrb/results/live_switch.json", "w"), indent=1, default=str)
m.hide_off(); print("SWITCH DONE")
