"""Rebuild tests through the add-on's own operators (add-on registered from the private resources).
usage: rebuild.py ops <out>
       (Reconnect Rig is probed by reconnect_diag.py)
       rebuild.py wrap <case: same|length|rename|add> <keyed|set> <wrapper: none|full> <out>
"""
import bpy, json, math, sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv import *
from mathutils import Vector, Matrix, Quaternion, Euler

A = args(); MODE = A[0]
R = {"mode": A, "addon": enable_addon()}
CFG = json.load(open("<work>/engines/mixamo/configs/mixamo__biped_light.json"))
rig = rig_obj(); pb = rig.pose.bones
WORK = "<work>/engines/mixamo/review/work"
FR = (1, 11, 21)


def apply_cfg(vi, f):
    for c in CFG["variants"][vi]["controls"]:
        p = pb[c["bone"]]; ax = "XYZ".index(c["axis"])
        if c["channel"] == "location":
            l = p.location.copy(); l[ax] = c["amount"] * f if c["bone"] != "x" else 0; p.location = l
        else:
            e = p.rotation_euler.copy(); e[ax] = math.radians(c["amount"]) * f; p.rotation_euler = e


def key_all(keyed_switch, extra=None):
    """frames 1/11/21: both variants' controls at 0, 0.5, 1; switches keyed 0,0,1 or only set to 1"""
    activate(rig); zero(rig)  # keyed in Object Mode: the add-on's auto-snap handler acts only in Pose Mode
    for fr, f in zip(FR, (0.0, 0.5, 1.0)):
        bpy.context.scene.frame_set(fr)
        for vi in (0, 1):
            apply_cfg(vi, f)
        for n in SW:
            pb[n]["ik_fk_switch"] = (1.0 if fr == FR[-1] else 0.0) if keyed_switch else 1.0
        for vi in (0, 1):
            for c in CFG["variants"][vi]["controls"]:
                p = pb[c["bone"]]
                p.keyframe_insert("location" if c["channel"] == "location" else "rotation_euler", frame=fr, group=p.name)
        if keyed_switch:
            for n in SW:
                pb[n].keyframe_insert('["ik_fk_switch"]', frame=fr, group=n)
        if extra:
            extra(fr, f)
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig.animation_data.action


def record(names=None):
    out = {}
    for fr in FR:
        bpy.context.scene.frame_set(fr); upd()
        out[fr] = {n: (rig.matrix_world @ pb[n].matrix).copy() for n in (names or deform(rig)) if n in pb}
    return out


def rdiff(a, b, only=None, skip=()):
    t = r = 0.0; per = {}
    for fr in a:
        A_ = {n: m for n, m in a[fr].items() if (only is None or n in only) and n not in skip}
        B_ = b.get(fr, {})
        tt, rr = mdiff(A_, B_); t = max(t, tt); r = max(r, rr)
        for n, v in mdiff_bones(A_, B_).items():
            per[n] = max(per.get(n, 0), v)
    return {"mm": round(t, 4), "deg": round(r, 4), "worst": sorted(per.items(), key=lambda kv: -kv[1])[:3]}


def counts():
    return {"bones": len(rig.data.bones), "constraints": sum(len(p.constraints) for p in pb),
            "drivers": len(rig.animation_data.drivers) if rig.animation_data else 0,
            "action": rig.animation_data.action.name if rig.animation_data and rig.animation_data.action else None,
            "widget_objects": len([o for o in bpy.data.objects if o.name.startswith("cs_")]),
            "objects": len(bpy.data.objects), "mr_control_rig": "mr_control_rig" in rig.data.keys()}


def weights():
    w = {}
    for m in [o for o in bpy.data.objects if o.type == "MESH" and o.find_armature() == rig]:
        g = {x.index: x.name for x in m.vertex_groups}
        for v in m.data.vertices:
            for e in v.groups:
                w[(m.name, v.index, g[e.group])] = round(e.weight, 6)
    return w


def settings():
    """per pose bone settings a user may change and a rebuild may reset"""
    s = {}
    for p in pb:
        s[p.name] = {"rot": p.rotation_mode, "lockloc": tuple(p.lock_location), "lockrot": tuple(p.lock_rotation),
                     "locksca": tuple(p.lock_scale), "props": {k: (p[k] if isinstance(p[k], (int, float, str)) else str(p[k])) for k in p.keys()},
                     "shape": p.custom_shape.name.split(".")[0] if p.custom_shape else None,
                     "colls": sorted(c.name for c in p.bone.collections), "parent": p.parent.name if p.parent else None,
                     "cons": [(c.type, c.name, getattr(c, "subtarget", "")) for c in p.constraints]}
    return s


