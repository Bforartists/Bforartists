import bpy, sys, json
import numpy as np
from mathutils import Matrix
sys.path.insert(0, "D:/bfa_spikes_work/7171-measure/per_rig/rain/code")
import rigload
rigload.open_rig("rain"); rig = rigload.find_armature(None); pb = rig.pose.bones; vl = bpy.context.view_layer
D = ["DEF-Spine1", "DEF-Spine2", "DEF-Spine3"]; C = {"FK-Spine": "DEF-Spine1", "FK-RibCage": "DEF-Spine2", "FK-Chest": "DEF-Spine3"}
def mat(n):
    vl.update(); ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get()); return np.array(ev.pose.bones[n].matrix)[:3, :3]
def ratios():
    out = {}
    for c, d in C.items():
        R0 = {x: mat(x) for x in D}
        p = pb[c]; e0 = p.rotation_euler.copy(); R = e0.to_matrix() @ Matrix.Rotation(0.05, 3, 'X'); p.rotation_euler = R.to_euler(e0.order, e0)
        res = {}
        for x in D:
            a, b = R0[x], mat(x)
            a = a / np.linalg.norm(a, axis=0); b = b / np.linalg.norm(b, axis=0)
            Rd = b @ a.T; ang = np.arccos(np.clip((np.trace(Rd) - 1) / 2, -1, 1)); res[x] = round(float(ang / 0.05), 3)
        p.rotation_euler = e0; out[c] = res
    return out
out = {}
out["default"] = ratios()
saved = {x: pb[x].bone.bbone_segments for x in D}
for x in D: rig.data.bones[x].bbone_segments = 1
out["bbone_segments=1"] = ratios()
for x in D: rig.data.bones[x].bbone_segments = saved[x]
for x in D:
    for c in pb[x].constraints:
        if c.type == 'STRETCH_TO': c.mute = True
out["stretch_to_muted"] = ratios()
json.dump(out, open("D:/bfa_spikes_work/7171-measure/per_rig/rain/out/probe_e.json", "w"), indent=1)
print(json.dumps(out))
