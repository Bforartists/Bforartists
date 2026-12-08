"""Rebuild cases on an Auto-Rig Pro rig, through the add-on's own operators (reviewer's code).

  -- <config.json> <case> <out.json> [variant=ik]

Every case: key the config variant (switch keyed) with keyframe_insert, snapshot deform matrices at frames 1/11/21,
do the user's edit through the add-on's operators, press Match to Rig with INVOKE_DEFAULT (as the button), then record:
action assigned, users, fcurves that resolve, switch values, deform names, deform pose vs before, mesh, weights,
action in a saved copy. Cases:
  unchanged      press on the unchanged rig (also the static-switch run)
  edits          user edits on the generated rig before the press (rotation mode, shape scale, locks, b-bone segments,
                 IK stretch, one ARP constraint deleted, one ARP constraint influence changed, one ARP driver changed,
                 one mechanism bone deleted, one user bone added)
  proportion     <ref_bone> lengthened by 10 % (children moved along), press; rest-pose mesh; then Bind (re-weight) timed
  opt:<limb ref bone>:<key>=<value>[,...]   change a Limb Options value stored on a reference bone, run Limb Options, press
  add_limb:<preset>   add a limb with the add-on's Add Limb, press
  rename_ctrl:<bone>  rename a generated control, press;  then the wrapper fix (rename back, press, rename again)
  rename_ref:<bone>   rename a reference bone, press
  rename_def:<bone>   rename a deform bone, press
"""
import bpy, os, sys, json, time, importlib.util, math
from mathutils import Vector
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("rv", os.path.join(here, "rv_common.py"))
rv = importlib.util.module_from_spec(spec); spec.loader.exec_module(rv)
A = rv.argv()
cfg = json.load(open(A[0])); CASE = A[1]; OUT = A[2]
VAR = A[3] if len(A) > 3 else "ik"
WORK = os.path.join(rv.REVIEW, "work")
ok, ms = rv.enable_arp()
res = {"id": cfg["id"], "case": CASE, "variant": VAR, "addon_enabled": ok, "enable_ms": ms}
rig = bpy.data.objects[cfg["armature"]]
var = next(v for v in cfg["variants"] if v["name"] == VAR)
keyed = not CASE.startswith("static")
act = rv.key_variant(rig, var, keyed_switch=keyed)
act_name = act.name
names0 = rv.deform_names(rig)
before = rv.snapshot(rig)
mesh0 = rv.mesh_eval(rig)
w0 = rv.weights(rig)
counts0 = rv.rig_counts(rig)
bpy.context.scene.frame_set(21)
sw0 = {s["path"]: rig.path_resolve(s["path"]) for s in var.get("set", [])}
res["before"] = {"counts": counts0, "action": act_name, "users": act.users, "fcurves": len(rv.action_fcurves(act))}
bpy.context.scene.frame_set(1)
heads0 = {b.name: (rig.matrix_world @ b.head_local).copy() for b in rig.data.bones}
deform0 = [b.name for b in rig.data.bones if b.use_deform]
parents0 = {b.name: [p.name for p in b.parent_recursive] for b in rig.data.bones}
res["steps"] = []


def step(label, fn):
    t = time.perf_counter(); err = None; r = None
    try:
        r = fn()
    except Exception as e:
        err = repr(e)[:400]
    res["steps"].append({"step": label, "result": str(r)[:200], "error": err, "ms": round((time.perf_counter() - t) * 1000, 1)})
    rv.log(label, r, err)
    return r


def edit_ref_mode():
    rv.select_only(rig)
    rv.op(bpy.ops.arp.edit_ref)   # the "Edit Reference Bones" button
    return bpy.context.mode


def select_edit_bone(name):
    for b in rig.data.edit_bones:
        b.select = b.select_head = b.select_tail = False
    eb = rig.data.edit_bones[name]
    eb.select = eb.select_head = eb.select_tail = True
    rig.data.edit_bones.active = eb


