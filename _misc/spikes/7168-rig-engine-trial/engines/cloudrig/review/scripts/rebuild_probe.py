"""Rebuild cases through CloudRig's own Generate operator, with and without our wrapper (bfa_wrap).

  run.sh <file id> rebuild_probe.py <config.json> <case> <wrap 0|1> <switches keyed|static> <out.json>

cases: none, lengthen, rename, add_bone, opt_segments, opt_footroll, opt_parentswitch, nla, slots, user_edits
"""
import bpy, sys, os, json, math, re, time
from mathutils import Vector, Quaternion, Matrix
sys.path.insert(0, os.path.dirname(__file__))
import rv_common as C
import bfa_wrap as W

a = C.args()
cfg = json.load(open(a[0])); CASE = a[1]; WRAP = a[2] == "1"; KEYED = a[3] == "keyed"; OUT = a[4]
res = {"case": CASE, "wrap": WRAP, "switches": a[3], "file": cfg["id"], "addon": C.enable_addon()}
sc = bpy.context.scene
meta = bpy.data.objects[cfg["rebuild"]["metarig"]]
RIG = cfg["armature"]
VI = int(a[5]) if len(a) > 5 else 0
var = cfg["variants"][VI]  # 0 = IK variant, 1 = FK variant
res["variant"] = var["name"]
FR = (1, 11, 21)


def rig():
    return bpy.data.objects[RIG]


R = rig()
P = R.pose.bones
if WRAP:
    W.install(meta, R)

# ---------------- switches: config values + non-default values for every switch (as the tester did)
SETS = [(s["path"], s["value"]) for s in var.get("set", [])]
props_bone = P["Properties"]
for k in sorted(props_bone.keys()):
    p = 'pose.bones["Properties"]["%s"]' % k
    if k.startswith(("ik_pole_follow_", "fk_hinge_")):
        SETS.append((p, 1.0))
    elif k.startswith("ik_stretch_"):
        SETS.append((p, 0.5))
    elif k.startswith("ik_parents_"):
        SETS.append((p, 1))
res["switches_set"] = SETS


def set_path(R, path, v):
    i = path.rfind("[")
    owner = R.path_resolve(path[:i]); key = path[i + 2:-2]
    owner[key] = type(owner[key])(v) if isinstance(owner[key], (int, float)) else v


def apply(R, spec, f):
    pb = R.pose.bones[spec["bone"]]
    ax = "XYZ".index(spec["axis"])
    if spec["channel"] == "rotation":
        ang = math.radians(spec["amount"]) * f
        if pb.rotation_mode == 'QUATERNION':
            v = [0, 0, 0]; v[ax] = 1; pb.rotation_quaternion = Quaternion(v, ang)
        elif pb.rotation_mode == 'AXIS_ANGLE':
            v = [0, 0, 0]; v[ax] = 1; pb.rotation_axis_angle = (ang, *v)
        else:
            e = [0, 0, 0]; e[ax] = ang; pb.rotation_euler = e
        return {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(pb.rotation_mode, "rotation_euler")
    l = [0, 0, 0]; l[ax] = spec["amount"] * f; pb.location = l
    return "location"


def key_pose(R, controls, frames=((1, 0.0), (21, 1.0)), keyed=True):
    for p, v in SETS:
        set_path(R, p, v)
    for fr, f in frames:
        for sp in controls:
            prop = apply(R, sp, f)
            R.pose.bones[sp["bone"]].keyframe_insert(prop, frame=fr, group=sp["bone"])
        if keyed:
            for p, v in SETS:
                R.keyframe_insert(p, frame=fr)


def deform_snap(R, rn=None):
    out = {}
    for f in FR:
        sc.frame_set(f)
        m = C.world_mats(R, C.deform_names(R))
        out[f] = m
    return out


def cmp_snap(a, b, rn=None):
    rn = rn or {}
    t = r = 0.0; missing = set()
    for f in FR:
        bb = b[f]
        for n, A in a[f].items():
            m = rn.get(n, n)
            if m not in bb:
                missing.add(n); continue
            B = bb[m]
            t = max(t, (A.translation - B.translation).length * 1000)
            d = A.to_quaternion().rotation_difference(B.to_quaternion()).angle
            r = max(r, math.degrees(min(d, 2 * math.pi - d)))
    return {"mm": round(t, 3), "deg": round(r, 3), "deform_bones_missing": sorted(missing)}


def bound_meshes(R):
    return [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == R for m in o.modifiers)]


