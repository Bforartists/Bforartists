# SPDX-License-Identifier: GPL-2.0-or-later
"""Review H3: the robot arm (and the alien and skeleton arms for the guess references). -- <mode>
  guessref  guessed joints against the visible joint geometry: the seam where neighbouring pieces meet (shoulder: shoulder disc / upper arm; elbow: upper arm / elbow
            hinge; wrist: forearm rotator / wrist), and the centre of the hinge piece; alien and skeleton guesses against hand-picked seams (see notes)
  drops     drops on a finger, the upper arm, the shoulder disc; and with only the hand pieces selected: what is the target, what gets parented
  renamed   every node of the tree renamed to Empty.NNN / Mesh.NNN: the proportion fallback against the named guess
  leftout   one piece left out (the Wrist piece, under a sub-tree whose top is parented): does it stay where it was when the forearm is posed
  animated  the Rotator empty carries keyframes: does its piece jump after Build with parenting
  scaled    the root scaled 2x and turned 30 degrees about Z: guess, build, parenting keeps every piece in place, posed pieces rigid
  twice     Build, then a second drop on the same robot and Build again: what the second build takes; then Remove Last twice
  steal     two parts with pieces on one rig: Apply after moving one part's handle re-parents the other part's pieces?"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
from mathutils import kdtree
mode = args()[0]
bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, "Arms-v2.blend"))
register_all()
guess.NAMELESS_FALLBACK = os.environ.get("NAMELESS", "shape")
d = defn()
ctx = bpy.context
res = dict(mode=mode)
col = bpy.data.collections["NoRig-Arm-RobotParts"]
pieces = [o for o in col.objects if o.type == 'MESH']
for o in ctx.view_layer.objects:
    o.select_set(False)
view = View((0, 1, 0), focus=Vector((-4.9, -1.2, 0.2)))


def wpts(o, stride=1):
    me = o.data
    n = len(me.vertices); c = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", c)
    M = np.array(o.matrix_world)
    return c.reshape(n, 3)[::stride].astype(np.float64) @ M[:3, :3].T + M[:3, 3]


def seam(a_objs, b_objs, frac=0.03):
    """the middle of where two groups of pieces come closest: the nearest `frac` of each side's vertices to the other side, averaged"""
    A_ = np.concatenate([wpts(o) for o in a_objs]); B_ = np.concatenate([wpts(o) for o in b_objs])
    def near(P, Q):
        kd = kdtree.KDTree(len(Q))
        for i, q in enumerate(Q):
            kd.insert(q, i)
        kd.balance()
        dd = np.array([kd.find(p)[2] for p in P])
        k = max(5, int(frac * len(P)))
        idx = np.argsort(dd)[:k]
        return P[idx].mean(axis=0), float(dd[idx].max())
    ca, da = near(A_, B_); cb, db = near(B_, A_)
    return Vector((ca + cb) / 2), max(da, db)


def joints_of(st):
    return {n: Vector(p) for n, p, _s in st["tube"]["joints"]}


def piece(n):
    return bpy.data.objects[n]


def build_with(st, parent=True, skin=False, leave_out=()):
    A.begin_drop(ctx, st, d)
    for n in leave_out:
        A.ADJ["objs"][n] = False
    ctx.window_manager.bfa_rig_adj_parent = parent
    ctx.window_manager.bfa_rig_adj_skin = skin
    txt = A.apply_session(ctx)
    rep = A.ADJ.get("last_report")
    A.end_session(ctx)
    return txt, rep


def pose_check(rig, rot, names):
    """pose the FK controls (IK switch to FK); -> {piece: moved mm}"""
    ctx.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
    suf = [n for n in pb.keys() if n.startswith("fk_forearm")][0].replace("fk_forearm", "")
    pb["ik_hand" + suf]["ik"] = 0.0
    ctx.view_layer.update()
    w0 = {n: piece(n).matrix_world.copy() for n in names}
    for k, e in rot.items():
        pb[k + suf].rotation_mode = 'XYZ'; pb[k + suf].rotation_euler = e
    ctx.view_layer.update()
    out = {n: round((piece(n).matrix_world.translation - w0[n].translation).length * 1000, 1) for n in names}
    for k in rot:
        pb[k + suf].rotation_euler = (0, 0, 0)
    ctx.view_layer.update()
    bpy.ops.object.mode_set(mode='OBJECT')
    return out


