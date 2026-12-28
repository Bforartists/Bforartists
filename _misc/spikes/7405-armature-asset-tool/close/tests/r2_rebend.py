# SPDX-License-Identifier: GPL-2.0-or-later
"""Review 2, item 9: a built leg is posed, taken back to Edit Mode, its bend changed, built again. The rest pose must show the mesh as it was, the controls stand at rest, the IK must
come out on the rest bones, no deform bone may be turned about its own length, and the knee must bend the new way.
run_bfa.sh - tests/r2_rebend.py [only]"""
import sys, os
HERE_ = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE_, "t_tool.py")).read().split("@section")[0])
import numpy as np, math
from bfa_rigging import adjust_ui as UI
DOWN = Vector((0, 1, 0))
def mesh_points(body):
    dg = bpy.context.evaluated_depsgraph_get(); ev = body.evaluated_get(dg); me = ev.to_mesh(); P = np.array([tuple(ev.matrix_world @ v.co) for v in me.vertices]); ev.to_mesh_clear(); return P
def scene():
    open_blend(os.path.join(W, "blend", "body3d.blend"))
    body = max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices)); body.location.x = 0.0; bpy.context.view_layer.update()
    V = np.array([tuple(body.matrix_world @ v.co) for v in body.data.vertices]); lo, hi = V.min(0), V.max(0); bpy.context.scene.cursor.location = (0, 0, 0)
    A.end_session(quiet=True); rig = new_armature(); tool.activate(bpy.context); tool.sync(force=True)
    return body, rig, V, lo, hi[2] - lo[2]
def drop_leg(V, lo, H, part="leg", z=0.30, x=None):
    d = defn(PART[part]); s = V[(np.abs(V[:, 2] - lo[2] - z * H) < 0.02 * H) & (V[:, 0] > 0) & (V[:, 0] < 0.2 * H)]; x = (s[:, 0].min() + s[:, 0].max()) / 2 if x is None else x
    st = state(d, part, Vector((x, lo[1] - 20, lo[2] + z * H)), Vector((0, 1, 0)), sockets=[]); st["attach"] = None; drop.prepare_build(bpy.context, st); return A.add_new(bpy.context, st, d)[0]
def drop_arm(V, lo, H):
    d = defn(PART["arm"]); s = V[np.abs(V[:, 0] - 0.25 * H) < 0.03 * H]; z = (s[:, 2].min() + s[:, 2].max()) / 2
    st = state(d, "arm", Vector((0.25 * H, lo[1] - 20, z)), Vector((0, 1, 0)), sockets=[]); st["attach"] = None; drop.prepare_build(bpy.context, st); return A.add_new(bpy.context, st, d)[0]
def to_pose(rig):
    bpy.context.view_layer.objects.active = rig
    if rig.mode != 'POSE': bpy.ops.object.mode_set(mode='POSE')
def to_edit(rig):
    if rig.mode != 'EDIT': bpy.ops.object.mode_set(mode='EDIT')
    tool.activate(bpy.context); tool.sync(force=True)
def rest_state(rig, body, base):
    """-> (largest move of a vertex, largest angle and shift of a deform bone from its rest, largest channel left on a control) in the pose the artist finds after Build"""
    bpy.context.view_layer.update(); P = mesh_points(body); mv = float(np.linalg.norm(P - base, axis=1).max()) * 1000
    turn, off = (0, ""), 0.0
    for b in rig.pose.bones:
        if b.bone.use_deform:
            D = b.bone.matrix_local.inverted() @ b.matrix; a = math.degrees(D.to_quaternion().angle); a = min(a, 360 - a); turn = max(turn, (round(a, 2), b.name)); off = max(off, D.translation.length * 1000)
    left = max((max((b.matrix_basis.to_3x3() - Matrix.Identity(3)).row[i].length for i in range(3)) + b.matrix_basis.translation.length, b.name) for b in rig.pose.bones)
    return mv, turn, off, (round(left[0], 4), left[1])
