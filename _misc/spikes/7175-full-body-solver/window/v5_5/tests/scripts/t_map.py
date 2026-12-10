"""v5.5 test G: Rigify map comparison (deform-bone map vs ORG-bone 'readorg' map) on the same random drags. Pinned joints: how far the DEF bone (what the mesh follows) and the read bone drift from the pin; unfollowed moves; step times.
bforartists -b --factory-startup <rigify.blend> --python t_map.py -- <code dir> <out dir> <tag>   (map chosen with env PUPPET_RIG_MAP)"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import rv_common as RC
A = sys.argv[sys.argv.index("--") + 1:]
CODE, OUT, TAG = A[0], A[1], A[2]
G = RC.init(CODE, "rigify", OUT); C, R, S, J = G["C"], G["R"], G["S"], G["J"]
rng = np.random.default_rng(5)
def defpos(jn):
    j = S.idx[jn]; b = R.pb[R.map["joints"][jn]["bone"]]; h = np.array(b.head if R.map["joints"][jn].get("end", "head") == "head" else b.tail)
    return (R.Mw[:3, :3] @ h + R.Mw[:3, 3])
rows = []; times = []; unf = []; tot_moves = 0; drift = []; drift_read = []
PINJ = ["hand_L", "hand_R", "foot_L", "foot_R", "head"]
for k in range(40):
    C.restore_all(C.init_snap); C.mem = None; C.pins = {}; R.rebind(); R.reset_pose(os.environ.get("MODE", "fk")); R.vl.update()
    if os.environ.get("EDIT"):                                   # ordinary hand edits of FK controls (+-23 deg), as the reviewer's random sessions
        from mathutils import Euler
        for c in ("upper_arm_fk.L", "upper_arm_fk.R", "thigh_fk.L", "thigh_fk.R", "forearm_fk.L", "forearm_fk.R", "spine_fk.001", "neck", "head"):
            pb = R.pb[c]; pb.rotation_mode = 'QUATERNION'; e = Euler(tuple(np.radians(rng.uniform(-23, 23, 3)))); pb.rotation_quaternion = e.to_quaternion()
        R.vl.update(); C.mem = None
    for p in PINJ: C.toggle(J[p], "PIN_LOC")
    cand = [x for x in ("hips", "chest", "neck", "elbow_R", "tip_R", "hand_R", "hand_L") if x in J]
    jn = cand[k % len(cand)]
    if jn in PINJ: C.pins.pop(J[jn], None)
    v = rng.normal(size=3); v = v / np.linalg.norm(v) * rng.uniform(0.08, 0.25)
    d0 = {p: defpos(J[p]) for p in PINJ}; r0 = RC.rigP_world()
    o = RC.drag(J[jn], v, n=14)
    tot_moves += len(d["d"].times) if False else len(o["d"].times); times += o["d"].times
    res = o["result"] or {}; unf.append(len(res.get("unfollowed") or []))
    R.rebind(); R.vl.update()
    dd = [float(np.linalg.norm(defpos(J[p]) - d0[p]) * 1e3) for p in PINJ if J[p] in C.pins]
    rr = [float(np.linalg.norm(RC.rigP_world()[S.idx[J[p]]] - r0[S.idx[J[p]]]) * 1e3) for p in PINJ if J[p] in C.pins]
    drift += dd; drift_read += rr
out = dict(mode=os.environ.get("MODE", "fk"), edit=bool(os.environ.get("EDIT")), map=os.environ.get("PUPPET_RIG_MAP", "rigify__biped_light.json"), drags=40, moves=tot_moves, unfollowed_total=int(sum(unf)), drags_with_unfollowed=int(sum(1 for u in unf if u)), step_ms_median=float(np.median(times)), step_ms_p95=float(np.percentile(times, 95)), step_ms_worst=float(max(times)),
           pinned_DEF_bone_drift_mm=dict(median=float(np.median(drift)), p95=float(np.percentile(drift, 95)), worst=float(max(drift))), pinned_read_joint_drift_mm=dict(median=float(np.median(drift_read)), p95=float(np.percentile(drift_read, 95)), worst=float(max(drift_read))))
print("TMAP", json.dumps(out)); RC.dumpj("map_%s.json" % TAG, out); bpy.ops.wm.quit_blender()