# ------------------------------------------------------------------ ops
if MODE == "ops":
    activate(rig)
    R["make_rig_poll_on_finished_rig"] = bpy.ops.mr.make_rig.poll()
    R["mr_operators"] = sorted(dir(bpy.ops.mr))
    R["pose_mr_operators"] = sorted(o for o in dir(bpy.ops.pose) if o.startswith("mr_"))
    R["remove_like"] = [o for o in R["mr_operators"] + R["pose_mr_operators"] if any(k in o for k in ("remove", "delete", "clear", "strip", "unrig", "revert"))]
    act = key_all(True); R["before_zero_out"] = counts()
    activate(rig)
    R["zero_out_result"] = list(bpy.ops.mr.zero_out())
    R["after_zero_out"] = counts()
    R["action_users_after_zero_out"] = act.users
    bpy.ops.object.mode_set(mode="OBJECT")
    # does the pose still switch after zero out? set switch 1 with FK controls rotated
    pb["Ctrl_UpLeg_FK_Left"].rotation_euler = (0.5, 0, 0); pb["Ctrl_Foot_IK_Left"]["ik_fk_switch"] = 0.0; rig.update_tag(); upd()
    R["leftupleg_FK_follow_influence_after_zero_out_with_switch_set_to_0"] = round(pb["mixamorig:LeftUpLeg"].constraints["FK_follow"].influence, 3)

