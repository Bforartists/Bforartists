"""T2: build on release, headless. Cases:
  socket    torso_socket.blend: drop the arm on the right shoulder socket (spine_3 + offset), build into the stand's armature
  sculpt3k / sculpt198k   Arm-Sculpt-CC0.blend: a bare mesh, a new armature
  -- <case> [variant arm|chain2|chain3] [save path]
"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import placement, tube, build_part
import bfa_rig_ops as ops
from headless_views import MatView, VIEWS
import view_extra

A = args()
case = A[0]
variant = A[1] if len(A) > 1 else "arm"
save = A[2] if len(A) > 2 else None
dg = bpy.context.evaluated_depsgraph_get()
res = dict(case=case, variant=variant, program=bpy.app.version_string)
objs_before = sorted(o.name for o in bpy.data.objects)


def inside(obj, p):
    """odd number of surface crossings in +X and in -X (hits on the object only), as in round 1"""
    return all(len([h for h in placement.all_hits(dg, p, Vector((sg, 0, 0)), 20.0) if h["obj"] == obj]) % 2 == 1 for sg in (1, -1))


if case == "socket":
    rig = bpy.data.objects["Arm"]
    body = bpy.data.objects["BIPED Light"]
    refs = json.load(open(os.path.join(ROOT, "blend", "ref_light.json")))
    M = rig.matrix_world
    R = {k: M @ Vector(refs["R"][k]) for k in ("shoulder", "elbow", "wrist", "hand_tip")}
    sb = rig.data.bones["spine_3"]
    sock = rig.matrix_world @ (sb.matrix_local @ Vector(sb["bfa_rig_socket_offset"]))
    res["socket_vs_reference_shoulder_mm"] = (sock - R["shoulder"]).length * 1000
    view = MatView("front", M @ Vector((0, 0, 0.9)), False)
    o, d = view.ray_at(view.project(sock))
    t = tube.find_tube(dg, o, d, target=body, part=variant)
    res["tube_ok"], res["tube_reason"], res["tube_ms"], res["tube_casts"] = t["ok"], t["reason"], t["ms"], t["casts"] + t.get("seed_casts", 0)
    # the ray passes within 5 cm of the socket: the root snaps to it
    t2 = tube.with_root(t, sock, variant)
    jn = {n: p for n, p, _s in t2["joints"]}
    names = list(jn)
    res["planned_joint_error_mm"] = {"shoulder": (jn[names[0]] - R["shoulder"]).length * 1000}
    lm = dict(jn)
    r_med = statistics.median(t2["radii"])
    side = "R" if (rig.matrix_world.inverted() @ jn[names[0]]).x < 0 else "L"
    res["side"] = side
    t0 = time.perf_counter()
    rep = build_part.build_part(variant, lm, armature=rig, socket_bone="spine_3", side=side, mesh=body, variant=variant, seed=7178, mask_radius=1.5 * r_med)
    res["build_ms"] = (time.perf_counter() - t0) * 1000
    res["report"] = rep
    suf = rep["suffix"]
    bones = rig.data.bones
    DEF = {"shoulder": "DEF-upper_arm" + suf, "elbow": "DEF-forearm" + suf, "wrist": "DEF-hand" + suf}
    if variant == "arm":
        res["deform_head_error_mm"] = {k: (M @ bones[b].head_local - R[k]).length * 1000 for k, b in DEF.items()}
    res["parent_of_root_bones"] = {b: (bones[b].parent.name if bones[b].parent else None) for b in rep["bones"] if bones[b].parent is None or bones[b].parent.name not in rep["bones"]}
    res["bones_inside_mesh"] = {b: inside(body, M @ bones[b].head_local) for b in rep["deform_bones"]}
    # the stand's old weights stay: weights of vertices far from the new arm
    far = [v for v in body.data.vertices if (M @ v.co - R["shoulder"]).length > 0.9]
    res["groups_total"] = len(body.vertex_groups)
elif case in ("sculpt3k", "sculpt198k"):
    nm = {"sculpt3k": "Mirrored skin modifier mesh__0.001", "sculpt198k": "Mirrored skin modifier mesh.001__0.001"}[case]
    body = bpy.data.objects[nm]
    for o in bpy.data.objects:
        if o.type == 'MESH' and o is not body:
            o.hide_viewport = True
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ax, length, corners = placement.longest_axis(dg, body)
    M = body.matrix_world
    co = [0.0] * (3 * len(body.data.vertices)); body.data.vertices.foreach_get("co", co)
    W = [M @ Vector(co[i:i + 3]) for i in range(0, len(co), 3)]
    mn = Vector((min(c.x for c in corners), min(c.y for c in corners), min(c.z for c in corners)))
    ac = [(w - mn).dot(ax) for w in W]
    a0 = min(ac)
    T_AIM = float(os.environ.get("T_AIM", "0.5"))
    lo, hi = a0 + (T_AIM - 0.02) * length, a0 + (T_AIM + 0.02) * length
    pts = [w for w, a in zip(W, ac) if lo <= a <= hi]
    aimp = sum(pts, Vector()) / len(pts)
    view = MatView("top", aimp, False)            # looking down; the arm lies along Y
    o, d = view.ray_at(view.project(aimp))
    t = tube.find_tube(dg, o, d, target=None, part=variant, common=dict(max_radius=0.2))
    res["aim_t"] = T_AIM
    res.update(tube_ok=t["ok"], tube_reason=t["reason"], tube_ms=t["ms"], tube_casts=t["casts"] + t.get("seed_casts", 0), vertices=len(body.data.vertices))
    if not t["ok"]:
        write_json("t2_%s_%s.json" % (case, variant), res); print("T2", case, "no tube", t["reason"]); sys.exit(0)
    jn = {n: p for n, p, _s in t["joints"]}
    res["tube_length_m"], res["root_end"], res["tip_end"], res["bends"] = t["length"], t["root_end"], t["tip_end"], t["bends"]
    res["joint_positions_inside_mesh"] = {n: inside(body, p) for n, p in jn.items()}
    res["points_inside_mesh"] = [sum(1 for p in t["points"] if inside(body, p)), len(t["points"])]
    r_med = statistics.median(t["radii"])
    t0 = time.perf_counter()
    rep = build_part.build_part(variant, jn, armature=None, socket_bone=None, side="L", mesh=body, variant=variant, seed=7178, name="Arm Rig", mask_radius=1.5 * r_med)
    res["build_ms"] = (time.perf_counter() - t0) * 1000
    res["report"] = rep
    rig = bpy.data.objects[rep["armature"]]
    M = rig.matrix_world
    bones = rig.data.bones
    res["bones_inside_mesh"] = {b: inside(body, M @ bones[b].head_local) for b in rep["deform_bones"]}
    res["bone_tails_inside_mesh"] = {b: inside(body, M @ bones[b].tail_local) for b in rep["deform_bones"]}
    w_unw = sum(1 for v in body.data.vertices if not any(g.weight > 0 for g in v.groups))
    res["unweighted_vertices"] = w_unw
else:
    raise SystemExit("unknown case")

# --- common checks ---
newobj = sorted(set(o.name for o in bpy.data.objects) - set(objs_before))
res["new_objects"] = newobj
res["objects_after"] = sorted(o.name for o in bpy.data.objects)
res["asset_armature_in_scene"] = any(o.name.startswith("Part") for o in bpy.data.objects)
d = ops.Desc(rig)
part = [c for c in d.part_by_id.values() if c.name == rep["part_collection"]]
chk = dict(duplicates=len(d.duplicates), part_found=len(part) == 1)
if part:
    ctl = d.controls(part[0])
    chk["controls"] = len(ctl)
    chk["deform_resolves"] = all(int(b["bfa_rig_deform"]) in d.bone_by_id for b in ctl)
    chk["all_ids_unique"] = len(d.bone_by_id) == len([b for b in rig.data.bones if "bfa_rig_id" in b])
res["description_check"] = chk
sock_out = {b.name: (b["bfa_rig_socket"], list(b["bfa_rig_socket_offset"])) for b in rig.data.bones if "bfa_rig_socket" in b}
res["sockets_on_rig"] = sock_out

# --- the #7179 operators on the built arm ---
if variant == "arm":
    ops.register()
    pb = rig.pose.bones
    suf = rep["suffix"]
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    DEFN = [b.name for b in rig.data.bones if b.use_deform and b.name.endswith(suf) and b.name.startswith("DEF-")]
    IKH = pb["ik_hand" + suf]

    def upd():
        rig.update_tag(); bpy.context.view_layer.update()

    def snap():
        upd(); return {n: pb[n].matrix.copy() for n in DEFN}

    def diff(A_, B_):
        mm = deg = 0.0
        for n in A_:
            mm = max(mm, (A_[n].translation - B_[n].translation).length * 1000, ((A_[n] @ Vector((0, 1, 0))) - (B_[n] @ Vector((0, 1, 0)))).length * 1000)
            q = A_[n].to_quaternion().rotation_difference(B_[n].to_quaternion()).angle
            deg = max(deg, math.degrees(min(q, 2 * math.pi - q)))
        return mm, deg

    def run(op, **kw):
        with bpy.context.temp_override(object=rig, active_object=rig, active_pose_bone=pb[rig.data.bones.active.name]):
            r = getattr(bpy.ops.bfa_rig, op)(**kw)
        assert r == {'FINISHED'}, (op, r)
        return dict(ops.LAST)
    opres = {}
    rig.data.bones.active = rig.data.bones["ik_hand" + suf]
    # IK hand moved, then FK takes the pose
    M0 = IKH.matrix.copy()
    IKH.matrix = Matrix.Translation(Vector((-0.08, 0.05, 0.12))) @ M0
    upd()
    S0 = snap()
    r = run("snap_fk_to_ik")
    IKH["ik"] = 0.0; upd()
    S1 = snap()
    mm, dg_ = diff(S0, S1)
    opres["snap_fk_to_ik"] = dict(deform_residual_mm=mm, deform_residual_deg=dg_, operator_reported=[r["residual_mm"], r["residual_deg"]])
    # FK posed, IK takes the pose
    for n_, a_ in (("fk_upper_arm" + suf, 0.5), ("fk_forearm" + suf, 0.7), ("fk_hand" + suf, 0.3)):
        pb[n_].rotation_euler[0] += a_
    upd()
    S0 = snap()
    r = run("snap_ik_to_fk")
    IKH["ik"] = 1.0; upd()
    S1 = snap()
    mm, dg_ = diff(S0, S1)
    opres["snap_ik_to_fk"] = dict(deform_residual_mm=mm, deform_residual_deg=dg_, operator_reported=[r["residual_mm"], r["residual_deg"]])
    # switch to FK and back
    S0 = snap()
    r1 = run("switch_ikfk", mode='FK')
    S1 = snap()
    r2 = run("switch_ikfk", mode='IK')
    S2 = snap()
    opres["switch_to_FK_deform_residual_mm_deg"] = diff(S0, S1)
    opres["switch_back_to_IK_deform_residual_mm_deg"] = diff(S1, S2)
    res["operators_7179"] = opres
    bpy.ops.object.mode_set(mode='OBJECT')
    for p_ in pb:           # leave the file at rest
        p_.location = (0, 0, 0); p_.rotation_euler = (0, 0, 0)
    IKH["ik"] = 1.0
if save:
    bpy.ops.wm.save_as_mainfile(filepath=save, compress=True)
    res["saved"] = os.path.basename(save)
write_json("t2_%s_%s.json" % (case, variant), res)
print("T2", case, variant, json.dumps({k: res[k] for k in res if k in ("tube_ok", "tube_ms", "build_ms", "deform_head_error_mm", "bones_inside_mesh", "description_check", "operators_7179", "new_objects")}, default=str)[:1800])