def mesh_at(R, f=21):
    sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get(); out = {}
    for o in bound_meshes(R):
        e = o.evaluated_get(dg); me = e.to_mesh()
        out[o.name] = [(o.matrix_world @ v.co).copy() for v in me.vertices]; e.to_mesh_clear()
    return out


def mesh_cmp(a, b):
    m = 0.0
    for k in a:
        if k not in b:
            return None
        m = max(m, max((p - q).length for p, q in zip(a[k], b[k])))
    return round(m * 1000, 3)


def unbound_vertices(R):
    names = {b.name for b in R.data.bones if b.use_deform}
    n = 0
    for o in bound_meshes(R):
        gi = {g.index: g.name for g in o.vertex_groups}
        for v in o.data.vertices:
            if not any(gi[g.group] in names and g.weight > 0 for g in v.groups):
                n += 1
    return n


def weights(R):
    out = {}
    for o in bound_meshes(R):
        gi = {g.index: g.name for g in o.vertex_groups}
        out[o.name] = [sorted((gi[g.group], round(g.weight, 5)) for g in v.groups) for v in o.data.vertices]
    return out


def fcurve_state(R):
    ad = R.animation_data
    st = {"action": None}
    if not ad:
        return st
    st["nla_tracks"] = len(ad.nla_tracks)
    st["nla_strips"] = sum(len(t.strips) for t in ad.nla_tracks)
    if ad.action:
        act = ad.action
        st.update({"action": act.name, "users": act.users, "fake_user": act.use_fake_user,
                   "slot": ad.action_slot.identifier if ad.action_slot else None})
        tot = bad = 0; badl = []
        for ly in act.layers:
            for s in ly.strips:
                cb = s.channelbag(ad.action_slot) if ad.action_slot else None
                if cb is None:
                    continue
                for fc in cb.fcurves:
                    tot += 1
                    try:
                        R.path_resolve(fc.data_path)
                    except Exception:
                        bad += 1; badl.append(fc.data_path)
        st["fcurves"] = tot; st["unresolved"] = bad; st["unresolved_paths"] = badl[:12]
    return st


# ---------------- user-made things around the rig (same in every case)
for nm, bone in (("CHILD_on_FK-Toes", "FK-Toes.L"), ("CHILD_on_DEF-Knee", [b.name for b in R.data.bones if b.use_deform and b.name.startswith("DEF-Knee")][-1])):
    e = bpy.data.objects.new(nm, None); sc.collection.objects.link(e)
    e.parent = R; e.parent_type = 'BONE'; e.parent_bone = bone
    bpy.context.view_layer.update()
    e.matrix_world = Matrix.Translation(R.matrix_world @ R.pose.bones[bone].head)
eco = bpy.data.objects.new("CHILDOF_IK-Foot", None); sc.collection.objects.link(eco)
co = eco.constraints.new('CHILD_OF'); co.target = R; co.subtarget = "IK-Foot.L"
bpy.context.view_layer.update()
co.inverse_matrix = (R.matrix_world @ R.pose.bones["IK-Foot.L"].matrix).inverted()
# hand-painted weights: halve the weight of every DEF-Foot vertex
for o in bound_meshes(R):
    g = o.vertex_groups.get("DEF-Foot.L")
    if g:
        for v in o.data.vertices:
            for gg in v.groups:
                if gg.group == g.index:
                    gg.weight *= 0.5
res["hand_painted"] = "DEF-Foot.L weights halved"

controls = var["controls"]
user = {}
if CASE == "user_edits":
    # user constraint, its driver from a user property, rotation mode change, bbone edit, user custom property
    P["Properties"]["my_floor_limit"] = 1.0
    c = P["IK-Foot.L"].constraints.new('LIMIT_LOCATION'); c.name = "USER floor"; c.use_max_z = True; c.max_z = 0.05
    c.owner_space = 'LOCAL'
    fc = R.driver_add('pose.bones["IK-Foot.L"].constraints["USER floor"].influence')
    v = fc.driver.variables.new(); v.type = 'SINGLE_PROP'; v.targets[0].id = R
    v.targets[0].data_path = 'pose.bones["Properties"]["my_floor_limit"]'; fc.driver.expression = v.name
    user["rot_before"] = P["FK-Toes.L"].rotation_mode
    P["FK-Toes.L"].rotation_mode = 'YZX' if P["FK-Toes.L"].rotation_mode != 'YZX' else 'XYZ'
    defk = [b for b in R.data.bones if b.use_deform and b.bbone_segments > 1][0]
    user["bbone_bone"] = defk.name; user["bbone_before"] = defk.bbone_segments
    defk.bbone_segments = 3
    defk.bbone_easeout = 2.0
