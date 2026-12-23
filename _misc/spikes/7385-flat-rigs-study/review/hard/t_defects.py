# SPDX-License-Identifier: GPL-2.0-or-later
"""Defects the study did not look for, headless. -> results/defects<suffix>.json"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlib import *
register()
out = {}


def rec(name, **k):
    out[name] = k; print("RES", name, json.dumps(k, default=str)[:900], flush=True)


def mid(T, limb="arm.L", a="shoulder", b="elbow", f=0.5):
    J = T["joints"][limb]; return Vector(J[a]).lerp(Vector(J[b]), f)


def go(case, limb="arm.L", a="shoulder", b="elbow"):
    T = open_case(case); d = defn("Part Arm" if limb[:3] == "arm" else "Part Leg")
    return T, d, state(d, limb[:3], *ray(mid(T, limb, a, b), T["normal"], T))


def guard(name):
    def w(f):
        try:
            f()
        except Exception as ex:
            rec(name, exception=repr(ex), trace=traceback.format_exc()[-600:])
    return w


def snapshot():
    return dict(objects=sorted(o.name for o in bpy.data.objects), parents={o.name: (o.parent.name if o.parent else None, o.parent_type, o.parent_bone) for o in bpy.data.objects},
                verts={o.name: len(o.data.vertices) for o in bpy.data.objects if o.type == 'MESH'}, groups={o.name: [g.name for g in o.vertex_groups] for o in bpy.data.objects if hasattr(o, "vertex_groups")},
                mods={o.name: [m.name for m in o.modifiers] for o in bpy.data.objects}, layers={l.name: (l.parent.name if l.parent else None) for o in bpy.data.objects if o.type == 'GREASEPENCIL' for l in o.data.layers},
                arms=len(bpy.data.armatures))


def diffs(a, b):
    return [k for k in a if a[k] != b[k]]


def worst(p, q):
    return round(max((np.linalg.norm(p[k] - q[k], axis=1).max() if len(p[k]) == len(q[k]) else 9.999) for k in p if k in q) * 1000, 1)


for case in ("base", "rigged", "gp_base", "gp_details", "one_image"):
    @guard("remove_last_" + case)
    def _():
        if case == "one_image":
            bpy.ops.wm.open_mainfile(filepath=os.path.join(R, "repro", "blend", "flat_image_onepiece.blend")); flat.clear(); drop._guess_memo.clear()
            T = json.load(open(os.path.join(R, "repro", "blend", "flat_image_onepiece.json"))); T.update(normal=(0, -1, 0), size=1.0); d = defn("Part Arm")
            st = state(d, "arm", *ray(mid(T), T["normal"], T))
        else:
            T, d, st = go(case)
        s0, p0 = snapshot(), points()
        build(st, d)
        msg = drop.remove_last_built(); bpy.context.view_layer.update()
        s1, p1 = snapshot(), points()
        rec("remove_last_" + case, said=msg, not_restored={k: [(n, s0[k][n], s1[k].get(n)) for n in s0[k] if s0[k][n] != s1[k].get(n)][:4] if isinstance(s0[k], dict) else (s0[k], s1[k]) for k in diffs(s0, s1)}, drawing_moved_mm=worst(p0, p1) if case != "one_image" else None)


@guard("cancel_adjust")
def _():
    for case in ("base", "gp_base"):
        T, d, st = go(case); s0, p0 = snapshot(), points()
        A.begin_drop(bpy.context, st, d); A.move_anchor(0, "elbow", Vector(A.ADJ["parts"][0]["pos"]["elbow"]) + Vector((0.05, 0, 0))); A.end_session(bpy.context)
        rec("cancel_adjust_" + case, changed=diffs(s0, snapshot()), moved_mm=worst(p0, points()), handlers_left=len(drop._session_handles), highlights_left=len(drop._highlights))


@guard("piece_switched_off")
def _():
    T, d, st = go("base"); A.begin_drop(bpy.context, st, d); A.ADJ["objs"]["hand.L"] = False; A.apply_session(bpy.context); A.end_session(bpy.context)
    h = bpy.data.objects["hand.L"]; rec("piece_switched_off", hand_parent=h.parent.name if h.parent else None)


@guard("selected_only")
def _():
    T = open_case("base"); d = defn("Part Arm"); st = state(d, "arm", *ray(mid(T), T["normal"], T), allowed={"upper_arm.L"})
    build(st, d); rec("selected_only", selected=["upper_arm.L"], attached=[o.name for o in bpy.data.objects if o.parent])


@guard("second_arm")
def _():
    for case in ("base", "gp_base"):
        T, d, st = go(case); rep1, r1 = build(st, d); p1 = points()
        flat.clear() if False else None
        st2 = state(d, "arm", *ray(mid(T, "arm.R"), T["normal"], T)); e, L = errors(st2, T, "arm.R"); rep2, r2 = build(st2, d)
        d3 = defn("Part Leg"); st3 = state(d3, "leg", *ray(mid(T, "leg.L", "hip", "knee"), T["normal"], T)); rep3, r3 = build(st3, d3)
        rec("second_arm_" + case, armatures=[o.name for o in bpy.data.objects if o.type == 'ARMATURE'], sides=[b for r in (r1, r2, r3) for b in r.data.bones.keys() if b.startswith("fk_") and ("upper" in b or "thigh" in b)], second_error_mm=max(e.values()), moved_mm=worst(p1, points()))


@guard("rebuild_same_arm")
def _():
    T, d, st = go("base"); build(st, d); flat._scene_cache[0] = flat._scene_cache[0]
    st2 = state(d, "arm", *ray(mid(T), T["normal"], T)); A.begin_drop(bpy.context, st2, d); on = dict(A.ADJ["objs"]); par = bpy.context.window_manager.bfa_rig_adj_parent
    A.apply_session(bpy.context); A.end_session(bpy.context)
    rec("drop_again_on_built_arm", pieces_offered=on, parent_option=par, parents={n: bpy.data.objects[n].parent.name for n in ("upper_arm.L", "forearm.L", "hand.L")}, armatures=[o.name for o in bpy.data.objects if o.type == 'ARMATURE'])


@guard("posed_then_second")
def _():
    # the first arm is posed; a new hover must read the drawing where it is now
    for case in ("base", "gp_base"):
        T, d, st = go(case); rep, rig = build(st, d); set_ik(rig, 0); turn(rig, "fk_upper_arm.L", 35, T["normal"]); pp = points()
        k = next(k for k in pp if k.startswith("upper_arm.L")); q = Vector(pp[k].mean(axis=0))
        st2 = state(d, "arm", *ray(q, T["normal"], T))
        J = [p for _n, p, _s in st2["tube"]["joints"]] if (st2.get("tube") or {}).get("joints") else []
        c = Vector(np.concatenate([pp[k] for k in pp if k.startswith("hand.L")]).mean(axis=0))
        rec("hover_posed_arm_" + case, guess=(st2.get("guess") or {}).get("kind"), reason=st2.get("reason"), wrist_tip_middle_to_hand_mm=round(((J[2] + J[3]) / 2 - c).length * 1000) if J else None)


@guard("old_rig_still_drives")
def _():
    T, d, st = go("gp_weighted"); rep, rig = build(st, d); p0 = points(); set_ik(rig, 0); turn(rig, "fk_upper_arm.L", 30, T["normal"])
    a = points(); h = [k for k in a if k.startswith("upper_arm.L")][0]; rec("weighted_gp_new_rig", moved_mm=round(np.linalg.norm(a[h] - p0[h], axis=1).max() * 1000))
    o = bpy.data.objects["Old rig"]; turn(o, "old_upper_arm.L", 30, T["normal"]); b = points()
    rec("weighted_gp_old_rig_also_moves_it", moved_mm=round(np.linalg.norm(b[h] - a[h], axis=1).max() * 1000), modifiers=[m.name for m in bpy.data.objects["Character GP"].modifiers])


@guard("stale")
def _():
    T, d, st = go("gp_base"); ob = bpy.data.objects["Character GP"]; J0 = [p.copy() for _n, p, _s in st["tube"]["joints"]]
    for n in ("upper_arm.L", "forearm.L", "hand.L"):
        for s in ob.data.layers[n].frames[0].drawing.strokes:
            for p in s.points: p.position = Vector(p.position) + Vector((0.10, 0, 0))
    ob.data.update_tag(); bpy.context.view_layer.update()
    st = state(d, "arm", *ray(mid(T) + Vector((0.10, 0, 0)), T["normal"], T))
    J1 = [p for _n, p, _s in st["tube"]["joints"]] if st.get("flat") else None
    rec("drawing_edited_after_hover_gp", drawing_moved_mm=100, joints_moved_mm=round((J1[0] - J0[0]).length * 1000) if J1 else None, reason=st.get("reason"))
    T, d, st = go("base"); im = bpy.data.objects["upper_arm.L"].material_slots[0].material.node_tree.nodes["Image Texture"].image
    px = np.empty(len(im.pixels), np.float32); im.pixels.foreach_get(px); px[3::4] = 0; im.pixels.foreach_set(px); im.update()
    st = state(d, "arm", *ray(mid(T), T["normal"], T)); rec("picture_erased_after_hover", still_found=bool(st.get("flat")))


@guard("views")
def _():
    T = open_case("base"); d = defn("Part Arm"); p = mid(T)
    for nm, dr in (("5 deg", 5), ("20 deg", 20), ("44 deg", 44), ("46 deg", 46), ("60 deg", 60), ("back", 180)):
        a = math.radians(dr); v = Vector((math.sin(a), math.cos(a), 0)); st = state(d, "arm", p - v * 20, v); e, L = errors(st, T, "arm.L")
        rec("view_" + nm, guess=(st.get("guess") or {}).get("kind"), pieces=((st.get("guess") or {}).get("notes") or {}).get("pieces"), worst_mm=round(max(e.values())) if e else None, targets=len(st.get("targets") or []))


@guard("side_view_plane_sides")
def _():
    T, d, st = go("side_yz"); r = []
    for l in ("arm.L", "arm.R"):
        st = state(d, "arm", *ray(mid(T, l), T["normal"], T)); r.append((l, drop.side_of(st, None)))
    rec("side_names_on_YZ_plane", got=r)


@guard("spine")
def _():
    for case in ("base", "gp_base"):
        T = open_case(case); d = defn("Part Spine"); st = state(d, "spine", *ray(Vector((0, 0, 1.2)), T["normal"], T))
        rec("spine_" + case, kind=st["kind"], guess=(st.get("guess") or {}).get("kind"), reason=st.get("reason"), targets=st.get("targets"), joints=[[round(x, 2) for x in p] for _n, p, _s in ((st.get("tube") or {}).get("joints") or [])])


@guard("linked_copies")
def _():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(R, "repro", "blend", "flat_image_onepiece.blend")); flat.clear()
    T = json.load(open(os.path.join(R, "repro", "blend", "flat_image_onepiece.json"))); T.update(normal=(0, -1, 0), size=1.0); d = defn("Part Arm")
    a = bpy.data.objects["arm.L"]
    for n in ("upper_arm.R", "forearm.R", "hand.R"): bpy.data.objects.remove(bpy.data.objects[n])
    b = bpy.data.objects.new("arm.R", a.data); a.users_collection[0].objects.link(b); b.matrix_world = Matrix.Diagonal((-1, 1, 1, 1)) @ a.matrix_world; bpy.context.view_layer.update()
    st = state(d, "arm", *ray(mid(T), T["normal"], T)); build(st, d)
    v = len(b.data.vertices); st = state(d, "arm", *ray(Vector((-mid(T).x, 0, mid(T).z)), T["normal"], T)); e = None
    rep, r2 = build(st, d)
    p0 = points(); set_ik(r2, 0); n2 = [x for x in r2.pose.bones.keys() if x.startswith("fk_upper_arm")][0]; turn(r2, n2, 40, T["normal"]); p1 = points()
    r1 = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o != r2][0]
    rec("mirrored_linked_copy", other_arm_cut_too=v, groups_on_shared_mesh_R=[g.name for g in b.vertex_groups], right_moves_mm=round(np.linalg.norm(p1["arm.R"] - p0["arm.R"], axis=1).max() * 1000), left_moves_mm=round(np.linalg.norm(p1["arm.L"] - p0["arm.L"], axis=1).max() * 1000), right_bones=n2)


@guard("ik")
def _():
    for case in ("base", "side_straight", "gp_base", "ground_xy"):
        T, d, st = go(case, "arm.R"); rep, rig = build(st, d); set_ik(rig, 1); p0 = points(); n = np.array(T["normal"])
        pb = rig.pose.bones["ik_hand" + (".R" if "ik_hand.R" in rig.pose.bones else ".L")]; M = pb.matrix.copy(); up = Vector(T["up"])
        M.translation = rig.matrix_world.inverted() @ (rig.matrix_world @ M.translation + up * 0.2 + up.cross(Vector(T["normal"])) * 0.08); pb.matrix = M; bpy.context.view_layer.update(); p1 = points()
        rec("ik_" + case, moved_mm=worst(p0, p1), out_of_plane_mm=round(max(np.abs((p1[k] - p0[k]) @ n).max() for k in p0) * 1000, 2))
dump("defects%s.json" % (ARGS[0] if ARGS else ""), out)