if mode == "guessref":
    st = state_at(d, "arm", bbox_centre(piece("Arm_Prosthetic_Mat_0")), view)
    J = joints_of(st)
    ref = {}
    ref["shoulder_seam"], gs = seam([piece("Shoulder_Joint_Prosthetic_Mat_0")], [piece("Arm_Prosthetic_Mat_0")])
    ref["elbow_seam"], ge = seam([piece("Arm_Prosthetic_Mat_0")], [piece("Elbow_Joint_Prosthetic_Mat_0"), piece("Rotator_Prosthetic_Mat_0")])
    ref["wrist_seam"], gw = seam([piece("Rotator_Prosthetic_Mat_0")], [piece("Wrist_Prosthetic_Mat_0"), piece("Wrist_Bracers_Prosthetic_Mat_0")])
    ref["elbow_hinge_centre"] = bbox_centre(piece("Elbow_Joint_Prosthetic_Mat_0"))
    ref["hand_wrist_seam"], ghw = seam([piece("Wrist_Prosthetic_Mat_0"), piece("Wrist_Bracers_Prosthetic_Mat_0")], [piece("Hand_Prosthetic_Mat_0"), piece("Plate_Prosthetic_Mat_0")])
    ref["wrist_piece_centre"] = bbox_centre(piece("Wrist_Prosthetic_Mat_0"))
    ref["shoulder_disc_centre"] = bbox_centre(piece("Shoulder_Joint_Prosthetic_Mat_0"))
    L = sum(((J[a] - J[b]).length for a, b in (("shoulder", "elbow"), ("elbow", "wrist"))))
    res["robot"] = dict(guess=st["guess"]["kind"], text=st["guess"]["text"], joints={k: [round(x, 3) for x in v] for k, v in J.items()}, arm_length_m=round(L, 3),
                        seam_gaps_mm=[round(gs * 1000, 1), round(ge * 1000, 1), round(gw * 1000, 1)],
                        dist_mm=dict(shoulder_to_seam=round((J["shoulder"] - ref["shoulder_seam"]).length * 1000), shoulder_to_disc_centre=round((J["shoulder"] - ref["shoulder_disc_centre"]).length * 1000),
                                     elbow_to_seam=round((J["elbow"] - ref["elbow_seam"]).length * 1000), elbow_to_hinge_centre=round((J["elbow"] - ref["elbow_hinge_centre"]).length * 1000),
                                     wrist_to_seam=round((J["wrist"] - ref["wrist_seam"]).length * 1000), wrist_to_hand_seam=round((J["wrist"] - ref["hand_wrist_seam"]).length * 1000),
                                     segment_lengths_mm=[round((J["elbow"] - J["shoulder"]).length * 1000), round((J["wrist"] - J["elbow"]).length * 1000), round((J["hand_tip"] - J["wrist"]).length * 1000)],
                                     segments_if_wrist_at_hand_seam_mm=[round((ref["hand_wrist_seam"] - J["elbow"]).length * 1000), round((J["hand_tip"] - ref["hand_wrist_seam"]).length * 1000)], wrist_to_wrist_piece_centre=round((J["wrist"] - ref["wrist_piece_centre"]).length * 1000)),
                        refs={k: [round(x, 3) for x in v] for k, v in ref.items()})
    # alien: the two meshes; the guess the drop makes (on the upper mesh, its middle)
    al = piece("Volume173_Volume172_0"); al2 = piece("Volume173_Volume81_copy000_0")
    P = wpts(al, 3)
    st = state_at(d, "arm", Vector(P[np.argmin(np.abs(P[:, 2] - np.median(P[:, 2])))]), View((0, 1, 0), focus=bbox_centre(al)))
    JA = joints_of(st) if st["kind"] == "ok" else {}
    # the alien elbow and wrist by geometry: the seam between the two meshes (the second mesh is the forearm/hand) and the far end of the second mesh
    sa, ga = seam([al], [al2])
    P2 = wpts(al2, 3)
    far = Vector(P2[np.argmax(np.linalg.norm(P2 - np.array(sa), axis=1))])
    res["alien"] = dict(state=st["kind"], guess=(st.get("guess") or {}).get("kind"), text=(st.get("guess") or {}).get("text"), joints={k: [round(x, 3) for x in v] for k, v in JA.items()},
                        seam_between_meshes=[round(x, 3) for x in sa], seam_gap_mm=round(ga * 1000, 1), far_end_of_second_mesh=[round(x, 3) for x in far],
                        elbow_to_wrist_mm=round((JA["elbow"] - JA["wrist"]).length * 1000) if JA else None,
                        shoulder_elbow_mm=round((JA["shoulder"] - JA["elbow"]).length * 1000) if JA else None,
                        nearest_joint_to_seam=min(((k, round((v - sa).length * 1000)) for k, v in JA.items()), key=lambda x: x[1]) if JA else None,
                        bbox_upper=[round(x, 3) for x in bbox_centre(al)], bbox_lower=[round(x, 3) for x in bbox_centre(al2)])
    sk = piece("Object_4")
    st = state_at(d, "arm", bbox_centre(sk), View((0, 1, 0), focus=bbox_centre(sk)))
    res["skeleton"] = dict(state=st["kind"], guess=(st.get("guess") or {}).get("kind"), joints={k: [round(x, 3) for x in v] for k, v in joints_of(st).items()} if st["kind"] == "ok" else None)
