import bpy, sys, json, re
sys.path.insert(0, "D:/bfa_spikes_work/7171-measure/per_rig/rain/code")
import rigload
rigload.open_rig("rain"); rig = rigload.find_armature(None)
pb = rig.pose.bones; OUT = "D:/bfa_spikes_work/7171-measure/per_rig/rain/out/"
res = {}
# 1. drivers by kind
kinds = {}
src_props = {}
for fc in rig.animation_data.drivers:
    dp = fc.data_path
    m = re.match(r'pose\.bones\["(.+?)"\]\.(.*)', dp)
    tail = m.group(2) if m else dp
    kind = re.sub(r'\[\d+\]', '[]', re.sub(r'"[^"]*"', '"x"', tail))
    kinds[kind] = kinds.get(kind, 0) + 1
    for v in fc.driver.variables:
        for t in v.targets:
            key = (t.id.name if t.id else None, t.bone_target, t.data_path or t.transform_type)
            src_props.setdefault(str(key), 0); src_props[str(key)] += 1
res["driver_kinds"] = kinds
res["driver_sources"] = {k: v for k, v in sorted(src_props.items(), key=lambda kv: -kv[1])}
# 2. drivers on ACT-Lips_Corner transform reads
act = []
for fc in rig.animation_data.drivers:
    for v in fc.driver.variables:
        for t in v.targets:
            if t.bone_target in ("ACT-Lips_Corner.L",):
                m = re.match(r'pose\.bones\["(.+?)"\]\.(.*)', fc.data_path)
                owner, tail = (m.group(1), m.group(2)) if m else (None, fc.data_path)
                act.append(dict(owner=owner, path=tail, expr=fc.driver.expression, type=fc.driver.type, var=v.name, vtype=v.type, ttype=t.transform_type, tspace=t.transform_space))
res["act_drivers"] = act[:30]; res["n_act_drivers"] = len(act)
# the bone ACT-Lips_Corner.L itself
b = pb["ACT-Lips_Corner.L"]
res["act_bone"] = dict(loc=list(b.location), lock_loc=list(b.lock_location), lock_rot=list(b.lock_rotation), constraints=[(c.type, c.name, getattr(c,'use_min_z',None), getattr(c,'min_z',None), getattr(c,'max_z',None), getattr(c,'use_max_z',None), getattr(c,'owner_space',None)) for c in b.constraints], collections=[c.name for c in b.bone.collections], vis=[c.is_visible for c in b.bone.collections], shape=b.custom_shape.name if b.custom_shape else None)
# the constraints it drives: an Action constraint?
ex = []
seen = set()
for fc in rig.animation_data.drivers:
    if any(t.bone_target == "ACT-Lips_Corner.L" for v in fc.driver.variables for t in v.targets):
        m = re.match(r'pose\.bones\["(.+?)"\]\.constraints\["(.+?)"\]\.(.*)', fc.data_path)
        if m and (m.group(1), m.group(2)) not in seen:
            seen.add((m.group(1), m.group(2))); c = pb[m.group(1)].constraints[m.group(2)]
            ex.append(dict(bone=m.group(1), con=c.name, type=c.type, influence=c.influence, expr=fc.driver.expression, path=m.group(3)))
res["act_constraints"] = ex[:6]; res["n_act_constraints"] = len(ex)
# 3. how the hinge / follow properties are consumed
for pname in ("head_hinge", "neck_hinge", "teeth_follow_mouth", "eye_target_parents", "fk_hinge_arm_left", "ik_parents_arm_left", "ik_pole_follow_hands", "ik_fingers_left", "grab_parent_left"):
    users = []
    for fc in rig.animation_data.drivers:
        if any((t.data_path and ('"%s"' % pname) in t.data_path) for v in fc.driver.variables for t in v.targets):
            users.append(re.sub(r'^pose\.bones\["(.+?)"\]\.', r'\1 ', fc.data_path)[:80] + "  expr=" + fc.driver.expression[:60])
    res["prop_" + pname] = dict(n_drivers=len(users), sample=users[:3])
# 4. visibility / selectability of the truth controls and the measured picks
truth = json.load(open("D:/bfa_spikes_work/7171-measure/results/score_heldF_rain.json"))
names = sorted({r["truth_ctrl"] for r in truth["rows"] if r["truth_ctrl"]} | {r["measured_ctrl"] for r in truth["rows"] if r["measured_ctrl"]} | {"MSTR-Hips","MSTR-Pelvis_Parent","FK-Upperarm_Parent.L","FK-Thigh_Parent.L","IK-Hand.L","IK-Foot.L","MSTR-Foot.L","IK-Hand_Parent.L","STR-Forearm3.L","STR-Spine1","ROOT"})
vis = {}
for n in names:
    p = pb.get(n)
    if not p: continue
    bb = p.bone
    vis[n] = dict(collections=[c.name for c in bb.collections], visible=[c.is_visible for c in bb.collections], hide=bb.hide, hide_select=bb.hide_select, shape=p.custom_shape.name if p.custom_shape else None, deform=bb.use_deform, parent=bb.parent.name if bb.parent else None)
res["vis"] = vis
res["ik_pose_flags"] = {k: pb["Properties_IKFK"][k] for k in pb["Properties_IKFK"].keys()}
json.dump(res, open(OUT + "probe_c.json", "w"), indent=1, default=str)
print("done")