def record(tag):
    rig2 = bpy.data.objects.get(cfg["armature"])
    ad = rig2.animation_data
    a2 = ad.action if ad else None
    out = {"same_object": rig2 is rig, "action_assigned": a2 is not None and a2.name == act_name,
           "action_users": bpy.data.actions[act_name].users if act_name in bpy.data.actions else None,
           "counts": rv.rig_counts(rig2)}
    n, bad, badl = rv.fcurves_resolving(rig2, bpy.data.actions.get(act_name))
    out["fcurves_total_unresolved"] = [n, bad, badl]
    bpy.context.scene.frame_set(21)
    sw = {}
    for p in sw0:
        try:
            sw[p] = rig2.path_resolve(p)
        except Exception as e:
            sw[p] = "missing"
    out["switch_at_f21_before_after"] = {p: (sw0[p], sw[p]) for p in sw0}
    names1 = rv.deform_names(rig2)
    out["deform_gone"] = sorted(set(names0) - set(names1))[:30]
    out["deform_new"] = sorted(set(names1) - set(names0))[:30]
    after = rv.snapshot(rig2, names=[n for n in names0 if n in names1])
    out["deform_pose_vs_before"] = rv.snap_diff({f: {k: v for k, v in before[f].items() if k in names1} for f in before}, after)
    bpy.context.scene.frame_set(21)
    out["mesh_vs_before_f21_mm"] = None
    m1 = rv.mesh_eval(rig2)
    bpy.context.scene.frame_set(21)
    out["weights"] = rv.weights_diff(w0, rv.weights(rig2))
    out["actions_in_saved_copy"] = rv.saved_copy_actions(os.path.join(WORK, "rb_%s.blend" % os.getpid()))
    heads1 = {b.name: (rig2.matrix_world @ b.head_local) for b in rig2.data.bones}
    mv = {k: (heads1[k] - heads0[k]).length * 1000 for k in heads0 if k in heads1 and rig2.data.bones[k].use_deform}
    out["rest_deform_joint_move_mm_max"] = round(max(mv.values()), 2) if mv else None
    res[tag] = out
    rv.log(tag, {k: out[k] for k in ("same_object", "action_assigned", "action_users", "counts", "fcurves_total_unresolved",
                                    "deform_gone", "deform_new", "deform_pose_vs_before")})
    return out


def frame_mesh(fr):
    bpy.context.scene.frame_set(fr)
    return rv.mesh_eval(rig)


mesh_f21_before = None
bpy.context.scene.frame_set(21)
mesh_f21_before = rv.mesh_eval(rig)
bpy.context.scene.frame_set(1)

if CASE in ("unchanged", "static"):
    res["press"] = rv.press_match(rig)
    record("after")
    m = frame_mesh(21); res["after"]["mesh_vs_before_f21_mm"] = rv.mesh_diff(mesh_f21_before, m)
    res["presses_ms"] = [rv.press_match(rig)["ms"] for _ in range(3)]

