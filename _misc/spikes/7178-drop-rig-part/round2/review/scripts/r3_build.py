"""R3: build on release through the module's own release path (make_state + build_from_state), headless, with the review's checks.
  -- <case> [options]
  socket <view front_ortho|turn30_p25|high_p5> <variant> [save]   torso_socket.blend: drop on the right shoulder socket
  miss                                                             torso_socket.blend: drop on the right forearm, away from the socket
  pose_mode                                                        torso_socket.blend: the stand's armature in Pose Mode when dropping
  bare2 [save]                                                     mesh__biped_light: drop on the left forearm, then on the right forearm
  apose                                                            female A-posed body: drop on the upper arm
  sculpt <3k|198k> [save]                                          sculpt arm file, both meshes visible
  fail                                                             a builder error during the release: what is left behind
  undo                                                             torso_socket.blend: the build as an undo step, then ed.undo"""
import sys, os, time, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_build import *

A = args()
case = A[0]
res = dict(case=case, args=A, program=bpy.app.version_string)
defn = definition()
res["asset_left_in_data"] = [o.name for o in bpy.data.objects if o.name.startswith("Part")] + [a.name for a in bpy.data.armatures if a.name.startswith("Part")]
objs0 = sorted(o.name for o in bpy.data.objects)
REF = lambda s: json.load(open(os.path.join(RV, "tmp", "refs_%s.json" % s)))


def finish(save=None):
    res["new_objects"] = sorted(set(o.name for o in bpy.data.objects) - set(objs0))
    res["objects_after"] = sorted(o.name for o in bpy.data.objects)
    res["part_asset_in_data"] = [o.name for o in bpy.data.objects if o.name.startswith("Part")] + [a.name for a in bpy.data.armatures if a.name.startswith("Part")]
    res["text_blocks"] = len(bpy.data.texts)
    if save:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(RV, "tmp", save), compress=True, copy=True)
        res["saved"] = save
    write_json("r3_%s.json" % "_".join(A[:3]).replace(".blend", ""), res)
    print("R3", case, json.dumps(res, default=str)[:3000])


def joints_err(rig, suf, J, names=("DEF-upper_arm", "DEF-forearm", "DEF-hand")):
    M = rig.matrix_world
    return {k: round((M @ rig.data.bones[n + suf].head_local - J[k]).length * 1000, 1) for k, n in zip(("shoulder", "elbow", "wrist"), names)}


