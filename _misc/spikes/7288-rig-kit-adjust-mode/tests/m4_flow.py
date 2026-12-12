# SPDX-License-Identifier: GPL-2.0-or-later
"""M4: the whole-character flow of round 4, headless, through the module's own release path (make_state + build_from_state): drop the spine on the
torso, an arm on each shoulder socket, a leg on each hip socket. One armature, five parts. Then: pose each control and see which vertices move,
validate the description, save for the reopen test. -- <subject light|heavy|female|male> [save name]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *
subject = args()[0]
save = args()[1] if len(args()) > 1 else None
S = SUBJECTS[subject]
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", S["blend"]))
drop.register(); ops.register()
body = bpy.data.objects[S["obj"]]
RF = {"light": "biped_light", "heavy": "biped_heavy", "female": "body_female_stylized", "male": "body_male_stylized"}[subject]
RR = json.load(open(os.path.join(W, "results", "ref_rigify_%s.json" % RF)))
OFF = Vector(RR["DEF-upper_arm.L"]["head"]) - refs(subject, body)["L"]["shoulder"]
g = lambda n, k="head": Vector(RR[n][k]) - OFF
pel, neck = g("DEF-spine"), g("DEF-spine.004")
focus = body.matrix_world @ Vector((0, 0, 0.9))
view = HV.MatView("front", focus, True)
D = {n: drop.read_definition_from_file(os.path.join(W, "bfa_rigging", "parts.blend"), n) for n in ("Part Spine", "Part Arm", "Part Leg")}
res = dict(subject=subject, steps=[])
PROXY_FORCE = os.environ.get("BFA_FORCE_BIND")
if PROXY_FORCE:
    drop.FORCE_BIND = PROXY_FORCE


def drop_at(label, part, variant, point, **kw):
    dg = bpy.context.evaluated_depsgraph_get()
    o, d = view.ray_at(view.project(point))
    t0 = time.perf_counter()
    st = drop.make_state(dg, bpy.context.scene, D[part], variant, o, d, **kw)
    rec = dict(label=label, kind=st["kind"], reason=st["reason"], socket_seed_reason=st.get("socket_seed_reason"), finder=st["tube"].get("finder"), target=st.get("target"), search_ms=round((time.perf_counter() - t0) * 1000, 1),
               socket=(st["sockets"][st["socket_index"]]["label"] if st.get("socket_index") is not None else None),
               attach=(None if not st.get("attach") else {k: v for k, v in st["attach"].items() if k in ("kind", "bone", "rig", "dist")}))
    if st["kind"] == "ok":
        t0 = time.perf_counter()
        try:
            rep = drop.build_from_state(bpy.context, st, D[part])
            rec.update(built=True, build_ms=round((time.perf_counter() - t0) * 1000, 1), bones=len(rep["bones"]), bind=(rep.get("bind") or {}).get("mode"), attach_text=rep.get("attach"),
                       joints={n: [round(v, 3) for v in p] for n, p, _s in st["tube"]["joints"]})
        except Exception as ex:
            import traceback
            rec.update(built=False, error=repr(ex), tb=traceback.format_exc()[-600:])
    else:
        rec.update(built=False)
    res["steps"].append(rec)
    print("STEP", json.dumps({k: v for k, v in rec.items() if k not in ("joints", "tb")}, default=str)[:600])
    if rec.get("tb"): print(rec["tb"])
    return st, rec


drop_at("spine", "Part Spine", "spine", pel * 0.35 + neck * 0.65)
rig = bpy.data.objects.get(body.name + " Rig")
res["rig_after_spine"] = rig is not None
if rig is not None:
    dg = bpy.context.evaluated_depsgraph_get()
    socks = {s["bone"]: s for s in drop.find_sockets(bpy.context.scene, "limb_root,leg_root,head_root")}
    res["sockets"] = {k: [round(v, 3) for v in s["pos"]] for k, s in socks.items()}
    for side in ("L", "R"):
        sb = "SOCK-shoulder.%s" % side
        if sb in socks:
            drop_at("arm." + side, "Part Arm", "arm", socks[sb]["pos"], max_radius=0.12)
    for side in ("L", "R"):
        sb = "SOCK-hip.%s" % side
        if sb in socks:
            drop_at("leg." + side, "Part Leg", "leg", socks[sb]["pos"], max_radius=0.12)
# checks
rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE']
res["armatures"] = [o.name for o in rigs]
if rig is not None:
    v = validate(rig)
    res["validate"] = dict(errors=v["errors"], parts=v["parts"], controls=v["controls"])
    res["bones"] = len(rig.data.bones)
    res["armature_modifiers_on_mesh"] = [(m.name, m.object.name if m.object else None) for m in body.modifiers if m.type == 'ARMATURE']
    mesh = body
    base = HV  # noqa
    # pose tests: each IK control moves by `move`; near vertices (within 8 cm of the part's deform bones) must follow, far ones (over 30 cm) must stay
    def coords():
        ev = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); c = [mesh.matrix_world @ v.co for v in me.vertices]; ev.to_mesh_clear(); return c
    def pose_test(label, bone, move=None, rot=None, defs=None, near=0.08, far=0.30, legs_below_z=None):
        pb = rig.pose.bones
        c0 = coords()
        segs = [(rig.matrix_world @ rig.data.bones[n].head_local, rig.matrix_world @ rig.data.bones[n].tail_local) for n in defs]
        dist = [min(seg_dist(p, a, b) for a, b in segs) for p in c0]
        if move is not None:
            pb[bone].location = Vector(pb[bone].location) + (pb[bone].matrix.to_3x3().inverted() @ rig.matrix_world.to_3x3().inverted() @ move)
        if rot is not None:
            pb[bone].rotation_mode = 'XYZ'; pb[bone].rotation_euler = rot
        rig.update_tag(); bpy.context.view_layer.update()
        c1 = coords()
        mv = [(c1[i] - c0[i]).length * 1000 for i in range(len(c0))]
        nr = [mv[i] for i in range(len(c0)) if dist[i] <= near]; fr = [mv[i] for i in range(len(c0)) if dist[i] >= far]
        pb[bone].location = (0, 0, 0); pb[bone].rotation_euler = (0, 0, 0)
        rig.update_tag(); bpy.context.view_layer.update()
        legs = [mv[i] for i in range(len(c0)) if legs_below_z is not None and c0[i].z < legs_below_z * (1.0)]
        out = dict(label=label, legs_below_z=legs_below_z, legs_vertices=len(legs), legs_moved_over_1mm=sum(1 for x in legs if x > 1.0), near_vertices=len(nr), near_moved_over_5mm=sum(1 for x in nr if x > 5.0), near_max_mm=round(max(nr), 1) if nr else None,
                   far_vertices=len(fr), far_moved_over_1mm=sum(1 for x in fr if x > 1.0), far_max_mm=round(max(fr), 1) if fr else 0.0)
        res.setdefault("pose", []).append(out); print("POSE", json.dumps(out))
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    for side in ("L", "R"):
        if "ik_hand." + side in rig.pose.bones:
            pose_test("ik_hand." + side, "ik_hand." + side, move=Vector((0.0, -0.15, 0.15)), defs=["DEF-upper_arm." + side, "DEF-forearm." + side, "DEF-hand." + side])
        if "ik_foot." + side in rig.pose.bones:
            pose_test("ik_foot." + side, "ik_foot." + side, move=Vector((0.0, -0.15, 0.12)), defs=["DEF-thigh." + side, "DEF-shin." + side, "DEF-foot." + side])
    if "spine_1" in rig.pose.bones:
        pose_test("spine_1 turn", "spine_1", rot=(0.35, 0.0, 0.0), defs=["spine_1", "spine_2", "spine_chest"], near=0.12, far=0.5, legs_below_z=0.7)
    bpy.ops.object.mode_set(mode='OBJECT')
if save:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(W, "tmp", save + ".blend"), compress=True, copy=True)
    res["saved"] = save
res["text_blocks"] = len(bpy.data.texts)
write_json("m4_flow_%s%s.json" % (subject, "_" + PROXY_FORCE if PROXY_FORCE else ""), res)
print("M4", subject, "armatures", res["armatures"], "parts", res.get("validate", {}).get("parts"), "errors", len(res.get("validate", {}).get("errors", [])), "bones", res.get("bones"))