elif CASE in ("edits", "delete_bone"):
    pb = rig.pose.bones; db = rig.data.bones
    ed = {}
    DO = CASE == "edits"
    ctrl = var["controls"][0]["bone"]
    pole = next((c["bone"] for c in var["controls"] if "pole" in c["bone"]), ctrl)
    side = ctrl[-2:]
    # 1 rotation mode of a keyed control (not keyed in rotation channel on IK pole)
    ed["rot_mode"] = (pole, pb[pole].rotation_mode, "QUATERNION" if pb[pole].rotation_mode != "QUATERNION" else "XYZ")
    if DO: pb[pole].rotation_mode = ed["rot_mode"][2]
    # 2 custom shape scale on a control without driver on it
    shp = "c_foot_roll_cursor" + side if "c_foot_roll_cursor" + side in pb else pole
    if DO: pb[shp].custom_shape_scale_xyz = (2.0, 2.0, 2.0); ed["shape_scale"] = shp
    # 3 lock
    if DO: pb[ctrl].lock_rotation[1] = True; ed["lock_rot_y"] = ctrl
    # 4 b-bone segments on a deform bone
    defb = next(n for n in names0 if n.startswith(("thigh_stretch", "arm_stretch", "leg_stretch")))
    ed["bbone_segments"] = (defb, db[defb].bbone_segments, db[defb].bbone_segments + 3)
    if DO: db[defb].bbone_segments = db[defb].bbone_segments + 3
    # 5 IK stretch on an IK chain bone
    ikb = next((p.name for p in pb if any(c.type == 'IK' for c in p.constraints)), None)
    if DO: ed["ik_stretch"] = (ikb, pb[ikb].ik_stretch, 0.37); pb[ikb].ik_stretch = 0.37
    # 6 delete one ARP constraint, 7 change one ARP constraint influence
    victim = next(p for p in pb if p.name.startswith(("foot" + side, "hand" + side)) and len(p.constraints) > 1)
    cdel = victim.constraints[-1]; ed["deleted_constraint"] = (victim.name, cdel.name, cdel.type)
    if DO: victim.constraints.remove(cdel)
    lim = next((p for p in pb for c in p.constraints if c.type == 'LIMIT_ROTATION'), None)
    if lim:
        c = next(c for c in lim.constraints if c.type == 'LIMIT_ROTATION')
        if DO: ed["influence_changed"] = (lim.name, c.name, c.influence, 0.42); c.influence = 0.42
    # 8 change one ARP driver expression
    dfc = next(fc for fc in rig.animation_data.drivers if fc.driver.expression in ("1-var", "var") and "custom_shape" not in fc.data_path)
    ed["driver_changed"] = (dfc.data_path, dfc.array_index, dfc.driver.expression, "var*0.5")
    if DO: dfc.driver.expression = "var*0.5"
    # 9 delete one mechanism bone, 10 add a user bone
    rv.select_only(rig); rv.op(bpy.ops.object.mode_set, mode='EDIT')
    mech = next(n for n in ("leg_ik_nostr" + side, "forearm_ik_nostr" + side, "thigh_ik_nostr" + side) if n in rig.data.edit_bones)
    if CASE == "delete_bone":
        rig.data.edit_bones.remove(rig.data.edit_bones[mech]); ed["deleted_mech_bone"] = mech
    nb = rig.data.edit_bones.new("user_extra"); nb.head = (0, 0, 0); nb.tail = (0, 0, 0.1); nb.parent = rig.data.edit_bones.get("c_traj")
    rv.op(bpy.ops.object.mode_set, mode='OBJECT')
    res["edits"] = ed
    res["press"] = rv.press_match(rig)
    pb = rig.pose.bones; db = rig.data.bones
    kept = {}
    kept["rot_mode"] = pb[pole].rotation_mode
    kept["shape_scale"] = tuple(round(x, 3) for x in pb[shp].custom_shape_scale_xyz)
    kept["lock_rot_y"] = pb[ctrl].lock_rotation[1]
    kept["bbone_segments"] = db[defb].bbone_segments if defb in db else "bone gone"
    kept["ik_stretch"] = round(pb[ikb].ik_stretch, 3) if ikb in pb else "bone gone"
    vv = pb.get(ed["deleted_constraint"][0])
    kept["deleted_constraint_back"] = bool(vv and vv.constraints.get(ed["deleted_constraint"][1]))
    if lim and "influence_changed" in ed:
        kept["influence"] = round(pb[ed["influence_changed"][0]].constraints[ed["influence_changed"][1]].influence, 3)
    fc = rig.animation_data.drivers.find(ed["driver_changed"][0], index=ed["driver_changed"][1])
    kept["driver_expr"] = fc.driver.expression if fc else "driver gone"
    kept["deleted_mech_bone_back"] = mech in rig.data.bones
    kept["user_bone_kept"] = "user_extra" in rig.data.bones
    res["kept_after_press"] = kept
    record("after")