if case in ("socket", "miss", "pose_mode", "undo"):
    rig = bpy.data.objects["Arm"]
    body = bpy.data.objects["BIPED Light"]
    R = REF("biped_light")
    MB = body.matrix_world
    JR = {k: MB @ Vector(v) for k, v in R["R"].items() if v}
    JL = {k: MB @ Vector(v) for k, v in R["L"].items() if v}
    res["stand"] = dict(body_parent=body.parent.name if body.parent else None, modifiers=[(m.type, m.object.name if getattr(m, "object", None) else None) for m in body.modifiers],
                        groups=len(body.vertex_groups), bones=len(rig.data.bones), parts=validate(rig)["parts"], vertices=len(body.data.vertices))
    socks = drop.find_sockets(bpy.context.scene, defn["plug"])
    sock = [s for s in socks if s["bone"] == "spine_3"][0]
    res["socket_vs_mirrored_left_shoulder_mm"] = round((sock["pos"] - Vector((-JL["shoulder"].x, JL["shoulder"].y, JL["shoulder"].z))).length * 1000, 3)
    res["socket_vs_rigify_right_shoulder_mm"] = round((sock["pos"] - JR["shoulder"]).length * 1000, 3)
    res["stand_valid_before"] = validate(rig)
    W0 = weights(body)
    target = MB @ Vector((0, 0, 0.9))
    if case == "socket":
        view, variant = A[1], A[2]
        cam = {"front_ortho": PixCam(target, 0, 0, "ortho"), "turn30_p25": PixCam(target, -30, 0, "persp", 2.5), "high_p5": PixCam(target, 0, 30, "persp", 5.0)}[view]
        px = cam.px_of(sock["pos"])
    elif case == "miss":
        variant = "arm"
        cam = PixCam(target, 0, 0, "ortho")
        px = cam.px_of((JR["elbow"] + JR["wrist"]) / 2)
    elif case == "pose_mode":
        variant = "arm"
        cam = PixCam(target, 0, 0, "ortho")
        px = cam.px_of(sock["pos"])
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode='POSE')
        res["mode_before"] = bpy.context.mode
    if case == "undo":
        cam = PixCam(target, 0, 0, "ortho")
        o, d = cam.ray_px(*cam.px_of(sock["pos"]))
        st = drop.make_state(bpy.context.evaluated_depsgraph_get(), bpy.context.scene, defn, "arm", o, d)
        drop.register()
        drop._state_for_exec.update(state=st, defn=defn)
        bpy.ops.ed.undo_push(message="before the drop")
        nb0, ng0 = len(rig.data.bones), len(body.vertex_groups)
        r = bpy.ops.bfa_rig.build_state('EXEC_DEFAULT', True) if hasattr(bpy.ops.bfa_rig, "build_state") else None
        rig = bpy.data.objects["Arm"]; body = bpy.data.objects["BIPED Light"]
        nb1, ng1 = len(rig.data.bones), len(body.vertex_groups)
        W1 = weights(body)
        w = bpy.context.window_manager.windows[0]
        with bpy.context.temp_override(window=w, screen=w.screen):
            res["undo_poll"] = bpy.ops.ed.undo.poll()
            bpy.ops.ed.undo()
        rig = bpy.data.objects["Arm"]; body = bpy.data.objects["BIPED Light"]
        W2 = weights(body)
        res["undo"] = dict(op_result=list(r) if r else None, bones=[nb0, nb1, len(rig.data.bones)], groups=[ng0, ng1, len(body.vertex_groups)],
                           weights_changed_by_build=sum(1 for x in weight_diff(W0, W1) if x > 1e-5), weights_differ_after_undo=sum(1 for x in weight_diff(W0, W2) if x > 1e-6),
                           collections=sorted(c.name for c in rig.data.collections_all), objects=sorted(o.name for o in bpy.data.objects),
                           last_built_still_set=bool(drop.LAST_BUILT))
        with bpy.context.temp_override(window=w, screen=w.screen):
            bpy.ops.ed.redo()
        rig = bpy.data.objects["Arm"]
        res["redo_bones"] = len(rig.data.bones)
        finish()
        sys.exit(0)
    t0 = time.perf_counter()
    try:
        st, rep = release(px, cam, defn, variant)
    except Exception as ex:
        res["error"] = traceback.format_exc()
        res["mode_after"] = bpy.context.mode
        finish(); sys.exit(0)
    res["release_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    res["state"] = dict(kind=st["kind"], reason=st.get("reason"), socket=(st["sockets"][st["socket_index"]]["label"] if st.get("socket_index") is not None else None),
                        tube_ms=round(st["tube"]["ms"], 1), casts=st["tube"]["casts"], joints=[(n, list(p)) for n, p, _s in st["tube"]["joints"]])
    if rep is None:
        finish(); sys.exit(0)
    res["mode_after"] = bpy.context.mode
    res["report"] = {k: rep[k] for k in rep if k not in ("bones",)}
    built = bpy.data.objects[rep["armature"]]
    suf = rep["suffix"]
    res["armature_built_into"] = rep["armature"]
    res["body_after"] = dict(parent=body.parent.name if body.parent else None, modifiers=[(m.type, m.object.name if getattr(m, "object", None) else None) for m in body.modifiers])
    W1 = weights(body)
    new_groups = rep["deform_bones"]
    ch_old = weight_diff(W0, W1, ignore=new_groups)
    segs = [(built.matrix_world @ built.data.bones[n].head_local, built.matrix_world @ built.data.bones[n].tail_local) for n in new_groups]
    co = [MB @ v.co for v in body.data.vertices]
    dist = [min(seg_dist(p, a, b) for a, b in segs) for p in co]
    sums0 = [sum(w.values()) for w in W0]; sums1 = [sum(w.values()) for w in W1]
    left_groups = [g for g in ("DEF-upper_arm.L", "DEF-forearm.L", "DEF-hand.L", "DEF-upper_arm.twist.L", "DEF-forearm.twist.L")]
    res["weights"] = dict(vertices=len(W0), old_groups_changed=sum(1 for x in ch_old if x > 1e-5),
                          old_changed_farther_than_10cm=sum(1 for x, dd in zip(ch_old, dist) if x > 1e-5 and dd > 0.10),
                          max_change_farther_than_10cm=round(max([x for x, dd in zip(ch_old, dist) if dd > 0.10], default=0.0), 6),
                          vertices_with_new_weights=sum(1 for w in W1 if any(g in w for g in new_groups)),
                          new_weights_farther_than_15cm=sum(1 for w, dd in zip(W1, dist) if dd > 0.15 and any(g in w for g in new_groups)),
                          left_arm_weights_changed=sum(1 for a, b in zip(W0, W1) if any(abs(a.get(g, 0) - b.get(g, 0)) > 1e-5 for g in left_groups)),
                          sum_changed_over_1e3=sum(1 for a, b in zip(sums0, sums1) if abs(a - b) > 1e-3),
                          sum_range_after=[round(min(sums1), 4), round(max(sums1), 4)], sum_range_before=[round(min(sums0), 4), round(max(sums0), 4)])
    if variant == "arm" or case != "socket":
        res["deform_head_error_vs_rigify_right_mm"] = joints_err(built, suf, JR)
        res["planned_vs_rigify_right_mm"] = {k: round((Vector(p) - JR[k2]).length * 1000, 1) for (k, p), k2 in zip(res["state"]["joints"][:3], ("shoulder", "elbow", "wrist"))}
    res["parents_of_root_bones"] = {b: built.data.bones[b].parent.name if built.data.bones[b].parent else None for b in rep["bones"]
                                    if built.data.bones[b].parent is None or built.data.bones[b].parent.name not in rep["bones"]}
    res["description"] = validate(built)
    if variant == "arm":
        res["ik_bend_new_arm"] = ik_bend(built, suf)
        if suf == ".R" and "ik_hand.L" in built.pose.bones:
            res["ik_bend_left_arm_of_stand"] = ik_bend(built, ".L")
        res["ops_7179"] = run_7179(built, suf)
    else:
        jn = [q for _n, q, _s in st["tube"]["joints"]]
        res["chain_joint_spacing_m"] = [round((b - a).length, 3) for a, b in zip(jn, jn[1:])]
        res["chain_bends"] = st["tube"]["bends"]
    if case == "miss":
        res["far_motion"] = far_motion(body, built, new_groups)
        res["remove_last"] = drop.remove_last_built()
        res["body_after_remove"] = dict(parent=body.parent.name if body.parent else None, modifiers=[(m.type, m.object.name if getattr(m, "object", None) else None) for m in body.modifiers])
        W2 = weights(body)
        res["weights_differ_after_remove"] = sum(1 for x in weight_diff(W0, W2) if x > 1e-5)
        bpy.context.view_layer.update()
        res["body_world_moved_mm"] = round((body.matrix_world.translation - MB.translation).length * 1000, 3)
    finish(A[3] if len(A) > 3 else None)

