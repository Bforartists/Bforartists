# SPDX-License-Identifier: GPL-2.0-or-later
"""Review H2: Adjust Part / Adjust Rig on a five-part light biped (spine, two arms, two legs dropped as in round 4). -- <mode>
  pose      a pose on the IK hand control at Apply time (and, for comparison, the same Apply at rest): pole angle and rest error of the IK chain after Apply
  intact    constraints and drivers of every bone, before and after an Apply that moves the elbow (Adjust Part); bone names, ids, parents
  sockets   move the spine's hip and neck sockets: links, which parts rebuild, whether the legs follow
  freeedit  move bones freely in Edit Mode, then Adjust Rig moving only a knee, then Adjust Part on the arm moving the hand tip: what happens to the free edit
  reopen    save, reopen with the add-on, Adjust Rig works; the file is kept in review/tmp for the plain-Blender check (h2b_plain.py)"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
mode = args()[0]
bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, "mesh__biped_light.blend"))
register_all()
body = bpy.data.objects["BIPED Light"]
RR = json.load(open(os.path.join(W, "results", "ref_rigify_biped_light.json")))
REF = json.load(open(os.path.join(BLEND, "ref_light.json")))
sh_L = body.matrix_world @ Vector(REF["L"]["shoulder"])
OFF = Vector(RR["DEF-upper_arm.L"]["head"]) - sh_L
g_ = lambda n, k="head": Vector(RR[n][k]) - OFF
pel, neck = g_("DEF-spine"), g_("DEF-spine.004")
view = View((0, 1, 0), focus=body.matrix_world @ Vector((0, 0, 0.9)))
D = {n: defn(n) for n in ("Part Spine", "Part Arm", "Part Leg")}
res = dict(mode=mode)
ctx = bpy.context


def drop_at(part, variant, point):
    st = state_at(D[part], variant, point, view)
    assert st["kind"] == "ok", (variant, st.get("reason"))
    return drop.build_from_state(ctx, st, D[part]), st


drop_at("Part Spine", "spine", pel * 0.35 + neck * 0.65)
rig = bpy.data.objects[body.name + " Rig"]
socks = {s["bone"]: s for s in drop.find_sockets(ctx.scene, "limb_root,leg_root,head_root")}
res["sockets_found"] = sorted(socks)
for side in "LR":
    drop_at("Part Arm", "arm", socks["SOCK-shoulder." + side]["pos"])
for side in "LR":
    drop_at("Part Leg", "leg", socks["SOCK-hip." + side]["pos"])
res["parts"] = sorted(c.name for c in rig.data.collections_all if "bfa_rigging_anchors" in c)
ctx.view_layer.update()


def bone_table():
    return {b.name: dict(head=tuple(round(c, 6) for c in b.head_local), tail=tuple(round(c, 6) for c in b.tail_local), roll=None, id=b.get("bfa_rig_id"),
                         parent=b.parent.name if b.parent else None, connect=b.use_connect, deform=b.use_deform) for b in rig.data.bones}


def con_table():
    out = {}
    for pb in rig.pose.bones:
        cs = []
        for c in pb.constraints:
            d = dict(name=c.name, type=c.type, influence=round(c.influence, 6), mute=c.mute)
            for k in ("target", "pole_target"):
                if hasattr(c, k):
                    d[k] = getattr(getattr(c, k), "name", None)
            for k in ("subtarget", "pole_subtarget", "chain_count", "use_tail", "use_stretch", "head_tail", "mix_mode", "owner_space", "target_space"):
                if hasattr(c, k):
                    d[k] = getattr(c, k)
            if hasattr(c, "pole_angle"):
                d["pole_angle_deg"] = round(math.degrees(c.pole_angle), 3)
            cs.append(d)
        out[pb.name] = cs
    return out


def drv_table():
    out = []
    ad = rig.animation_data
    for fc in (ad.drivers if ad else []):
        dr = fc.driver
        out.append(dict(path=fc.data_path, index=fc.array_index, type=dr.type, expr=dr.expression, valid=dr.is_valid,
                        vars=[(v.name, v.type, [(t.id.name if t.id else None, t.data_path, t.bone_target, t.transform_type) for t in v.targets]) for v in dr.variables]))
    for fc in (rig.data.animation_data.drivers if rig.data.animation_data else []):
        out.append(dict(path="data:" + fc.data_path, expr=fc.driver.expression, valid=fc.driver.is_valid))
    return sorted(out, key=lambda d: (d["path"], d.get("index", 0)))


def ik_rest_error(suffix=".L", part="arm"):
    """with every pose bone at rest: distance (mm) of the IK chain's elbow/wrist (or knee/ankle) heads to the stored anchors of the part"""
    coll = rig.data.collections_all[("Arm" if part == "arm" else "Leg") + suffix]
    anc = {k: rig.matrix_world @ Vector(v) for k, v in json.loads(coll["bfa_rigging_anchors"]).items()}
    saved = {pb.name: (pb.location.copy(), pb.rotation_quaternion.copy(), pb.rotation_euler.copy(), pb.scale.copy()) for pb in rig.pose.bones}
    act = rig.animation_data.action if rig.animation_data else None
    if act is not None:
        rig.animation_data.action_influence = 0.0
    for pb in rig.pose.bones:
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
    ctx.view_layer.update()
    pb = rig.pose.bones
    if part == "arm":
        e = (rig.matrix_world @ pb["ik_forearm" + suffix].head - anc["elbow"]).length
        w = (rig.matrix_world @ pb["ik_hand_m" + suffix].head - anc["wrist"]).length
    else:
        names = [b.name for b in rig.data.bones if b.name.startswith("ik_shin") and b.name.endswith(suffix)]
        e = (rig.matrix_world @ pb[names[0]].head - anc["knee"]).length if names else -1
        w = -1
    for n, (l, q, eu, s) in saved.items():
        pb[n].location, pb[n].rotation_quaternion, pb[n].rotation_euler, pb[n].scale = l, q, eu, s
    if act is not None:
        rig.animation_data.action_influence = 1.0
    ctx.view_layer.update()
    return dict(elbow_mm=round(e * 1000, 2), wrist_mm=round(w * 1000, 2))