elif CASE == "proportion":
    e = cfg["rebuild"]
    step("edit_ref", edit_ref_mode)
    eb = rig.data.edit_bones; b = eb[e["ref_bone"]]
    d = (b.tail - b.head) * (e["factor"] - 1.0); L0 = b.length
    kids = b.children_recursive; old = {k.name: (k.head.copy(), k.tail.copy()) for k in kids}
    b.tail = b.tail + d
    for k in kids:
        k.head = old[k.name][0] + d; k.tail = old[k.name][1] + d
    res["edit"] = {"bone": e["ref_bone"], "len_before": round(L0, 4), "len_after": round(b.length, 4), "children_moved": len(kids),
                   "mirror_x": rig.data.use_mirror_x}
    res["press"] = rv.press_match(rig)
    record("after")
    m = frame_mesh(21); res["after"]["mesh_vs_before_f21_mm"] = rv.mesh_diff(mesh_f21_before, m)
    # rest pose: does the mesh move at all at rest?
    rig.data.pose_position = 'REST'; bpy.context.view_layer.update()
    rest_mesh = rv.mesh_eval(rig)
    rig.data.pose_position = 'POSE'
    orig = {o.name: [o.matrix_world @ v.co for v in o.data.vertices] for o in rv.bound_meshes(rig)}
    res["rest_mesh_vs_undeformed_mm"] = rv.mesh_diff(orig, rest_mesh)
    # IK foot / hand control rest position move (keys are local offsets: the world target moves with the rest)
    c0 = var["controls"][-1]["bone"]
    res["keyed_control_rest_move_mm"] = {c["bone"]: round(((rig.matrix_world @ rig.data.bones[c["bone"]].head_local) - heads0[c["bone"]]).length * 1000, 2)
                                         for c in var["controls"]}
    # refit = Bind again (the add-on's own skinning); hand-painted weights would be replaced
    meshes = rv.bound_meshes(rig)
    wpre = rv.weights(rig)
    rv.select_only(rig)
    for m_ in meshes:
        m_.select_set(True)
    bpy.context.view_layer.objects.active = rig
    t = time.perf_counter()
    try:
        r = rv.op(bpy.ops.arp.bind_to_rig)
        res["bind"] = {"result": str(r), "ms": round((time.perf_counter() - t) * 1000, 1)}
    except Exception as ex:
        res["bind"] = {"error": repr(ex)[:300], "ms": round((time.perf_counter() - t) * 1000, 1)}
    if bpy.context.mode != 'OBJECT':
        rv.op(bpy.ops.object.mode_set, mode='OBJECT')
    res["bind"]["weights_vs_before_bind"] = rv.weights_diff(wpre, rv.weights(rig))
    res["bind"]["action_still_assigned"] = bool(rig.animation_data and rig.animation_data.action and rig.animation_data.action.name == act_name)
    m2 = frame_mesh(21)
    res["bind"]["posed_mesh_f21_vs_before_edit_mm"] = rv.mesh_diff(mesh_f21_before, m2)
    res["bind"]["posed_mesh_f21_vs_after_press_mm"] = rv.mesh_diff(m, m2)

elif CASE.startswith("opt:"):
    _, refb, kv = CASE.split(":", 2)
    step("edit_ref", edit_ref_mode)
    select_edit_bone(refb)
    eb = rig.data.edit_bones[refb]
    chg = {}
    for item in kv.split(","):
        k, v = item.split("=")
        v = type(eb[k])(float(v)) if k in eb.keys() and isinstance(eb[k], (int, float)) else int(v)
        chg[k] = (eb.get(k), v); eb[k] = v
    res["option_change"] = {"bone": refb, "changes": chg}
    step("limb_options_unpatched", lambda: rv.op(bpy.ops.arp.show_limb_params, 'EXEC_DEFAULT', load_settings_when_exec=True))
    if res["steps"][-1]["error"]:
        modname = next(m for m in sys.modules if m.endswith("auto_rig_pro.src.auto_rig") or m.endswith("auto_rig_pro-master.src.auto_rig"))
        rv.init_stand_in(modname, "ARP_OT_show_limb_params")
        if bpy.context.mode != 'EDIT_ARMATURE':
            rv.op(bpy.ops.object.mode_set, mode='EDIT')
        select_edit_bone(refb)
        step("limb_options_with_init_stand_in", lambda: rv.op(bpy.ops.arp.show_limb_params, 'EXEC_DEFAULT', load_settings_when_exec=True, reset_to_default_settings=False))
    res["counts_after_limb_options"] = rv.rig_counts(rig)
    res["new_ref_bones"] = sorted(b.name for b in rig.data.bones if "_ref" in b.name and b.name not in heads0)
    res["press"] = rv.press_match(rig)
    record("after")
    res["bones_gone"] = sorted(set(heads0) - {b.name for b in rig.data.bones})[:40]
    res["bones_new"] = sorted({b.name for b in rig.data.bones} - set(heads0))[:60]
    m = frame_mesh(21); res["after"]["mesh_vs_before_f21_mm"] = rv.mesh_diff(mesh_f21_before, m)
    # vertex groups of the new deform bones present?
    meshes = rv.bound_meshes(rig)
    res["new_deform_without_vertex_group"] = sorted(n for n in res["after"]["deform_new"]
                                                    if not any(n in m_.vertex_groups for m_ in meshes))
    # ---- what a wrapper of ours could restore after the option change (no re-bind)
    wrap = {}
    #  (a) deform flags the file had (the test file's manual fix) and the add-on switched off
    flags = [n for n in deform0 if n in rig.data.bones and not rig.data.bones[n].use_deform]
    for n in flags:
        rig.data.bones[n].use_deform = True
    wrap["deform_flags_restored"] = flags
    #  (b) vertex groups of deform bones that no longer exist: merge into the nearest surviving deform ancestor
    merged = {}
    for m_ in meshes:
        for g in list(m_.vertex_groups):
            if g.name in deform0 and g.name not in rig.data.bones:
                tgt = next((a for a in parents0.get(g.name, []) if a in rig.data.bones and rig.data.bones[a].use_deform), None)
                if tgt is None:
                    continue
                tg = m_.vertex_groups.get(tgt) or m_.vertex_groups.new(name=tgt)
                for v in m_.data.vertices:
                    for ge in v.groups:
                        if ge.group == g.index and ge.weight > 0:
                            tg.add([v.index], ge.weight, 'ADD')
                merged[g.name] = tgt
                m_.vertex_groups.remove(g)
    wrap["groups_merged_into_ancestor"] = merged
    #  (c) spine count changed: keep the chest animation on the top spine control
    remap = {}
    if "spine_count" in kv:
        old_top = "c_spine_%02d.x" % (int(chg["spine_count"][0]) - 1)
        new_top = "c_spine_%02d.x" % (int(chg["spine_count"][1]) - 1)
        a_ = bpy.data.actions[act_name]
        for fc in rv.action_fcurves(a_):
            if '"%s"' % old_top in fc.data_path:
                fc.data_path = fc.data_path.replace(old_top, new_top); remap[old_top] = new_top
        rig.pose.bones[old_top].rotation_euler = (0, 0, 0); rig.pose.bones[old_top].rotation_quaternion = (1, 0, 0, 0)
    wrap["fcurves_remapped"] = remap
    m2 = frame_mesh(21)
    wrap["mesh_f21_vs_before_mm"] = rv.mesh_diff(mesh_f21_before, m2)
    common = [n for n in names0 if n in rig.data.bones]
    wrap["deform_pose_vs_before"] = rv.snap_diff({f: {k: v for k, v in before[f].items() if k in common} for f in before},
                                                 rv.snapshot(rig, names=common))
    res["wrapper"] = wrap