elif case == "bare2":
    body = bpy.data.objects["BIPED Light"]
    R = REF("biped_light"); MB = body.matrix_world
    J = {s: {k: MB @ Vector(v) for k, v in R[s].items() if v} for s in "LR"}
    cam = PixCam(MB @ Vector((0, 0, 0.9)), 0, 0, "ortho")
    out = []
    for s in "LR":
        try:
            st, rep = release(cam.px_of((J[s]["elbow"] + J[s]["wrist"]) / 2), cam, defn)
        except Exception as ex:
            out.append(dict(side=s, raised=str(ex))); continue
        if rep is None:
            out.append(dict(side=s, built=False, kind=st["kind"], reason=st.get("reason"))); continue
        built = bpy.data.objects[rep["armature"]]
        out.append(dict(side=s, armature=rep["armature"], suffix=rep["suffix"], new_armature=rep["new_armature"], bind=rep.get("bind"),
                        deform_error_mm=joints_err(built, rep["suffix"], J[s]), description=validate(built)))
    res["drops"] = out
    res["body"] = dict(parent=body.parent.name if body.parent else None, modifiers=[(m.type, m.object.name if getattr(m, "object", None) else None) for m in body.modifiers],
                       groups=sorted(g.name for g in body.vertex_groups))
    W = weights(body)
    lg = [g for g in W[0].keys()]
    res["vertices_with_weights_from_both_rigs"] = sum(1 for w in W if any(k.endswith(".L") for k in w) and any(k.endswith(".R") for k in w))
    res["legs_vertices_weighted_to_arm_bones"] = sum(1 for v, w in zip(body.data.vertices, W) if v.co.z < 0.8 and w)
    res["legs_vertices"] = sum(1 for v in body.data.vertices if v.co.z < 0.8)
    for o in out:
        if "armature" not in o:
            continue
        rig = bpy.data.objects[o["armature"]]
        o["far_motion"] = far_motion(body, rig, [n for n in rig.data.bones.keys() if n.startswith("DEF-")])
    finish(A[1] if len(A) > 1 else None)