key_pose(R, controls, keyed=KEYED)
act = R.animation_data.action
res["action_name"] = act.name
if CASE == "nla":
    # push the keyed action into an NLA strip, add a second (additive) action on a second track; no active action
    ad = R.animation_data
    tr = ad.nla_tracks.new(); tr.name = "Base"
    st = tr.strips.new("base", 1, act); st.action_slot = ad.action_slot
    slot = ad.action_slot
    ad.action = None
    act2 = bpy.data.actions.new("ADD_layer")
    ad.action = act2
    ad.action_slot = act2.slots.new('OBJECT', R.name) if hasattr(act2, "slots") else None
    for fr, f in ((1, 0.0), (21, 1.0)):
        P["IK-Foot.L"].location = (0.05 * f, 0, 0)
        P["IK-Foot.L"].keyframe_insert("location", index=0, frame=fr)
    sl2 = ad.action_slot
    ad.action = None
    tr2 = ad.nla_tracks.new(); tr2.name = "Add"
    st2 = tr2.strips.new("add", 1, act2); st2.action_slot = sl2; st2.blend_type = 'ADD'
    P["IK-Foot.L"].location = (0, 0, 0)
    res["nla_setup"] = {"tracks": len(ad.nla_tracks), "act_users": act.users, "act2_users": act2.users}
if CASE == "slots":
    ad = R.animation_data
    s2 = act.slots.new('OBJECT', "alt_take")
    ad.action_slot = s2
    for fr, f in ((1, 0.0), (21, 1.0)):
        for sp in controls:
            prop = apply(R, sp, f * 0.5)
            P[sp["bone"]].keyframe_insert(prop, frame=fr, group=sp["bone"])
        for p, v in SETS:
            R.keyframe_insert(p, frame=fr)
    res["slots"] = [s.identifier for s in act.slots]; res["slot_assigned_before"] = ad.action_slot.identifier

# extra unassigned actions in the file
other = bpy.data.actions.new("OTHER_no_fake_user"); other2 = bpy.data.actions.new("OTHER_fake_user"); other2.use_fake_user = True

sc.frame_set(21)
before = deform_snap(R)
mesh_before = mesh_at(R)
children_before = {o.name: o.matrix_world.copy() for o in bpy.data.objects if o.name.startswith("CHILD")}
w_before = weights(R)
res["before"] = fcurve_state(R)
res["props_before"] = {k: P["Properties"][k] for k in P["Properties"].keys() if not k.startswith("bfa")}

# ---------------- the metarig change
mrn = {}
if CASE == "lengthen":
    bpy.context.view_layer.objects.active = meta; meta.hide_set(False); meta.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT'); eb = meta.data.edit_bones; b = eb["Thigh.L"]
    d = (b.tail - b.head) * 0.1; sub = [c.name for c in b.children_recursive]
    orig = {n: (eb[n].head.copy(), eb[n].tail.copy()) for n in sub}
    b.tail = b.tail + d
    for n in sub:
        eb[n].head = orig[n][0] + d; eb[n].tail = orig[n][1] + d
    bpy.ops.object.mode_set(mode='OBJECT')
elif CASE == "rename":
    meta.data.bones["Knee.L"].name = "Shin.L"
    mrn = {"Knee": "Shin"}
elif CASE == "add_bone":
    bpy.context.view_layer.objects.active = meta; meta.hide_set(False); meta.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT'); eb = meta.data.edit_bones; f = eb["Foot.L"]
    nb = eb.new("Strap.L"); nb.head = f.head + Vector((0.06, 0, 0)); nb.tail = nb.head + Vector((0, 0, 0.06)); nb.parent = f
    bpy.ops.object.mode_set(mode='OBJECT')
    meta.pose.bones["Strap.L"].cloudrig_component.component_type = "Chain: FK"
elif CASE == "opt_segments":
    meta.pose.bones["Thigh.L"].cloudrig_component.params.chain.segments = 1
elif CASE == "opt_footroll":
    meta.pose.bones["Thigh.L"].cloudrig_component.params.leg.use_foot_roll = False
elif CASE == "opt_parentswitch":
    meta.pose.bones["Thigh.L"].cloudrig_component.params.parenting.parent_switching = False

cap = W.capture(meta, R) if WRAP else None
if WRAP:
    res["captured"] = {"meta_rename": cap["meta_rename"], "props_bones": len(cap["props"]), "rot": cap["rot"], "bb": cap["bb"],
                       "user_cons": [x[0] + ":" + x[1]["name"] for x in cap["user_cons"]], "removed_cons": cap["removed_cons"],
                       "user_drivers": [d["path"] for d in cap["user_drivers"]], "nla": len(cap["nla"]), "children": [c[:2] for c in cap["children"]]}