elif mode == "drops":
    out = {}
    for label, pn, sel in (("finger tip", "Finger_Tip_Prosthetic_Mat_0", ()), ("upper arm", "Arm_Prosthetic_Mat_0", ()), ("shoulder disc", "Shoulder_Joint_Prosthetic_Mat_0", ()),
                           ("hand plate", "Plate_Prosthetic_Mat_0", ()),
                           ("upper arm, only the hand pieces selected", "Arm_Prosthetic_Mat_0", ("Hand_Prosthetic_Mat_0", "Plate_Prosthetic_Mat_0")),
                           ("hand, only the hand pieces selected", "Hand_Prosthetic_Mat_0", ("Hand_Prosthetic_Mat_0", "Plate_Prosthetic_Mat_0"))):
        for o in ctx.view_layer.objects:
            o.select_set(o.name in sel)
        allowed = drop_allowed = None
        try:
            allowed = drop.BFA_RIG_OT_drop_part.allowed_from(ctx) if hasattr(drop.BFA_RIG_OT_drop_part, "allowed_from") else None
        except Exception:
            allowed = None
        if sel and allowed is None:
            allowed = set(sel)                      # the drop's selection filter: only selected meshes are targets
        p = bbox_centre(piece(pn))
        st = state_at(d, "arm", p, view, allowed=allowed)
        J = joints_of(st) if st["kind"] == "ok" else {}
        out[label] = dict(kind=st["kind"], reason=st.get("reason"), guess=(st.get("guess") or {}).get("kind"), text=(st.get("guess") or {}).get("text"), needs_adjust=st.get("needs_adjust"),
                          targets=len(st.get("targets") or []), targets_outside_selection=len([n for n in (st.get("targets") or []) if sel and n not in sel]),
                          joints={k: [round(x, 3) for x in v] for k, v in J.items()})
        drop._guess_memo.clear()
    res["drops"] = out
elif mode == "renamed":
    st0 = state_at(d, "arm", bbox_centre(piece("Arm_Prosthetic_Mat_0")), view)
    J0 = joints_of(st0)
    drop._guess_memo.clear()
    root = piece("Cybernetic_Arm")
    k = 0
    for o in [root] + list(root.children_recursive):
        k += 1
        o.name = ("Empty.%03d" if o.type == 'EMPTY' else "Mesh.%03d") % k
    target = [o for o in pieces if o.data.vertices and len(o.data.vertices) == 5181][0]          # the upper arm piece
    st = state_at(d, "arm", bbox_centre(target), view)
    J = joints_of(st) if st["kind"] == "ok" else {}
    res["named"] = {k_: [round(x, 3) for x in v] for k_, v in J0.items()}
    res["renamed"] = dict(kind=st["kind"], guess=(st.get("guess") or {}).get("kind"), text=(st.get("guess") or {}).get("text"), notes={k_: v for k_, v in ((st.get("guess") or {}).get("notes") or {}).items() if k_ in ("chain", "positions_from", "matched")},
                          joints={k_: [round(x, 3) for x in v] for k_, v in J.items()})
    res["renamed_vs_named_mm"] = {k_: round((J[k_] - J0[k_]).length * 1000) for k_ in J0 if k_ in J}