def knee_test(rig, side="L"):
    """foot control up: how far the knee goes to its bend side, how much each deform bone is turned about its length against the plane hip, knee, ankle"""
    pb = rig.pose.bones; f = pb["ik_foot." + side]; B = f.bone.matrix_local.to_3x3().inverted(); old = f.matrix_basis.copy()
    coll = next(c for c in rig.data.collections_all if "bfa_rigging_anchors" in c and c.get("bfa_rigging_variant") == "leg" and c.get("bfa_rigging_suffix") == "." + side); an = {k: Vector(v) for k, v in json.loads(coll["bfa_rigging_anchors"]).items()}
    n = {k: next(j for j in an if k in j) for k in ("hip", "knee", "ankle")}; h, k, a = (an[n[x]] for x in ("hip", "knee", "ankle")); ax = (a - h).normalized(); bend = (k - h) - ax * (k - h).dot(ax); bd = bend.normalized()
    f.location = B @ Vector((0, 0, 0.25 * (h - a).length)); bpy.context.view_layer.update()
    th, sh = pb["DEF-thigh." + side], pb["DEF-shin." + side]; K = sh.head; H_ = th.head; An = pb["DEF-shin.twist." + side].tail; ax2 = (An - H_).normalized(); out = (K - H_) - ax2 * (K - H_).dot(ax2)
    plane = (K - H_).cross(An - K).normalized(); tw = {}
    rest_plane = (k - h).cross(a - k).normalized()
    for b in ("DEF-thigh", "DEF-thigh.twist", "DEF-shin", "DEF-shin.twist"):
        p = pb["%s.%s" % (b, side)]; D = p.matrix.to_3x3() @ p.bone.matrix_local.to_3x3().inverted(); y = p.y_axis; v = D @ rest_plane; v = (v - y * v.dot(y)).normalized(); pl = (plane - y * plane.dot(y)).normalized(); tw[b] = round(math.degrees(v.angle(pl)), 2)
    f.matrix_basis = old; bpy.context.view_layer.update()
    return round(math.degrees(out.angle(bd)), 1), tw, round(bend.length * 1000, 1)
def change(kind, p, leg_len):
    names = p["joint_names"]; k = names[1]
    if kind == "flip": print("flip", bpy.ops.bfa_rig.adjust_flip_bend())
    elif kind == "side": A.move_anchor(p["uid"], k, p["pos"][k] + Vector((0.05 * leg_len, 0, 0)))
    elif kind == "back": A.move_anchor(p["uid"], k, p["pos"][k] + Vector((0, 0.06 * leg_len, 0)))
    elif kind == "ends":          # Flip Root is for waiting assets; on a built one the ends change places by hand
        a, c = names[0], names[2]; pa, pc = p["pos"][a].copy(), p["pos"][c].copy(); A.move_anchor(p["uid"], a, pc); A.move_anchor(p["uid"], c, pa)
    elif kind == "place":
        for n in names: A.move_anchor(p["uid"], n, p["pos"][n] + Vector((0.0, 0.0, 0.03 * leg_len)))
def pose_it(rig, how):
    pb = rig.pose.bones
    if how == "ik": f = pb["ik_foot.L"]; f.location = f.bone.matrix_local.to_3x3().inverted() @ Vector((0.05, -0.12, 0.25))
    if how == "ik+pole": f = pb["ik_foot.L"]; f.location = f.bone.matrix_local.to_3x3().inverted() @ Vector((0.05, -0.12, 0.25)); pb["ik_leg_pole.L"].location = (0.3, 0.1, 0.1); f.rotation_euler = (0.3, 0.4, 0.2)
    bpy.context.view_layer.update()
CASES = [(ch, how, skin, mir, two) for ch in ("flip", "side", "back", "place") for how in ("none", "ik", "ik+pole") for skin, mir, two in ((True, False, False),)] + [("flip", "ik+pole", False, False, False), ("flip", "ik+pole", True, True, False), ("side", "ik+pole", True, True, False), ("flip", "ik+pole", True, False, True), ("ends", "none", True, False, False)]
def posed_mesh(rig, body):
    f = rig.pose.bones["ik_foot.L"]; old = f.matrix_basis.copy(); f.location = f.bone.matrix_local.to_3x3().inverted() @ Vector((0.0, -0.10, 0.30)); bpy.context.view_layer.update(); P = mesh_points(body); f.matrix_basis = old; bpy.context.view_layer.update(); return P
def stretch(body, V, P):
    """the longest edge of the posed mesh against its rest length, and how many edges are more than twice as long (edges under 5 mm left out; on the leg's own side: the other foot of a rig with one leg holds a fifth of its weight after a first Build too)"""
    e = np.array([tuple(x.vertices) for x in body.data.edges]); a = np.linalg.norm(V[e[:, 0]] - V[e[:, 1]], axis=1); b = np.linalg.norm(P[e[:, 0]] - P[e[:, 1]], axis=1); ok = (a > 0.005) & (V[e][:, :, 0] > 0.02).all(axis=1); q = b[ok] / a[ok]; return round(float(q.max()), 2), int((q > 2).sum())