def pole_of(name="ik_forearm.L"):
    return round(math.degrees(rig.pose.bones[name].constraints["IK"].pole_angle), 3)


def part_index(label):
    return next(i for i, p in enumerate(A.ADJ["parts"]) if p["label"] == label)


wm = ctx.window_manager
if mode == "pose":
    res["pole_before"] = pole_of(); res["rest_error_before"] = ik_rest_error()
    for with_pose in (False, "hand", "pole"):
        # undo by reloading: each variant starts from the same built rig (saved once)
        tmpf = os.path.join(R, "tmp", "h2_pose_base.blend")
        if not with_pose:
            bpy.ops.wm.save_as_mainfile(filepath=tmpf, copy=True)
        else:
            bpy.ops.wm.open_mainfile(filepath=tmpf)
            rig = bpy.data.objects["BIPED Light Rig"]
            ctx.view_layer.objects.active = rig
            bpy.ops.object.mode_set(mode='POSE')
            if with_pose == "hand":
                ik = rig.pose.bones["ik_hand.L"]
                ik.location = Vector(ik.location) + Vector((0.0, 0.10, 0.12))           # the IK hand moved: the elbow bends (a pose on)
            else:
                pl = rig.pose.bones["ik_arm_pole.L"]
                pl.location = Vector(pl.location) + Vector((0.25, 0.0, 0.0))            # the pole control moved: the bend plane turns (a pose on)
            ctx.view_layer.update()
        ctx.view_layer.objects.active = rig
        rig.data.bones.active = rig.data.bones["fk_forearm.L"]
        res.setdefault("runs", {})
        mode_before = rig.mode
        A.begin_rig(ctx, rig, "Arm.L")
        pi = part_index("Arm.L")
        p = A.ADJ["parts"][pi]
        A.move_anchor(pi, "elbow", p["pos"]["elbow"] + Vector((0.0, 0.02, 0.0)))   # elbow 2 cm back
        wm.bfa_rig_adj_skin = False; wm.bfa_rig_adj_parent = False
        txt = A.apply_session(ctx); A.end_session(ctx)
        r_ = dict(mode_before=mode_before, mode_after=rig.mode, text=txt, pole=pole_of(), rest_error=ik_rest_error())
        res["runs"][with_pose or "rest"] = r_
        print("RUN", with_pose or "rest", r_)
    os.remove(os.path.join(R, "tmp", "h2_pose_base.blend"))