elif mode == "leftout":
    st = state_at(d, "arm", bbox_centre(piece("Arm_Prosthetic_Mat_0")), view)
    lo_ = "Wrist_Prosthetic_Mat_0"
    w0 = piece(lo_).matrix_world.copy()
    txt, rep = build_with(st, leave_out=(lo_,))
    rig = bpy.data.objects[rep["armature"]]
    res["text"] = txt
    res["units"] = rep["parented"]["units"]
    res["left_out_in_assigned"] = lo_ in rep["parented"]["assigned"]
    chain = []
    o = piece(lo_)
    while o.parent:
        chain.append((o.parent.name, o.parent_type, o.parent_bone)); o = o.parent
    res["left_out_parent_chain"] = chain
    res["left_out_moved_at_build_mm"] = round((piece(lo_).matrix_world.translation - w0.translation).length * 1000, 3)
    res["posed_forearm_moves_mm"] = pose_check(rig, {"fk_forearm": (0.7, 0, 0)}, [lo_, "Rotator_Prosthetic_Mat_0", "Hand_Prosthetic_Mat_0"])
elif mode == "animated":
    rot = piece("Rotator")
    rot.rotation_mode = 'XYZ'
    rot.rotation_euler = (0, 0, 0); rot.keyframe_insert("rotation_euler", frame=1)
    rot.rotation_euler = (0, 0, 0.3); rot.keyframe_insert("rotation_euler", frame=10)
    ctx.scene.frame_set(1)
    w_f1 = piece("Rotator_Prosthetic_Mat_0").matrix_world.copy()
    ctx.scene.frame_set(10)
    w_f10 = piece("Rotator_Prosthetic_Mat_0").matrix_world.copy()
    ctx.scene.frame_set(1)
    st = state_at(d, "arm", bbox_centre(piece("Arm_Prosthetic_Mat_0")), view)
    txt, rep = build_with(st)
    res["text"] = txt; res["units"] = rep["parented"]["units"]
    res["at_build_moved_mm"] = round((piece("Rotator_Prosthetic_Mat_0").matrix_world.translation - w_f1.translation).length * 1000, 3)
    ctx.scene.frame_set(2); ctx.scene.frame_set(1)
    res["after_frame_change_f1_moved_mm"] = round((piece("Rotator_Prosthetic_Mat_0").matrix_world.translation - w_f1.translation).length * 1000, 1)
    ctx.scene.frame_set(10)
    res["after_frame_change_f10_vs_before_mm"] = round((piece("Rotator_Prosthetic_Mat_0").matrix_world.translation - w_f10.translation).length * 1000, 1)
    res["rotator_empty_parent"] = (rot.parent.name if rot.parent else None, rot.parent_type, rot.parent_bone)
elif mode == "scaled":
    root = piece("Cybernetic_Arm")
    root.scale = (2, 2, 2); root.rotation_euler = (0, 0, math.radians(30))
    ctx.view_layer.update()
    w0 = {o.name: o.matrix_world.copy() for o in pieces}
    st = state_at(d, "arm", bbox_centre(piece("Arm_Prosthetic_Mat_0")), View((0, 1, 0), focus=bbox_centre(piece("Arm_Prosthetic_Mat_0"))))
    res["guess"] = (st.get("guess") or {}).get("kind"); res["kind"] = st["kind"]
    txt, rep = build_with(st)
    rig = bpy.data.objects[rep["armature"]]
    ctx.view_layer.update()
    res["text"] = txt
    res["moved_at_build_max_mm"] = round(max((o.matrix_world.translation - w0[o.name].translation).length for o in pieces) * 1000, 4)
    res["matrix_max_abs_diff"] = max(max(abs(a - b) for r0, r1 in zip(w0[o.name], o.matrix_world) for a, b in zip(r0, r1)) for o in pieces)
    res["rig_scale"] = [round(x, 3) for x in rig.matrix_world.to_scale()]
    mv = pose_check(rig, {"fk_forearm": (0.7, 0, 0)}, [o.name for o in pieces])
    res["posed_moved_pieces"] = sum(1 for v in mv.values() if v > 1)
    res["upper_arm_static"] = mv.get("Arm_Prosthetic_Mat_0")