# ------------------------------------------------------------------ wrapper
elif MODE == "wrap":
    case, sw, wrapper, out_ = A[1], A[2], A[3], A[4]
    keyed = sw == "keyed"; full = wrapper == "full"
    LV = {"none": 0, "reassign": 1, "switch": 2, "full": 3}[wrapper]   # wrapper levels
    activate(rig)
    added = None
    if case == "add":   # a user bone added to the finished rig, keyed with the rest
        bpy.ops.object.mode_set(mode="EDIT"); eb = rig.data.edit_bones
        b = eb.new("Tail01"); h = eb["mixamorig:Hips"]; b.head = h.head + Vector((0, 0.12, 0)); b.tail = b.head + Vector((0, 0.15, -0.05)); b.parent = h; b.use_deform = True
        b2 = eb.new("PropHand_L"); hand = eb["mixamorig:LeftHand"]; b2.head = hand.tail.copy(); b2.tail = b2.head + Vector((0, 0, 0.08)); b2.parent = hand; b2.use_deform = False
        bpy.ops.object.mode_set(mode="OBJECT"); added = ["Tail01", "PropHand_L"]
    if case == "rename":  # the user renamed a source bone of the finished rig (e.g. for an export target)
        rig.data.bones["mixamorig:LeftUpLeg"].name = "thigh_L"
        R["rename_in_finished_rig"] = {"constraints_on_renamed": [c.name for c in pb["thigh_L"].constraints],
                                       "vertex_group_renamed": any("thigh_L" in [g.name for g in m.vertex_groups] for m in bpy.data.objects if m.type == "MESH")}
    # user changed a rotation mode on one control and keyed it in that mode
    pb["Ctrl_Spine1"].rotation_mode = "QUATERNION"

    def extra(fr, f):
        pb["Ctrl_Spine1"].rotation_quaternion = Quaternion((1, 0, 0), math.radians(20 * f))
        pb["Ctrl_Spine1"].keyframe_insert("rotation_quaternion", frame=fr, group="Ctrl_Spine1")
        if added:
            pb["Tail01"].rotation_mode = "XYZ"; pb["Tail01"].rotation_euler = (math.radians(30 * f), 0, 0)
            pb["Tail01"].keyframe_insert("rotation_euler", frame=fr, group="Tail01")
    act = key_all(keyed, extra)
    DEF0 = deform(rig)
    before = record(DEF0 + (added or []))
    S0 = settings(); W0 = weights(); C0 = counts()
    t0 = time.perf_counter()
    # ---- capture (wrapper)
    engine_bones = {b.name for b in rig.data.bones if any(c.name in ("CTRL", "MCH") for c in b.collections)}
    cap = {"action": rig.animation_data.action, "slot": getattr(rig.animation_data, "action_slot", None),
           "props": {n: dict(S0[n]["props"]) for n in engine_bones}, "rot": {n: S0[n]["rot"] for n in engine_bones}}
    # ---- strip the control layer (the add-on has no operator for it): engine bones, their constraints/drivers, flag, widgets
    activate(rig)
    ad = rig.animation_data
    for fc in list(ad.drivers):
        ad.drivers.remove(fc)
    for p in pb:
        for c in list(p.constraints):
            if getattr(c, "subtarget", "") in engine_bones or getattr(c, "pole_subtarget", "") in engine_bones or p.name in engine_bones:
                p.constraints.remove(c)
    shapes = {p.custom_shape for p in pb if p.name in engine_bones and p.custom_shape}
    bpy.ops.object.mode_set(mode="EDIT")
    for b in list(rig.data.edit_bones):
        if b.name in engine_bones:
            rig.data.edit_bones.remove(b)
    bpy.ops.object.mode_set(mode="OBJECT")
    for k in ("mr_control_rig",):
        if k in rig.data.keys():
            del rig.data[k]
    for c in list(rig.data.collections):
        if c.name in ("CTRL", "MCH"):
            rig.data.collections.remove(c)
    for o in shapes:
        if o and o.name in bpy.data.objects:
            bpy.data.objects.remove(o)
    g = bpy.data.objects.get("cs_grp")
    if g and not g.children:
        bpy.data.objects.remove(g)
    zero(rig); upd()
    R["stripped"] = counts()
    # ---- the edit the user wants the rebuild for
    rename_map = {}
    if case == "length":
        activate(rig); bpy.ops.object.mode_set(mode="EDIT"); eb = rig.data.edit_bones; b = eb["mixamorig:LeftUpLeg"]
        d = (b.tail - b.head) * 0.1
        kids = [c for c in eb if c.parent and (c.parent == b or b in c.parent_recursive)]
        old = [(c, c.head.copy(), c.tail.copy()) for c in kids]
        b.tail = b.tail + d
        for c, hh, tt in old:
            c.head = hh + d; c.tail = tt + d
        bpy.ops.object.mode_set(mode="OBJECT"); R["length_edit_mm"] = round(d.length * 1000, 2)
    if case == "rename" and LV >= 1:
        rename_map = {"thigh_L": "mixamorig:LeftUpLeg"}
        for a_, b_ in rename_map.items():
            rig.data.bones[a_].name = b_
    # ---- press the add-on's button
    activate(rig)
    R["poll_before_press"] = bpy.ops.mr.make_rig.poll()
    t1 = time.perf_counter()
    try:
        R["press"] = list(bpy.ops.mr.make_rig(bake_anim=False, ik_arms=True, ik_legs=True))
    except Exception as e:
        R["press"] = "EXCEPTION: " + str(e)[:400]
    t2 = time.perf_counter(); R["press_ms"] = round((t2 - t1) * 1000, 1)
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    R["right_after_press"] = counts()
    R["action_users_after_press"] = cap["action"].users
    R["switch_after_press"] = {n: (pb[n]["ik_fk_switch"] if n in pb and "ik_fk_switch" in pb[n].keys() else None) for n in SW}
    # ---- restore (wrapper)
    if LV >= 1:
        for b_, a_ in [(v, k) for k, v in rename_map.items()]:
            rig.data.bones[b_].name = a_
        assign(rig, cap["action"])
    if LV >= 2:
        for n, props in cap["props"].items():
            if n in pb:
                for k, v in props.items():
                    if isinstance(v, (int, float)):
                        pb[n][k] = v
    if LV >= 3:
        for n, m in cap["rot"].items():
            if n in pb:
                pb[n].rotation_mode = m
    t3 = time.perf_counter(); R["wrapper_total_ms"] = round((t3 - t0) * 1000, 1)
    R["after"] = counts()
    S1 = settings()
    diffs = {}
    for n in S0:
        if n not in S1:
            diffs.setdefault("missing_bones", []).append(n); continue
        for k in S0[n]:
            if S0[n][k] != S1[n][k]:
                diffs.setdefault(k, []).append((n, S0[n][k], S1[n][k]) if k in ("rot", "props", "parent") else n)
    R["settings_differences_after"] = {k: (v if len(v) < 12 else v[:12] + [f"... {len(v)} total"]) for k, v in diffs.items()}
    R["new_bones"] = sorted(set(S1) - set(S0))
    W1 = weights(); R["weight_entries_changed"] = sum(1 for k in set(W0) | set(W1) if W0.get(k) != W1.get(k))
    after = record(DEF0 + (added or []))
    if case == "length":
        leg = {n for n in DEF0 if "Left" in n and any(k in n for k in ("UpLeg", "Leg", "Foot", "Toe"))}
        R["deform_error_outside_left_leg"] = rdiff(before, after, skip=leg)
        R["deform_error_left_leg"] = rdiff(before, after, only=leg)
        R["left_leg_rotation_error_only"] = {fr: mdiff({n: before[fr][n] for n in leg}, {n: after[fr][n] for n in leg})[1] for fr in FR}
    else:
        R["deform_error"] = rdiff(before, after)
        if added:
            R["added_bone_error"] = rdiff(before, after, only=set(added))
    # ---- save and reload
    p = os.path.join(WORK, f"wrap_{case}_{sw}_{wrapper}.blend")
    bpy.ops.wm.save_as_mainfile(filepath=p, copy=True)
    bpy.ops.wm.open_mainfile(filepath=p)
    rig = rig_obj(); pb = rig.pose.bones
    R["reloaded"] = {"action": rig.animation_data.action.name if rig.animation_data and rig.animation_data.action else None,
                     "actions_in_file": [a.name for a in bpy.data.actions]}
    after2 = record(DEF0 + (added or []))
    R["deform_error_after_reload_vs_before_rebuild"] = rdiff(before, after2) if case != "length" else rdiff(before, after2, skip={n for n in DEF0 if "Left" in n and any(k in n for k in ("UpLeg", "Leg", "Foot", "Toe"))})
    os.remove(p)
    A[-1] = out_

dump(R, A[-1])
print("REBUILD", json.dumps(R, default=str)[:3000])