rr, ms = C.press_generate(meta)
res["press"] = {"result": str(rr), "ms": round(ms, 1), "warnings": len(meta.cloudrig.generator.logs),
                "warning_kinds": sorted({l.description_short for l in meta.cloudrig.generator.logs})}
R2 = rig()
if WRAP:
    W.store(meta, R2)
    res["wrapper_log"] = W.restore(meta, R2, cap)
rn = (res.get("wrapper_log") or {}).get("name_map") or {}
P2 = R2.pose.bones
res["after"] = fcurve_state(R2)
res["props_after"] = {k: P2["Properties"][k] for k in P2["Properties"].keys() if not k.startswith("bfa")} if "Properties" in P2 else None
res["switch_values_changed"] = {k: [res["props_before"][k], res["props_after"].get(k)] for k in res["props_before"]
                                if res["props_after"] is not None and res["props_before"][k] != res["props_after"].get(k)}
after = deform_snap(R2)
# for renamed bones without wrapper, compare by stem substitution so the number shows the pose, not the name
cmp_map = dict(rn)
if not cmp_map and mrn:
    names2 = {b.name for b in R2.data.bones}
    for n in before[1]:
        m = n
        for sa, sb in mrn.items():
            m = re.sub(r'(?<![A-Za-z0-9])' + sa + r'(?![A-Za-z0-9])', sb, m)
        if m in names2:
            cmp_map[n] = m
res["deform_vs_before"] = cmp_snap(before, after, cmp_map)
res["per_bone_f21"] = {}
for n, A in before[21].items():
    m = cmp_map.get(n, n)
    if m in after[21]:
        B = after[21][m]; dq = A.to_quaternion().rotation_difference(B.to_quaternion()).angle
        res["per_bone_f21"][n] = [round((A.translation - B.translation).length * 1000, 3), round(math.degrees(min(dq, 2 * math.pi - dq)), 3)]
res["mesh_vs_before_mm_f21"] = mesh_cmp(mesh_before, mesh_at(R2))
res["unbound_vertices"] = unbound_vertices(R2)
res["weights_unchanged"] = weights(R2) == w_before
sc.frame_set(21)
res["children_vs_before_mm"] = {n: round((bpy.data.objects[n].matrix_world.translation - m.translation).length * 1000, 3)
                                for n, m in children_before.items()}
res["children_pos"] = {n: [[round(x, 4) for x in m.translation], [round(x, 4) for x in bpy.data.objects[n].matrix_world.translation]] for n, m in children_before.items()}
res["children_parent"] = {n: [bpy.data.objects[n].parent.name if bpy.data.objects[n].parent else None, bpy.data.objects[n].parent_bone]
                          for n in children_before}
res["childof_target_ok"] = eco.constraints[0].target == R2 and eco.constraints[0].subtarget in P2
res["childof_vs_before_mm"] = None
res["user_edits_after"] = {}
if CASE == "user_edits":
    ue = res["user_edits_after"]
    ue["user_constraint_present"] = "USER floor" in P2["IK-Foot.L"].constraints
    ue["user_driver_present"] = any('USER floor' in fc.data_path for fc in (R2.animation_data.drivers if R2.animation_data else []))
    ue["user_prop_present"] = "my_floor_limit" in P2["Properties"].keys()
    ue["rot_mode"] = [user["rot_before"], P2["FK-Toes.L"].rotation_mode]
    ue["bbone"] = [user["bbone_bone"], user["bbone_before"], R2.data.bones[user["bbone_bone"]].bbone_segments,
                   R2.data.bones[user["bbone_bone"]].bbone_easeout]
# saved copy: which actions does the file keep?
fp = os.path.join(C.REVIEW, "tmp", "rb_%s_%s_%d_%s.blend" % (cfg["id"], CASE, WRAP, a[3]))
bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True, compress=True)
with bpy.data.libraries.load(fp) as (df, dt):
    res["actions_in_saved_copy"] = list(df.actions)
os.remove(fp)
res["counts_after"] = {k: v for k, v in C.size_report(R2).items() if k in ("bones", "deform", "constraints", "drivers")}
C.dump(res, OUT)
print("RB DONE", CASE, WRAP, a[3], res["deform_vs_before"], res["mesh_vs_before_mm_f21"], res["after"].get("unresolved"))
