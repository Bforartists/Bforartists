import bpy, sys, json, re
import numpy as np
sys.path.insert(0, "D:/bfa_spikes_work/7171-measure/per_rig/rain/code")
import rigload
rigload.open_rig("rain"); rig = rigload.find_armature(None)
pb = rig.pose.bones; vl = bpy.context.view_layer
meta = json.load(open("D:/bfa_spikes_work/7171-measure/results/heldF_rain.json"))["meta"]
DEF = [d["name"] for d in meta["deform"]]; idx = [list(pb.keys()).index(n) for n in DEF]
out = {}
for side in ("L", "R"):
    ctrl = "ACT-Lips_Corner." + side
    items = []
    for fc in rig.animation_data.drivers:
        for v in fc.driver.variables:
            for t in v.targets:
                if t.bone_target == ctrl and t.transform_type == 'LOC_Z':
                    m = re.match(r'pose\.bones\["(.+?)"\]\.constraints\["(.+?)"\]\.(.*)', fc.data_path)
                    if m: items.append((m.group(1), m.group(2), m.group(3), fc.driver.expression, t.transform_space))
    out["n_" + side] = len(items)
    out["sample_" + side] = items[:3]
    out["types_" + side] = sorted({pb[b].constraints[c].type for b, c, _, _, _ in items})
    res = []
    for z in (-0.015, 0.0, 0.02, 0.05):
        pb[ctrl].location = (0, 0, z); vl.update()
        ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
        infl = [ev.pose.bones[b].constraints[c].influence for b, c, _, _, _ in items]
        M = np.array([list(ev.pose.bones[n].matrix.col[3])[:3] for n in DEF])
        res.append(dict(z=z, infl_min=min(infl), infl_max=max(infl), infl_sample=infl[:3], M=M))
    M1 = res[1]["M"]
    for r in res: r["moved_vs_default_m"] = float(np.abs(r["M"] - M1).max()); r["n_deform_moved"] = int((np.abs(r["M"] - M1).max(axis=1) > 1e-4).sum()); del r["M"]
    out["levels_" + side] = res
    pb[ctrl].location = (0, 0, 0); vl.update()
    # which bones: sample of constraint owners
    out["owners_" + side] = sorted({b for b, *_ in items})[:12]
    out["driver_vars_" + side] = None
json.dump(out, open("D:/bfa_spikes_work/7171-measure/per_rig/rain/out/probe_d.json", "w"), indent=1, default=str)
print("done")
