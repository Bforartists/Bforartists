"""REVIEW: what the ARP light rig itself says (headless, reads only). Joint limits of every kind, locks, IK settings, the IK/FK switch drivers (polarity), custom properties,
deform chain, and how far the map's facts could be found from the rig. usage: rr.sh facts <blend> facts_rev.py -- <out.json> <map.json>"""
import sys, os, json, re, math
import bpy
A = sys.argv[sys.argv.index("--") + 1:]; OUT, MP = A[0], A[1]
M = json.load(open(MP)); ob = bpy.data.objects[M["armature"]]; pb = ob.pose.bones; bones = ob.data.bones
out = {}
# 1. every limit the rig carries
lim = []
for p in pb:
    for c in p.constraints:
        if c.type.startswith("LIMIT"):
            d = dict(bone=p.name, type=c.type, name=c.name, infl=round(c.influence, 3), mute=c.mute, owner_space=getattr(c, "owner_space", None))
            if c.type == "LIMIT_ROTATION":
                d.update(x=[c.use_limit_x, round(math.degrees(c.min_x), 1), round(math.degrees(c.max_x), 1)], y=[c.use_limit_y, round(math.degrees(c.min_y), 1), round(math.degrees(c.max_y), 1)],
                         z=[c.use_limit_z, round(math.degrees(c.min_z), 1), round(math.degrees(c.max_z), 1)])
            lim.append(d)
    ikl = {ax: [getattr(p, "use_ik_limit_" + ax), round(math.degrees(getattr(p, "ik_min_" + ax)), 1), round(math.degrees(getattr(p, "ik_max_" + ax)), 1)] for ax in "xyz"}
    lk = [p.lock_ik_x, p.lock_ik_y, p.lock_ik_z]
    if any(v[0] for v in ikl.values()) or any(lk) or any(getattr(p, "ik_stiffness_" + a) > 0 for a in "xyz"):
        lim.append(dict(bone=p.name, type="IK_SETTINGS", ik_limits=ikl, lock_ik=lk, stiffness=[round(getattr(p, "ik_stiffness_" + a), 3) for a in "xyz"]))
out["limits"] = lim
# 2. the map's written controls and joint bones: rotation mode, locks, constraints, custom props
ctr = sorted(set([e["control"] for e in M["fk"].values()] + [M["translate"]["control"]] + [lm["ik"]["target"]["control"] for lm in M["limbs"].values()] + [lm["ik"]["pole"]["control"] for lm in M["limbs"].values()]))
out["controls"] = {c: dict(rot_mode=pb[c].rotation_mode, lock_rot=list(pb[c].lock_rotation), lock_loc=list(pb[c].lock_location), lock_scale=list(pb[c].lock_scale),
                           cons=[(k.type, k.name, round(k.influence, 2), getattr(k, "subtarget", "")) for k in pb[c].constraints], props={k: (pb[c][k] if isinstance(pb[c][k], (int, float, str)) else str(pb[c][k])) for k in pb[c].keys()},
                           parent=(bones[c].parent.name if bones[c].parent else None)) for c in ctr}
# 3. drivers: what reads ik_fk_switch, and the expression (polarity)
drv = list(ob.animation_data.drivers) if ob.animation_data else []
sw = []
for f in drv:
    vs = [(t.data_path or "") for v in f.driver.variables for t in v.targets]
    if any("ik_fk_switch" in s for s in vs): sw.append(dict(path=f.data_path, expr=f.driver.expression, vars=vs))
out["switch_drivers"] = sw
out["switch_drivers_n"] = len(sw)
# polarity from the rig: the FK copy constraint of the upper arm / thigh follows the switch value as written
pol = {}
for b in ("arm.l", "thigh.l", "arm.r", "thigh.r", "forearm.l", "leg.l"):
    if b not in pb: continue
    for c in pb[b].constraints:
        for f in drv:
            if f.data_path == 'pose.bones["%s"].constraints["%s"].influence' % (b, c.name): pol["%s/%s" % (b, c.name)] = f.driver.expression
out["polarity_exprs"] = pol
# 4. IK constraints
ik = []
for p in pb:
    for c in p.constraints:
        if c.type == "IK": ik.append(dict(owner=p.name, name=c.name, target=c.subtarget, pole=c.pole_subtarget, pole_angle=round(math.degrees(c.pole_angle), 1), chain=c.chain_count, stretch=c.use_stretch, infl=round(c.influence, 2), mute=c.mute))
out["ik_constraints"] = ik
# 5. deform bones in a chain order and which map joints use a non-deform read bone
defo = [b.name for b in bones if b.use_deform]
out["n_deform"] = len(defo); out["deform"] = defo
# 6. custom properties on any pose bone (what an animator could switch)
props = {}
for p in pb:
    ks = [k for k in p.keys() if not k.startswith("_")]
    if ks: props[p.name] = {k: (p[k] if isinstance(p[k], (int, float, str)) else str(p[k])) for k in ks}
out["bone_props"] = props
# 7. rest-pose bend of the knees and elbows (is the bend direction readable from rest?)
def ang(a, b, c):
    import numpy as np
    A_ = np.array(bones[a].head_local); B_ = np.array(bones[b].head_local); C_ = np.array(bones[c].head_local); u = B_ - A_; v = C_ - B_
    return round(math.degrees(math.acos(max(-1, min(1, (u @ v) / (np.linalg.norm(u) * np.linalg.norm(v)))))), 2)
out["rest_bend_deg"] = dict(knee_L=ang("thigh_twist.l", "leg_stretch.l", "foot.l"), elbow_L=ang("c_arm_twist_offset.l", "forearm_stretch.l", "hand.l"))
out["bone_x_axis"] = {b: [round(x, 4) for x in bones[b].matrix_local.col[0][:3]] for b in ("leg_stretch.l", "leg_stretch.r", "forearm_stretch.l", "c_leg_fk.l", "c_forearm_fk.l", "foot.l", "c_foot_fk.l")}
json.dump(out, open(OUT, "w"), indent=1, default=str)
print("LIMITS", json.dumps(lim))
print("SWITCH", len(sw), json.dumps(pol))
print("IK", json.dumps(ik))
print("DONE")