elif mode == "intact":
    # a driver on the rig made by the artist, and a constraint added by the artist, must survive too
    pbh = rig.pose.bones["fk_hand.L"]
    c = pbh.constraints.new('LIMIT_ROTATION'); c.name = "artist limit"; c.use_limit_x = True; c.max_x = 0.5
    fc = rig.pose.bones["fk_forearm.R"].driver_add("rotation_euler", 0); fc.driver.expression = "0.1"
    b0, c0, d0 = bone_table(), con_table(), drv_table()
    ctx.view_layer.objects.active = rig
    rig.data.bones.active = rig.data.bones["fk_forearm.L"]
    A.begin_rig(ctx, rig, "Arm.L")
    pi = part_index("Arm.L"); p = A.ADJ["parts"][pi]
    A.move_anchor(pi, "elbow", p["pos"]["elbow"] + Vector((0.0, 0.02, 0.01)))
    wm.bfa_rig_adj_skin = False; wm.bfa_rig_adj_parent = False
    res["text"] = A.apply_session(ctx); A.end_session(ctx)
    b1, c1, d1 = bone_table(), con_table(), drv_table()
    res["same_names"] = sorted(b0) == sorted(b1)
    res["ids_same"] = all(b0[n]["id"] == b1[n]["id"] for n in b0)
    res["parents_same"] = all(b0[n]["parent"] == b1[n]["parent"] and b0[n]["connect"] == b1[n]["connect"] and b0[n]["deform"] == b1[n]["deform"] for n in b0)
    res["moved_bones"] = sorted(n for n in b0 if (b0[n]["head"], b0[n]["tail"]) != (b1[n]["head"], b1[n]["tail"]))
    cd = {}
    for n in c0:
        if c0[n] != c1.get(n):
            cd[n] = [(a, b) for a, b in zip(c0[n], c1.get(n, [])) if a != b]
    res["constraints_changed"] = cd
    res["constraint_count"] = (sum(len(v) for v in c0.values()), sum(len(v) for v in c1.values()))
    res["drivers_same"] = d0 == d1
    res["drivers"] = (len(d0), len(d1), sum(1 for d in d1 if d.get("valid") is False))
