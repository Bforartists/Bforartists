# Issue #7356: at the place each test character really stands, is today's result or the centred one
# closer to the solve without self-blocking rays? Read-only; needs the numpy model (shadow.py).
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from mathutils import Matrix
import shadow, selfhit_arrays
import native_repaired as nr
from measure_lib import posed_diff, joint_list

out = {}
for subj in ["biped_light", "hand_realistic", "quad_dog", "biped_heavy", "head_stylized"]:
    objs, arm = load_subject(subj)
    for b in arm.data.bones:
        b.bbone_segments = 1
    bpy.context.view_layer.update()
    names = deform_names(arm)
    print("@@.", subj, objs[0].name, len(objs[0].data.vertices), flush=True)
    Wn = native(objs, arm)[0][0]
    P, tris, root, tip = selfhit_arrays.arrays(objs, arm)
    Wf = shadow.heat(P, tris, root, tip, skip_own=True)[0]
    nr.compute_weights(objs, arm, {"centre": True})
    Wc = read_weights(objs[0], names)
    pts = P.astype(np.float64)
    where = (pts.min(0) + pts.max(0)) * 0.5
    r = {"stands_at": [round(float(x), 2) for x in where], "size": round(float(np.ptp(pts, axis=0).max()), 3)}
    for label, W in (("today_vs_fixed", Wn), ("centred_vs_fixed", Wc)):
        d = np.abs(W - Wf).max(axis=1)
        r[label] = dict(max=round(float(d.max()), 4), mean=round(float(d.mean()), 5), over01=int((d > 0.01).sum()),
                        over10=int((d > 0.1).sum()), posed_pct=posed_diff(pts, W, Wf, arm, joint_list(subj, arm)))
    out[subj] = r
    print("@@R", subj, r, flush=True)
save_json("centred.json", out)