elif CASE.startswith("add_limb:"):
    preset = CASE.split(":", 1)[1]
    rv.select_only(rig)
    step("add_limb", lambda: rv.op(bpy.ops.arp.add_limb, limbs_presets=preset))
    if bpy.context.mode != 'OBJECT':
        rv.op(bpy.ops.object.mode_set, mode='OBJECT')
    res["new_ref_bones"] = sorted(b.name for b in rig.data.bones if "_ref" in b.name and b.name not in heads0)
    res["press"] = rv.press_match(rig)
    record("after")
    res["bones_new"] = len({b.name for b in rig.data.bones} - set(heads0))
    m = frame_mesh(21); res["after"]["mesh_vs_before_f21_mm"] = rv.mesh_diff(mesh_f21_before, m)

elif CASE.startswith(("rename_ctrl:", "rename_ref:", "rename_def:")):
    kind, bn = CASE.split(":", 1)
    new = bn.replace(".", "_RENAMED.", 1)
    rig.data.bones[bn].name = new           # RNA rename: Blender updates F-curve paths, drivers, constraints, vertex groups
    res["renamed"] = (bn, new)
    n, bad, badl = rv.fcurves_resolving(rig, act)
    res["fcurves_after_rename_before_press"] = [n, bad]
    res["press"] = rv.press_match(rig)
    record("after")
    res["after"]["old_name_back"] = bn in rig.data.bones
    res["after"]["renamed_still_there"] = new in rig.data.bones
    if new in rig.data.bones:
        pbn = rig.pose.bones[new]
        res["after"]["renamed_bone_constraints"] = [(c.type, c.subtarget if hasattr(c, "subtarget") else "") for c in pbn.constraints]
        res["after"]["renamed_bone_parent"] = rig.data.bones[new].parent.name if rig.data.bones[new].parent else None
        res["after"]["renamed_used_by"] = sorted({p.name for p in rig.pose.bones for c in p.constraints
                                                  if getattr(c, "subtarget", "") == new or getattr(c, "pole_subtarget", "") == new})[:10]
    if bn in rig.data.bones:
        pbo = rig.pose.bones[bn]
        res["after"]["old_name_bone_used_by"] = sorted({p.name for p in rig.pose.bones for c in p.constraints
                                                        if getattr(c, "subtarget", "") == bn or getattr(c, "pole_subtarget", "") == bn})[:10]
    m = frame_mesh(21); res["after"]["mesh_vs_before_f21_mm"] = rv.mesh_diff(mesh_f21_before, m)
    # wrapper fix: give ARP its names back for the press, then rename again
    if kind != "rename_def" or True:
        if bn in rig.data.bones and new in rig.data.bones:
            res["wrapper"] = "both names exist after the press; wrapper fix not applicable as rename-back"
        elif new in rig.data.bones:
            rig.data.bones[new].name = bn
            res["wrapper_press"] = rv.press_match(rig)
            rig.data.bones[bn].name = new
            record("after_wrapper")
            res["after_wrapper"]["mesh_vs_before_f21_mm"] = rv.mesh_diff(mesh_f21_before, frame_mesh(21))