def sums(rig, body):
    own = {g.index for g in body.vertex_groups if g.name in rig.data.bones and rig.data.bones[g.name].use_deform}; s = np.array([sum(g.weight for g in v.groups if g.group in own) for v in body.data.vertices]); return round(float(s.min()), 3), round(float(s.max()), 3)
FRESH = {}
def fresh(ch, skin, mir):
    """the same change made on the waiting leg, built once: what the second Build has to equal"""
    if (ch, skin, mir) not in FRESH:
        body, rig, V, lo, H = scene(); rig.data.use_mirror_x = mir; p = drop_leg(V, lo, H); LL = (p["pos"][p["joint_names"][0]] - p["pos"][p["joint_names"][2]]).length; A.select(p["uid"])
        for q in A.parts(): q["skin"] = skin
        change(ch, p, LL); A.ADJ["replace_parents"] = True; A.apply(bpy.context); rig = bpy.context.edit_object or bpy.context.object; to_pose(rig)
        FRESH[(ch, skin, mir)] = (knee_test(rig), stretch(body, V, posed_mesh(rig, body)), {b.name: b.matrix_local.copy() for b in rig.data.bones})
    return FRESH[(ch, skin, mir)]
for ch, how, skin, mir, two in CASES:
    tag = "%s, posed %s%s%s%s" % (ch, how, "" if skin else ", no binding", ", mirror" if mir else "", ", another waits" if two else "")
    if ARGS and ARGS[0] not in tag: continue
    try:
        (kf, twf, _b), Pf, Bf = fresh(ch, skin, mir)
        body, rig, V, lo, H = scene(); rig.data.use_mirror_x = mir; p = drop_leg(V, lo, H); LL = (p["pos"][p["joint_names"][0]] - p["pos"][p["joint_names"][2]]).length
        if not skin:
            for q in A.parts(): q["skin"] = False; q["options"] = dict(q.get("options") or {}, skin=False)
        A.ADJ["replace_parents"] = True; print("BUILD", A.apply(bpy.context)); rig = bpy.context.edit_object or bpy.context.object; to_pose(rig)
        base = V; first = rest_state(rig, body, base); k0 = knee_test(rig); pose_it(rig, how)
        to_edit(rig); p = next(x for x in A.parts() if x["kind"] == "built" and x["side"] == "L"); A.select(p["uid"])
        if two: drop_arm(V, lo, H); A.select(p["uid"])
        change(ch, p, LL); print("BUILD", A.apply(bpy.context)); rig = bpy.context.edit_object or bpy.context.object; to_pose(rig)
        mv, turn, off, left = rest_state(rig, body, base); knee, tw, bend = knee_test(rig)
        sides = [knee_test(rig, "R")] if mir else []
        st = stretch(body, V, posed_mesh(rig, body)); total = sums(rig, body); roll = max(math.degrees((Bf[b.name].inverted() @ b.matrix_local).to_quaternion().angle) for b in rig.data.bones if b.name in Bf)
        print("NUM", tag, "| first: vertex %.3f mm turn %s knee %s | second: vertex %.3f mm, turn %s, shift %.3f mm, left on %s, knee off bend side %.1f deg, twist %s, bend %s mm" % (first[0], first[1], k0, mv, turn, off, left, knee, tw, bend), sides)
        check(tag + ": the mesh stands as it was after the second Build", mv < 0.01 or ch in ("ends",) and False, mm=round(mv, 3))
        check(tag + ": the bones come out at rest", turn[0] < 0.1 and off < 0.1, turn=turn, mm=round(off, 3), left=left)
        check(tag + ": the knee bends as in a leg built that way at once", all(abs(k_ - kf) < 0.5 and max(abs(t[b] - twf[b]) for b in t) < 0.5 for k_, t, _b in [(knee, tw, 0)] + sides), off_side=knee, at_once=kf, twist=tw, twist_at_once=twf, other=sides)
        check(tag + ": the bones stand and turn as in a leg built that way at once", roll < 0.1, roll_deg=round(roll, 3))
        check(tag + ": the skin follows as well as built at once, every vertex wholly held", not skin or (st[1] <= Pf[1] * 1.15 + 3 and st[0] <= max(2.0, Pf[0] * 1.15) and total[0] > 0.99 and total[1] < 1.01), longest_edge_and_count=st, at_once=Pf, weights_sum=total)
    except Exception: traceback.print_exc(); check(tag, False, err=traceback.format_exc()[-300:])