elif mode in ("twice", "steal"):
    st = state_at(d, "arm", bbox_centre(piece("Arm_Prosthetic_Mat_0")), view)
    txt, rep = build_with(st)
    rig1 = rep["armature"]
    res["first"] = dict(text=txt, rig=rig1, units=rep["parented"]["units"])
    drop._guess_memo.clear()
    if mode == "twice":
        st2 = state_at(d, "arm", bbox_centre(piece("Hand_Prosthetic_Mat_0")), view)
        res["second_state"] = dict(kind=st2["kind"], reason=st2.get("reason"), guess=(st2.get("guess") or {}).get("kind"), text=(st2.get("guess") or {}).get("text"),
                                   targets=len(st2.get("targets") or []), needs_adjust=st2.get("needs_adjust"),
                                   joints={k: [round(x, 3) for x in v] for k, v in joints_of(st2).items()} if st2["kind"] == "ok" else None)
        if st2["kind"] == "ok":
            if st2.get("needs_adjust"):
                txt2, rep2 = build_with(st2)
            else:
                rep2 = drop.build_from_state(ctx, st2, d); txt2 = "built at once"
            res["second"] = dict(text=txt2, rig=rep2["armature"], units=(rep2.get("parented") or {}).get("units"))
            res["pieces_taken_from_first_rig"] = sorted(o.name for o in bpy.data.objects if o.parent is not None and o.parent.name == rep2["armature"] and o.parent_type == 'BONE')
        res["remove1"] = drop.remove_last_built()
        res["remove2"] = drop.remove_last_built()
        res["after_removes_parents"] = sorted(set((o.parent.name if o.parent else None) for o in [piece("Shoulder_Joint"), piece("Bicep"), piece("Rotator"), piece("Arm.001"), piece("Elbow_Joint")]))
    else:
        # a second part on the same rig with its own pieces: two loose cubes bone-parented by hand to the hand bone (as the parenting option would), the part flagged "parented"
        rig = bpy.data.objects[rig1]
        coll = [c for c in rig.data.collections_all if "bfa_rigging_anchors" in c][0]
        cubes = []
        for i, bn in enumerate([b for b in coll["bfa_rigging_bones"] and json.loads(coll["bfa_rigging_bones"]) if b.startswith("DEF-hand")][:1] * 1):
            pass
        me = bpy.data.meshes.new("cube"); import bmesh; bm = bmesh.new(); bmesh.ops.create_cube(bm, size=0.1); bm.to_mesh(me); bm.free()
        c1 = bpy.data.objects.new("Prop on hand", me); ctx.scene.collection.objects.link(c1)
        c1.matrix_world = Matrix.Translation(bbox_centre(piece("Hand_Prosthetic_Mat_0")) + Vector((0, -0.2, 0)))
        ctx.view_layer.update()
        hand = [b for b in json.loads(coll["bfa_rigging_bones"]) if b.startswith("DEF-hand")][0]
        attach.parent_to_bone(c1, rig, hand)
        c2 = bpy.data.objects.new("Prop on shoulder", me.copy()); ctx.scene.collection.objects.link(c2)
        c2.matrix_world = Matrix.Translation(bbox_centre(piece("Shoulder_Joint_Prosthetic_Mat_0")) + Vector((0, -0.2, 0.2)))
        ctx.view_layer.update()
        up = [b for b in json.loads(coll["bfa_rigging_bones"]) if b.startswith("DEF-upper_arm")][0]
        attach.parent_to_bone(c2, rig, up)
        ctx.view_layer.update()
        res["before"] = {c.name: c.parent_bone for c in (c1, c2)}
        ctx.view_layer.objects.active = rig
        A.begin_rig(ctx, rig)
        res["session_parent_default"] = ctx.window_manager.bfa_rig_adj_parent
        res["session_objs"] = sorted(A.ADJ["objs"])
        p = A.ADJ["parts"][0]
        A.move_anchor(0, "hand_tip", p["pos"]["hand_tip"] + Vector((0.0, 0.0, -0.03)))
        res["text"] = A.apply_session(ctx); A.end_session(ctx)
        res["after"] = {c.name: c.parent_bone for c in (c1, c2)}
        res["moved_prop_world_mm"] = {c.name: None for c in (c1, c2)}
print("RESULT", json.dumps(res, default=str)[:5000])
write("h3_" + mode, res)