elif mode == "sockets":
    ctx.view_layer.objects.active = rig
    A.begin_rig(ctx, rig)
    res["anchors"] = {p["label"]: p["joint_names"] + p["sock_names"] for p in A.ADJ["parts"]}
    res["links"] = [((A.ADJ["parts"][a[0]]["label"], a[1]), (A.ADJ["parts"][b[0]]["label"], b[1])) for a, b in A.ADJ["links"]]
    pi = part_index("Spine"); p = A.ADJ["parts"][pi]
    hip = [n for n in p["sock_names"] if "hip" in n and n.endswith("L")]
    nk = [n for n in p["sock_names"] if "neck" in n or "head" in n]
    res["moved_sockets"] = hip + nk
    b0 = bone_table()
    legL0 = {n: b0[n]["head"] for n in b0 if n.endswith(".L") and ("thigh" in n or "shin" in n)}
    for n in hip:
        A.move_anchor(pi, n, p["pos"][n] + Vector((0.03, 0.0, 0.04)))
    for n in nk:
        A.move_anchor(pi, n, p["pos"][n] + Vector((0.0, 0.0, 0.05)))
    res["changed_parts"] = [q["label"] for q in A.ADJ["parts"] if A.moved_anchors(q)]
    wm.bfa_rig_adj_skin = False; wm.bfa_rig_adj_parent = False
    res["text"] = A.apply_session(ctx); A.end_session(ctx)
    b1 = bone_table()
    res["moved_bones"] = sorted(n for n in b0 if (b0[n]["head"], b0[n]["tail"]) != (b1[n]["head"], b1[n]["tail"]))
    # the leg root after: still at the hip socket?
    sk = [b for b in rig.data.bones if b.name.startswith("SOCK-hip.L")]
    thigh = [b for b in rig.data.bones if b.name.startswith("DEF-thigh.L")]
    if sk and thigh:
        res["gap_hip_socket_to_thigh_mm"] = dict(before=round((Vector(b0[sk[0].name]["head"]) - Vector(b0[thigh[0].name]["head"])).length * 1000, 1),
                                                 after=round((sk[0].head_local - thigh[0].head_local).length * 1000, 1))
    res["leg_L_bones_moved"] = sorted(n for n in legL0 if b1[n]["head"] != legL0[n])
elif mode == "freeedit":
    ctx.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    eb = rig.data.edit_bones
    moved_free = ["DEF-forearm.L", "fk_forearm.L", "ik_forearm.L"]
    f0 = {n: eb[n].head.copy() for n in moved_free}
    for n in moved_free:                     # the artist drags the elbow 4 cm back in Edit Mode (head of the forearm bones; the upper arm's tail is connected)
        eb[n].head = eb[n].head + Vector((0, 0.04, 0))
    bpy.ops.object.mode_set(mode='OBJECT')
    free = {n: rig.data.bones[n].head_local.copy() for n in moved_free}
    res["free_edit_mm"] = {n: round((free[n] - f0[n]).length * 1000, 1) for n in moved_free}
    # Adjust Rig, move only the left knee
    A.begin_rig(ctx, rig)
    pa = A.ADJ["parts"][part_index("Arm.L")]
    res["arm_elbow_handle_vs_bone_mm"] = round((pa["pos"]["elbow"] - rig.matrix_world @ rig.data.bones["DEF-forearm.L"].head_local).length * 1000, 1)
    pl = part_index("Leg.L"); q = A.ADJ["parts"][pl]
    A.move_anchor(pl, "knee", q["pos"]["knee"] + Vector((0, -0.02, 0)))
    wm.bfa_rig_adj_skin = False; wm.bfa_rig_adj_parent = False
    res["text_knee"] = A.apply_session(ctx); A.end_session(ctx)
    res["free_edit_after_knee_apply_mm"] = {n: round((rig.data.bones[n].head_local - free[n]).length * 1000, 1) for n in moved_free}
    # Adjust Part on the arm: move only the hand tip by 1 cm
    rig.data.bones.active = rig.data.bones["fk_hand.L"]
    A.begin_rig(ctx, rig, "Arm.L")
    pa = part_index("Arm.L"); q = A.ADJ["parts"][pa]
    A.move_anchor(pa, "hand_tip", q["pos"]["hand_tip"] + Vector((0.01, 0, 0)))
    res["text_hand"] = A.apply_session(ctx); A.end_session(ctx)
    res["free_edit_after_arm_apply_mm"] = {n: round((rig.data.bones[n].head_local - free[n]).length * 1000, 1) for n in moved_free}
    res["elbow_back_at_stored_anchor_mm"] = round((rig.matrix_world @ rig.data.bones["DEF-forearm.L"].head_local - (free["DEF-forearm.L"] - Vector((0, 0.04, 0)))).length * 1000, 1)
    res["any_warning"] = "no warning in the code path: apply_session reports only the moved bone counts"
