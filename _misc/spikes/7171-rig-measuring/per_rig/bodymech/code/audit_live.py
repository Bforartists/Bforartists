"""live audit: rotate every unlocked rotation channel of every pose bone by STEP rad (default 0.3, six times the measurer's 0.05) in two states
(S0 = file as is, S1 = all four limb IK_FK props set to 1.0 = FK) and record, for every deform bone, the world rotation vector and head displacement.
Also: IK_FK flip check (constraint influences of the ORG limb bones, per limb), switch property values, driver list of the torso/parent props.
usage (in Blender): -- <rigkey> [step]"""
import bpy, sys, os, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rigload
from mathutils import Quaternion, Matrix, Vector
a = rigload.args(); key = a[0]; STEP = float(a[1]) if len(a) > 1 else 0.3
rigload.open_rig(key)
rig = rigload.find_armature(rigload.RIGS[key].get("arm")); bpy.context.view_layer.objects.active = rig
vl = bpy.context.view_layer
pb = rig.pose.bones
dnames = [p.name for p in pb if p.bone.use_deform]
didx = [list(pb.keys()).index(n) if False else [q.name for q in pb].index(n) for n in dnames]
allnames = [p.name for p in pb]
def ev():
    vl.update(); e = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
    buf = np.empty(len(e.pose.bones) * 16, dtype=np.float64); e.pose.bones.foreach_get("matrix", buf)
    return buf.reshape(-1, 4, 4).transpose(0, 2, 1)
def rotvec(Ra, Rb):
    Rd = np.einsum('nij,nkj->nik', Ra, Rb); tr = Rd[:, 0, 0] + Rd[:, 1, 1] + Rd[:, 2, 2]
    v = np.stack([Rd[:, 2, 1] - Rd[:, 1, 2], Rd[:, 0, 2] - Rd[:, 2, 0], Rd[:, 1, 0] - Rd[:, 0, 1]], 1) / 2
    s = np.linalg.norm(v, axis=1); ang = np.arctan2(s, (tr - 1) / 2)
    return v / np.maximum(s, 1e-14)[:, None] * ang[:, None]
def split(M):
    R = M[:, :3, :3]; R = R / np.maximum(np.linalg.norm(R, axis=1), 1e-12)[:, None, :]
    return R, M[:, :3, 3]
def apply_rot(p, i, d):
    if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = Quaternion(p.rotation_quaternion) @ Quaternion(Vector([1.0 if j == i else 0 for j in range(3)]), d)
    elif p.rotation_mode == 'AXIS_ANGLE': raise RuntimeError("axis angle")
    else:
        e0 = p.rotation_euler; R = e0.to_matrix() @ Matrix.Rotation(d, 3, 'XYZ'[i]); p.rotation_euler = R.to_euler(e0.order, e0)
def save(p): return (tuple(p.rotation_quaternion), tuple(p.rotation_euler))
def restore(p, s): p.rotation_quaternion = s[0]; p.rotation_euler = s[1]

# switch props: IK_FK on the four *_parent bones
ikfk = [(p.name, "IK_FK") for p in pb if "IK_FK" in p.keys()]
out = dict(rig=rig.name, step=STEP, deform=dnames, ikfk=ikfk, ikfk_default=[float(pb[n][k]) for n, k in ikfk])
states = {"S0": {}, "S1": {n + "|" + k: 1.0 for n, k in ikfk}, "S1b_IK_FK_only_L_arm": {}}
res = {}
chan = [(p.name, i) for p in pb for i in range(3) if not p.lock_rotation[i] and p.rotation_mode != 'AXIS_ANGLE']
out["channels"] = chan
# influences of ORG limb bones in each state
def infl_snapshot():
    e = rig.evaluated_get(bpy.context.evaluated_depsgraph_get()); d = {}
    for p in e.pose.bones:
        if p.name.startswith("ORG-") and any(t in p.name for t in ("upper_arm", "forearm", "hand", "thigh", "shin", "foot")):
            d[p.name] = [(c.name, round(c.influence, 3), c.mute) for c in p.constraints if c.type == 'COPY_TRANSFORMS']
    return d
out["influences"] = {}
for sname in ("S0", "S1"):
    for k_, v in states[sname].items():
        n, k = k_.split("|"); pb[n][k] = v
    rig.update_tag(); M0 = ev(); R0, H0 = split(M0[didx]); out["influences"][sname] = infl_snapshot()
    ROT = np.zeros((len(chan), len(dnames), 3), np.float32); DP = np.zeros_like(ROT); NALL = np.zeros(len(chan), np.int32)
    for ci, (n, i) in enumerate(chan):
        p = pb[n]; s = save(p); apply_rot(p, i, STEP); M = ev(); restore(p, s)
        R, H = split(M[didx]); ROT[ci] = rotvec(R, R0).astype(np.float32); DP[ci] = (H - H0).astype(np.float32)
        NALL[ci] = int((np.abs(M[:, :3, :] - M0[:, :3, :]).max(axis=(1, 2)) > 1e-5).sum())
    res[sname] = (ROT, DP, NALL)
    # also rest heads for the deform bones in this state
    res[sname + "_H0"] = (H0,)
    for k_, v in states[sname].items():   # restore
        n, k = k_.split("|"); pb[n][k] = out["ikfk_default"][[x[0] for x in ikfk].index(n)]
    rig.update_tag(); ev()
np.savez_compressed("D:/bfa_spikes_work/7171-measure/per_rig/bodymech/results/live_%s.npz" % key, rotS0=res["S0"][0], dpS0=res["S0"][1], nallS0=res["S0"][2], rotS1=res["S1"][0], dpS1=res["S1"][1], nallS1=res["S1"][2], H0S0=res["S0_H0"][0], H0S1=res["S1_H0"][0])
# drivers of the parent / switch props
drv = []
for fc in (rig.animation_data.drivers if rig.animation_data else []):
    if any(t in fc.data_path for t in ("IK_FK", "torso_parent", "neck_follow", "head_follow", "FK_limb_follow", "IK_parent", "pole_parent")) or "constraints" in fc.data_path and "influence" in fc.data_path and ("torso" in fc.data_path or "ORG-upper_arm.L" in fc.data_path):
        drv.append(dict(path=fc.data_path, idx=fc.array_index, type=fc.driver.type, expr=fc.driver.expression, vars=[(v.name, v.type, [(t.id.name if t.id else None, t.data_path, t.bone_target) for t in v.targets]) for v in fc.driver.variables]))
out["drivers"] = drv
out["n_drivers_total"] = len(rig.animation_data.drivers) if rig.animation_data else 0
json.dump(out, open("D:/bfa_spikes_work/7171-measure/per_rig/bodymech/results/live_%s.json" % key, "w"), indent=1, default=str)
print("done", len(chan), "channels")