def built_leg(mir=False, part="leg"):
    body, rig, V, lo, H = scene(); rig.data.use_mirror_x = mir; p = drop_leg(V, lo, H); A.ADJ["replace_parents"] = True; A.apply(bpy.context); rig = bpy.context.edit_object or bpy.context.object; to_pose(rig); return body, rig, V, lo, H
def again(rig, ch="flip", LL=0.7):
    to_edit(rig); p = next(x for x in A.parts() if x["kind"] == "built" and x["side"] == "L"); A.select(p["uid"]); change(ch, p, LL); out = A.apply(bpy.context); rig = bpy.context.edit_object or bpy.context.object; to_pose(rig); return rig, out
def rest_ok(rig, body, V):
    return rest_state(rig, body, V)
if not ARGS or ARGS[0] == "more":
    # flip on a waiting leg moves the knee alone
    body, rig, V, lo, H = scene(); p = drop_leg(V, lo, H); A.select(p["uid"]); a = {n: v.copy() for n, v in p["pos"].items()}; bpy.ops.bfa_rig.adjust_flip_bend(); far = {n: round((p["pos"][n] - a[n]).length * 1000, 1) for n in a}; check("Flip Bend moves the knee and nothing else", all((v > 1) == ("knee" in n) for n, v in far.items()), moved_mm=far)
    # a keyed leg
    body, rig, V, lo, H = built_leg(); f = rig.pose.bones["ik_foot.L"]; f.keyframe_insert("location", frame=1); f.location = (0, 0.2, 0.2); f.keyframe_insert("location", frame=20); bpy.context.scene.frame_set(20); act = rig.animation_data.action; slot = rig.animation_data.action_slot
    rig, said = again(rig); pole = [c.pole_angle for b in rig.pose.bones for c in b.constraints if c.type == 'IK'][0]; keep_action = rig.animation_data.action == act and rig.animation_data.action_slot == slot
    bpy.context.scene.frame_set(1); r1 = rest_ok(rig, body, V); bpy.context.scene.frame_set(20); moved = rig.pose.bones["ik_foot.L"].location.length
    check("a keyed leg: the action is back, frame 1 at rest, the keys play", keep_action and r1[0] < 0.01 and r1[1][0] < 0.1 and moved > 0.2, rest=r1, said=said)
    # an artist's constraint on the foot control, to another object
    body, rig, V, lo, H = built_leg(); e = bpy.data.objects.new("T", None); bpy.context.scene.collection.objects.link(e); e.location = (0.5, 0.5, 1); c = rig.pose.bones["ik_foot.L"].constraints.new('COPY_LOCATION'); c.target = e; bpy.context.view_layer.update()
    rig, said = again(rig); c = rig.pose.bones["ik_foot.L"].constraints[-1]; on = not c.mute; c.mute = True; r = rest_ok(rig, body, V); check("a foot control held by another object: the constraint is on again, the leg right without it", on and r[0] < 0.01 and r[1][0] < 0.1, rest=r)
    # an asset added to a posed armature, and what that does to the posed one
    body, rig, V, lo, H = built_leg(); pose_it(rig, "ik+pole"); was = {b.name: b.matrix_basis.copy() for b in rig.pose.bones}
    to_edit(rig); s = V[(np.abs(V[:, 2] - lo[2] - 0.3 * H) < 0.02 * H) & (V[:, 0] < 0) & (V[:, 0] > -0.2 * H)]; drop_leg(V, lo, H, x=(s[:, 0].min() + s[:, 0].max()) / 2); A.apply(bpy.context); rig = bpy.context.edit_object or bpy.context.object; to_pose(rig)
    kept = all((rig.pose.bones[n].matrix_basis - m).to_translation().length < 1e-6 for n, m in was.items() if n in rig.pose.bones); turn = max(math.degrees((b.bone.matrix_local.inverted() @ b.matrix).to_quaternion().angle) for b in rig.pose.bones if b.name.startswith("DEF-") and b.name.endswith(".R")); check("a second leg built while the first is posed: the first keeps its pose, the second stands at rest", kept and turn < 0.1, kept=kept, turn=round(turn, 2))
    # built again and again
    body, rig, V, lo, H = built_leg(); pts = []
    for k in range(4): rig, said = again(rig); pts.append(posed_mesh(rig, body))
    check("flipped four times: the same skin every second time", np.linalg.norm(pts[1] - pts[3], axis=1).max() < 0.02, mm=round(float(np.linalg.norm(pts[1] - pts[3], axis=1).max()) * 1000, 1), sums=sums(rig, body))
print("RES TOTAL", sum(c["ok"] for c in CHECKS), "of", len(CHECKS))