elif mode == "reopen":
    # a keyed pose and a posed mesh check before saving
    ctx.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones["fk_forearm.L"]; pb.rotation_mode = 'XYZ'
    rig.pose.bones["ik_hand.L"]["ik"] = 0.0
    pb.rotation_euler = (0.3, 0, 0); pb.keyframe_insert("rotation_euler", frame=1)
    pb.rotation_euler = (0.9, 0, 0); pb.keyframe_insert("rotation_euler", frame=20)
    bpy.ops.object.mode_set(mode='OBJECT')
    f = os.path.join(R, "tmp", "h2_reopen.blend")
    bpy.ops.wm.save_as_mainfile(filepath=f, copy=True)
    bpy.ops.wm.open_mainfile(filepath=f)
    rig = bpy.data.objects["BIPED Light Rig"]
    ctx.view_layer.objects.active = rig
    res["kit_tag"] = rig.data.get("bfa_rigging_kit")
    A.begin_rig(ctx, rig)
    res["parts_after_reopen"] = [p["label"] for p in A.ADJ["parts"]]
    pi = part_index("Arm.R"); p = A.ADJ["parts"][pi]
    A.move_anchor(pi, "elbow", p["pos"]["elbow"] + Vector((0, 0.02, 0)))
    wm.bfa_rig_adj_skin = False; wm.bfa_rig_adj_parent = False
    res["text"] = A.apply_session(ctx); A.end_session(ctx)
    res["saved_file_for_plain_blender"] = "tmp/h2_reopen.blend"
elif mode == "steal2":
    # two parts of one rig each carry a rigid prop (bone parented, as the parenting option does); Arm.L was built with "parent" on. The artist re-assigned a third prop to a
    # bone of their choice (the left hand prop B hangs from the left FOREARM). Adjust Rig, move Arm.L's elbow, Apply with "Parent to bones" as the session sets it.
    import bmesh
    def cube(name, at):
        me = bpy.data.meshes.new(name); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=0.06); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(name, me); ctx.scene.collection.objects.link(o); o.matrix_world = Matrix.Translation(at); ctx.view_layer.update(); return o
    hl = rig.matrix_world @ rig.data.bones["DEF-hand.L"].head_local; hr = rig.matrix_world @ rig.data.bones["DEF-hand.R"].head_local
    pa = cube("Prop hand L", hl + Vector((0, -0.08, 0))); pb_ = cube("Prop hand R", hr + Vector((0, -0.08, 0))); pc = cube("Prop B on L forearm by choice", hl + Vector((0.02, -0.12, 0)))
    attach.parent_to_bone(pa, rig, "DEF-hand.L"); attach.parent_to_bone(pb_, rig, "DEF-hand.R"); attach.parent_to_bone(pc, rig, "DEF-forearm.L")
    rig.data.collections_all["Arm.L"]["bfa_rigging_parent"] = 1
    ctx.view_layer.update()
    w0 = {o.name: o.matrix_world.copy() for o in (pa, pb_, pc)}
    res["before"] = {o.name: o.parent_bone for o in (pa, pb_, pc)}
    ctx.view_layer.objects.active = rig
    A.begin_rig(ctx, rig)
    res["session_parent_default"] = wm.bfa_rig_adj_parent
    res["session_skin_default"] = wm.bfa_rig_adj_skin
    pi = part_index("Arm.L"); p = A.ADJ["parts"][pi]
    A.move_anchor(pi, "elbow", p["pos"]["elbow"] + Vector((0.0, 0.02, 0.0)))
    res["text"] = A.apply_session(ctx); A.end_session(ctx)
    ctx.view_layer.update()
    res["after"] = {o.name: o.parent_bone for o in (pa, pb_, pc)}
    res["world_moved_mm"] = {o.name: round((o.matrix_world.translation - w0[o.name].translation).length * 1000, 2) for o in (pa, pb_, pc)}
print("RESULT", json.dumps(res, default=str)[:4000])
write("h2_" + mode, res)