elif CASE == "rename_ref_edit":
    e = cfg["rebuild"]; bn = e["ref_bone"]; new = bn.replace(".", "_RENAMED.", 1)
    rig.data.bones[bn].name = new
    step("edit_ref", edit_ref_mode)
    eb = rig.data.edit_bones; b = eb[new]
    d = (b.tail - b.head) * (e["factor"] - 1.0)
    kids = b.children_recursive; old = {k.name: (k.head.copy(), k.tail.copy()) for k in kids}
    b.tail = b.tail + d
    for k in kids:
        k.head = old[k.name][0] + d; k.tail = old[k.name][1] + d
    res["renamed"] = (bn, new)
    res["press"] = rv.press_match(rig)
    record("after")
elif CASE == "scale_all":
    # a 10 % taller character: mesh and reference bones scaled together about the rig origin; weights kept by vertex index.
    # Expected (if the rig and the kept weights follow): posed mesh after == posed mesh before, scaled by 1.1 about P.
    F = 1.1
    P = rig.matrix_world.translation.copy()
    step("edit_ref", edit_ref_mode)
    refs = [b for b in rig.data.edit_bones if any(c.name == "Reference" for c in b.collections)]
    orig = {b.name: (b.head.copy(), b.tail.copy(), b.roll) for b in refs}   # read all first: connected heads move with parent tails
    for b in sorted(refs, key=lambda b: len(b.parent_recursive)):
        h, t, r = orig[b.name]
        b.head = h * F; b.tail = t * F; b.roll = r
    res["scale_check_ref_heads_max_err_mm"] = round(max((b.head - orig[b.name][0] * F).length for b in refs) * 1000, 4)
    rv.op(bpy.ops.object.mode_set, mode='OBJECT')
    for m_ in rv.bound_meshes(rig):
        mw = m_.matrix_world; mi = mw.inverted()
        for v in m_.data.vertices:
            w = mw @ v.co
            v.co = mi @ (P + (w - P) * F)
        m_.data.update()
    res["press"] = rv.press_match(rig)
    record("after")
    expect = {k: [P + (p - P) * F for p in v] for k, v in mesh_f21_before.items()}
    m = frame_mesh(21)
    res["after"]["mesh_f21_vs_scaled_expectation_mm"] = rv.mesh_diff(expect, m)
    expect1 = {}
    bpy.context.scene.frame_set(1)
    res["after"]["mesh_f1_rest_vs_scaled_mesh_mm"] = None
    res["after"]["deform_f21_vs_scaled_expectation"] = None
    bpy.context.scene.frame_set(21)
    sc = {}
    worst = [0, 0]
    for n, M in rv.deform_world(rig, [n for n in names0 if n in rig.pose.bones]).items():
        Mb = before[21][n]
        exp_t = P + (Mb.translation - P) * F
        dt = (M.translation - exp_t).length * 1000
        qa = M.to_3x3().normalized().to_quaternion(); qb = Mb.to_3x3().normalized().to_quaternion()
        dr = math.degrees(2 * math.acos(min(1, abs(qa.dot(qb)))))
        worst = [max(worst[0], dt), max(worst[1], dr)]
        sc[n] = (round(dt, 2), round(dr, 2))
    res["after"]["deform_f21_vs_scaled_expectation"] = {"max_mm": round(worst[0], 3), "max_deg": round(worst[1], 3),
                                                        "worst": sorted(sc.items(), key=lambda kv: -kv[1][0])[:6]}
else:
    raise SystemExit("unknown case " + CASE)

rv.dump(res, OUT)
print("DONE", CASE)
