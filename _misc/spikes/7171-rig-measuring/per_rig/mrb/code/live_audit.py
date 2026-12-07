import bpy, sys, os, json, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np, rigload
import measure_frozen as MF
from mathutils import Matrix, Quaternion, Vector
info = rigload.open_rig("mrb"); rig = rigload.find_armature()
out = dict(info=info)
m = MF.Measurer(rig); m.setup(json.load(open("D:/bfa_spikes_work/7171-measure/per_rig/mrb/tmp/extra_mrb.json")))
cands, cst = m.candidates()
m.hide_on()
R0, H0 = m.baseline(); height, Hh, Tt = m.height(H0)
m.eps_r = 2e-5; m.eps_t = 1e-6 * height
names = m.deform_names; idx = {n: i for i, n in enumerate(names)}
dpar = m.dparent
pb = rig.pose.bones

def rel_info(R, H, b):
    """world delta rot vector of bone b and relative to its deform parent, angles"""
    rv = MF.rotvecs(R, R0) @ m.Wn.T
    p = dpar[idx[b]]
    a = np.linalg.norm(rv[idx[b]]); rel = np.linalg.norm(rv[idx[b]] - rv[p]) if p >= 0 else a
    return rv, a, rel

def pose_after(ctrl, kind, axis, amount):
    p = pb[ctrl]; s = m._save(p)
    m._apply(p, kind, axis, amount)
    M = m.evaluate(); R, H = m.pose_of(M)
    full = m.last_full.copy()
    m._restore(p, s); m.evaluate()
    return R, H, full

# ---------- E3 joint audit: for truth and measured controls, amplitude 0.05 / 0.3 / 0.8 rad about each unlocked rotation axis
pairs = {  # joint: (target bone, truth ctrl, measured-by-frozen ctrl)
 "spine1": ("lowerSpine", "lowerSpine", "bodyRoot"), "spine2": ("upperSpine", "lowerSpine", "root"),
 "neck": ("lowerNeck", "lowerNeck", "root"), "head": ("head", "head", "root"),
 "hips": ("hips", "hips", "hips"), "clav_L": ("L_clavice", "L_clavice", "L_clavice"), "uarm_L": ("L_arm", "L_arm", "L_arm"),
 "foot_R": ("R_foot", "R_foot", "R_foot"), "toe_L": ("L_toe", "L_toe", "L_toe"), "hand_R": ("R_hand","R_hand","R_hand"),
}
E3 = []
for j, (bone, tc, mc) in pairs.items():
    for role, c in (("truth", tc), ("measured", mc)):
        p = pb[c]
        for ax in range(3):
            if p.lock_rotation[ax]: continue
            for amt in (0.05, 0.3, 0.8):
                R, H, full = pose_after(c, 'rot', ax, amt)
                rv = MF.rotvecs(R, R0) @ m.Wn.T
                k = idx[bone]; par = dpar[k]
                a = float(np.linalg.norm(rv[k])); rel = float(np.linalg.norm(rv[k] - rv[par])) if par >= 0 else a
                moved = np.linalg.norm(rv, axis=1) > 1e-4
                # who moves: names of moved deform bones whose deform parent did not move equally (top of the moved set)
                top = [names[i] for i in np.where(moved)[0] if dpar[i] < 0 or not moved[dpar[i]]]
                E3.append(dict(joint=j, role=role, ctrl=c, axis=ax, amp=amt, bone=bone, world_ratio=a / amt, rel_ratio=rel / amt, n_moved=int(moved.sum()), moved_roots=top[:8],
                                head_shift_mm=float(np.linalg.norm(H[k] - H0[k]) * 1000)))
out["E3"] = E3

# ---------- E2 coupling: spine and neck chain, per-bone world angle and relative angle, amplitude 0.05 and 0.3
chain = ["lowerSpine", "upperSpine", "lowerNeck", "upperNeck", "head"]
E2 = []
for c in ("lowerSpine", "lowerNeck", "head", "upperSpine", "upperNeck"):
    for ax in range(3):
        if pb[c].lock_rotation[ax]: continue
        for amt in (0.05, 0.3, -0.3):
            R, H, full = pose_after(c, 'rot', ax, amt)
            rv = MF.rotvecs(R, R0) @ m.Wn.T
            row = {}
            for b in chain:
                k = idx[b]; par = dpar[k]
                row[b] = dict(world=float(np.dot(rv[k], rv[idx[c]] / max(np.linalg.norm(rv[idx[c]]), 1e-12))) / amt if np.linalg.norm(rv[idx[c]]) > 1e-9 else float(np.linalg.norm(rv[k]) / abs(amt)),
                              rel=float(np.linalg.norm(rv[k] - rv[par]) / abs(amt)) if par >= 0 else None)
            E2.append(dict(ctrl=c, axis=ax, amp=amt, rows=row))
out["E2"] = E2
# upperSpine/lowerSpine pose channel values after nudging: show constraint-driven
# ---------- E1 switches
sw_bones = {"L_legIK_FKSwitch": 0, "R_legIK_FKSwitch": 0, "L_armIK_FKSwitch": 2, "R_armIK_FKSwitch": 2}
E1 = dict(bones={}, states=[])
drv = rig.animation_data.drivers
driven = {}
for d in drv:
    v = d.driver.variables[0]; t = v.targets[0]
    key = (d.data_path)
    fc_pts = [(tuple(k.co), k.interpolation) for k in d.keyframe_points]
    mods = [(mm.type, getattr(mm, 'coefficients', None) and list(mm.coefficients), getattr(mm,'use_restricted_range',None)) for mm in d.modifiers]
    driven.setdefault(t.bone_target, []).append(dict(path=d.data_path, var_type=t.transform_type, space=t.transform_space, kpts=fc_pts, mods=[str(x) for x in mods], extrap=d.extrapolation, expr=d.driver.expression, dtype=d.driver.type))
E1["drivers"] = driven
def infl_dump():
    ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
    res = {}
    for d in drv:
        path = d.data_path  # pose.bones["X"].constraints["Y"].influence
        bn = path.split('"')[1]; cn = path.split('"')[3]
        try: res["%s/%s" % (bn, cn)] = round(ev.pose.bones[bn].constraints[cn].influence, 4)
        except Exception: res["%s/%s" % (bn, cn)] = "NO SUCH CONSTRAINT"
    return res
rig.update_tag(); m.evaluate()
E1["default_loc"] = {b: list(pb[b].location) for b in sw_bones}
E1["default_infl"] = infl_dump()
# scan each switch bone along its channel from -0.1..0.1 in 0.025 steps
scan = {}
for b, ax in sw_bones.items():
    s0 = list(pb[b].location); rows = []
    for v in np.linspace(-0.1, 0.1, 9):
        loc = list(s0); loc[ax] = float(v); pb[b].location = loc; rig.update_tag(); m.evaluate()
        inf = infl_dump()
        # only constraints driven by this bone
        mine = [dd['path'] for dd in driven[b]]
        rows.append((round(float(v), 3), {p.split('"')[1] + "/" + p.split('"')[3]: inf[p.split('"')[1] + "/" + p.split('"')[3]] for p in mine}))
    pb[b].location = s0; rig.update_tag(); m.evaluate()
    scan[b] = rows
E1["scan"] = scan
out["E1"] = E1
json.dump(out, open("D:/bfa_spikes_work/7171-measure/per_rig/mrb/results/live_audit.json", "w"), indent=1, default=str)
m.hide_off()
print("AUDIT DONE")