elif case == "apose":
    body = bpy.data.objects["GEO-body_female_stylized"]
    R = REF("body_female_stylized"); MB = body.matrix_world
    J = {k: MB @ Vector(v) for k, v in R["L"].items() if v}
    cam = PixCam(MB @ Vector((0, 0, 0.85)), 0, 0, "persp", 5.0)
    t0 = time.perf_counter()
    st, rep = release(cam.px_of((J["shoulder"] + J["elbow"]) / 2), cam, defn)
    res["release_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    res["state"] = dict(kind=st["kind"], reason=st.get("reason"))
    if rep:
        built = bpy.data.objects[rep["armature"]]
        res["report"] = {k: rep[k] for k in rep if k != "bones"}
        res["deform_head_error_mm"] = joints_err(built, rep["suffix"], J)
        res["description"] = validate(built)
        res["far_motion"] = far_motion(body, built, rep["deform_bones"])
        res["ik_bend"] = ik_bend(built, rep["suffix"])
    finish()

elif case == "sculpt":
    which = A[1]
    nm = {"3k": "Mirrored skin modifier mesh__0.001", "198k": "Mirrored skin modifier mesh.001__0.001"}[which]
    body = bpy.data.objects[nm]
    res["visible_meshes"] = [o.name for o in bpy.data.objects if o.type == 'MESH' and o.visible_get()]
    dg = bpy.context.evaluated_depsgraph_get()
    import placement
    ax, length, corners = placement.longest_axis(dg, body)
    c = sum(corners, Vector()) / 8
    cam = PixCam(c, 0, 89.9, "persp", 3.0)        # from above, the arm lies along Y
    defn_r = defn
    t0 = time.perf_counter()
    st, rep = release(cam.px_of(c), cam, defn, max_radius=0.2)
    res["release_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    res["state"] = dict(kind=st["kind"], reason=st.get("reason"), body=st["tube"]["obj"].name if st["tube"].get("obj") else None,
                        tube_ms=round(st["tube"]["ms"], 1), length=st["tube"].get("length"), root_end=st["tube"].get("root_end"), bends=st["tube"].get("bends"))
    if rep:
        built = bpy.data.objects[rep["armature"]]
        res["report"] = {k: rep[k] for k in rep if k != "bones"}
        M = built.matrix_world
        res["deform_heads_inside"] = {n: inside(bpy.context.evaluated_depsgraph_get(), body, M @ built.data.bones[n].head_local) for n in rep["deform_bones"]}
        res["description"] = validate(built)
        res["ops_7179"] = run_7179(built, rep["suffix"])
        res["ik_bend"] = ik_bend(built, rep["suffix"])
        res["other_mesh_modifiers"] = [(o.name, [m.type for m in o.modifiers]) for o in bpy.data.objects if o.type == 'MESH' and o is not body]
    finish(A[2] if len(A) > 2 else None)

elif case == "fail":
    body = bpy.data.objects["BIPED Light"]
    R = REF("biped_light"); MB = body.matrix_world
    J = {k: MB @ Vector(v) for k, v in R["L"].items() if v}
    cam = PixCam(MB @ Vector((0, 0, 0.9)), 0, 0, "ortho")
    o, d = cam.ray_px(*cam.px_of((J["elbow"] + J["wrist"]) / 2))
    st = drop.make_state(bpy.context.evaluated_depsgraph_get(), bpy.context.scene, defn, "arm", o, d)
    st["variant"] = "chain2"         # a recipe whose landmarks the planned joints do not hold: the builder raises
    try:
        drop.build_from_state(bpy.context, st, defn)
        res["raised"] = False
    except Exception as ex:
        res["raised"] = "%s: %s" % (type(ex).__name__, ex)
    res["mode_after"] = bpy.context.mode
    res["armatures_after"] = [(a.name, len(a.bones), a.users) for a in bpy.data.armatures]
    finish()

elif case == "parent_restore":
    body = bpy.data.objects["BIPED Light"]
    holder = bpy.data.objects.new("Holder", None)
    bpy.context.scene.collection.objects.link(holder)
    holder.location = (0.5, 0.0, 0.0)
    bpy.context.view_layer.update()
    mw0 = body.matrix_world.copy()
    body.parent = holder
    body.matrix_parent_inverse = holder.matrix_world.inverted()
    bpy.context.view_layer.update()
    objs0[:] = sorted(o.name for o in bpy.data.objects)
    R = REF("biped_light"); MB = body.matrix_world
    J = {k: MB @ Vector(v) for k, v in R["L"].items() if v}
    cam = PixCam(MB @ Vector((0, 0, 0.9)), 0, 0, "ortho")
    st, rep = release(cam.px_of((J["elbow"] + J["wrist"]) / 2), cam, defn)
    res["parent_after_build"] = body.parent.name if body.parent else None
    res["remove"] = drop.remove_last_built()
    bpy.context.view_layer.update()
    res["parent_after_remove"] = body.parent.name if body.parent else None
    res["world_moved_mm"] = round((body.matrix_world.translation - mw0.translation).length * 1000, 3)
    holder.location = (0.5, 0.3, 0.0)
    bpy.context.view_layer.update()
    res["follows_holder_after_remove"] = round((body.matrix_world.translation - mw0.translation).length * 1000, 1)
    finish()
