# SPDX-License-Identifier: GPL-2.0-or-later
"""M2: build on release, headless, through the module's own release path (make_state + build_from_state).
 -- <case> [variant] [save name]
  socket        torso_socket.blend: drop on the right shoulder socket (front ortho view), build into the stand's armature
  socket_free   torso_socket.blend: a socket with no mesh under the cursor (the body is hidden from the ray): default proportions, socket direction
  light         mesh__biped_light.blend: left upper arm, bare mesh, new armature
  female        mesh__body_female_stylized.blend: left upper arm
  sculpt3k / sculpt198k   Arm-Sculpt-CC0.blend
Writes results/m2_<case>_<variant>.json; with a save name also tmp/<name>.blend (re-opened by m2b_reopen.py in plain Blender)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *

A = args()
case = A[0]
variant = A[1] if len(A) > 1 else "arm"
save = A[2] if len(A) > 2 else None
res = dict(case=case, variant=variant, program=bpy.app.version_string)
FILES = dict(socket="torso_socket.blend", socket_free="torso_socket.blend", light="mesh__biped_light.blend", female="mesh__body_female_stylized.blend",
             sculpt3k="Arm-Sculpt-CC0.blend", sculpt198k="Arm-Sculpt-CC0.blend")
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", FILES[case]))
drop.register()
ops.register()
defn = definition()
dg = bpy.context.evaluated_depsgraph_get()
objs0 = sorted(o.name for o in bpy.data.objects)
res["asset_left_in_data"] = [o.name for o in bpy.data.objects if o.name.startswith("Part")]


def back_share(rig, suf, frac=0.35):
    """IK hand moved toward the shoulder; the elbow's displacement perpendicular to the shoulder-wrist line, in the body's terms (+Y = back)."""
    pb = rig.pose.bones
    sh, wr = rig.data.bones["DEF-upper_arm" + suf].head_local, rig.data.bones["DEF-hand" + suf].head_local
    el0 = rig.data.bones["DEF-forearm" + suf].head_local.copy()
    a = (wr - sh).normalized()
    IKH = pb["ik_hand" + suf]
    M0 = IKH.matrix.copy()
    IKH.matrix = Matrix.Translation((sh - wr) * frac) @ M0
    rig.update_tag(); bpy.context.view_layer.update()
    el1 = pb["DEF-forearm" + suf].head.copy()
    IKH.matrix = M0
    rig.update_tag(); bpy.context.view_layer.update()
    v = el1 - el0
    p = v - a * v.dot(a)
    pw = (rig.matrix_world.to_3x3().normalized() @ p).normalized()
    return dict(backward_component=round(pw.y, 3), perp_mm=round(p.length * 1000, 1))


def joint_err(rig, suf, J):
    M = rig.matrix_world
    return {k: round((M @ rig.data.bones[n + suf].head_local - J[k]).length * 1000, 1) for k, n in zip(("shoulder", "elbow", "wrist"), ("DEF-upper_arm", "DEF-forearm", "DEF-hand"))}


def finish(rep=None, body=None, rig=None, suf=None, J=None):
    res["new_objects"] = sorted(set(o.name for o in bpy.data.objects) - set(objs0))
    res["part_asset_in_data"] = [o.name for o in bpy.data.objects if o.name.startswith("Part")] + [a.name for a in bpy.data.armatures if a.name.startswith("Part")]
    res["text_blocks"] = len(bpy.data.texts)
    if save:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(W, "tmp", save + ".blend"), compress=True, copy=True)
        res["saved"] = save
    write_json("m2_%s_%s.json" % (case, variant), res)
    print("M2", case, variant, json.dumps(res, default=str)[:2500])


if case in ("socket", "socket_free"):
    rig = bpy.data.objects["Arm"]; body = bpy.data.objects["BIPED Light"]
    R = refs("light", body)["R"]
    socks = drop.find_sockets(bpy.context.scene, defn["plug"])
    sock = [s for s in socks if s["bone"] == "spine_3"][0]
    if case == "socket_free":
        # the socket's own direction for the free build (the stand's spine socket points up; an arm goes out to the side)
        rig.data.bones["spine_3"]["bfa_rig_socket_dir"] = [-1.0, 0.0, 0.0]
        body.hide_viewport = True
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
    view = HV.MatView("front", body.matrix_world @ Vector((0, 0, 0.9)), False)
    o, d = view.ray_at(view.project(sock["pos"]))
    W0 = weights(body)
    nb0 = len(rig.data.bones)
    t0 = time.perf_counter()
    st, rep = release_ray(o, d, defn, variant)
    res["release_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    res["state"] = dict(kind=st["kind"], reason=st.get("reason"), socket=(st["sockets"][st["socket_index"]]["label"] if st.get("socket_index") is not None else None),
                        finder=st["tube"].get("finder"), search_ms=round(st["tube"].get("ms", 0), 1), joints=[(n, [round(c, 4) for c in p]) for n, p, _s in st["tube"]["joints"]])
    if rep is None:
        finish(); sys.exit(0)
    suf = rep["suffix"]
    res["report"] = {k: rep[k] for k in rep if k not in ("bones",)}
    res["bones_added"] = len(rig.data.bones) - nb0
    if variant == "arm":
        res["joint_err_mm"] = joint_err(rig, suf, R)
        res["ik_bend"] = back_share(rig, suf)
    if case == "socket_free":
        sh = rig.matrix_world @ rig.data.bones["DEF-upper_arm" + suf].head_local
        wr = rig.matrix_world @ rig.data.bones["DEF-hand" + suf].head_local
        res["free_build"] = dict(root_to_socket_mm=round((sh - sock["pos"]).length * 1000, 2), direction=[round(c, 3) for c in (wr - sh).normalized()], length_m=round((wr - sh).length, 3))
    W1 = weights(body)
    res["old_group_weight_changes_over_1e-5"] = sum(1 for x in weight_diff(W0, W1, ignore=rep["deform_bones"]) if x > 1e-5)
    res["validate"] = validate(rig)["errors"]
    if variant == "arm":
        res["ops_7179"] = run_7179(rig, suf)
        res["far_motion"] = far_motion(body, rig, rep["deform_bones"])
    bpy.ops.object.mode_set(mode='OBJECT')
    finish()
elif case in ("light", "female"):
    body = bpy.data.objects[SUBJECTS[case]["obj"]]
    R = refs(case, body)
    for side in "LR":
        J = R[side]
        aim = (J["shoulder"] + J["elbow"]) / 2
        view = HV.MatView("front", body.matrix_world @ Vector((0, 0, 0.9)), False)
        o, d = view.ray_at(view.project(aim))
        t0 = time.perf_counter()
        st, rep = release_ray(o, d, defn, variant)
        key = "side_" + side
        res[key] = dict(release_ms=round((time.perf_counter() - t0) * 1000, 1), kind=st["kind"], reason=st.get("reason"), search_ms=round(st["tube"].get("ms", 0), 1), hinted=st["tube"].get("hinted"))
        if rep is None:
            continue
        rig = bpy.data.objects[rep["armature"]]
        suf = rep["suffix"]
        if variant == "arm":
            res[key]["joint_err_mm"] = joint_err(rig, suf, J)
            res[key]["ik_bend"] = back_share(rig, suf)
            res[key]["far_motion"] = far_motion(body, rig, rep["deform_bones"])
            res[key]["ops_7179"] = run_7179(rig, suf)
            res[key]["validate"] = validate(rig)["errors"]
        bpy.ops.object.mode_set(mode='OBJECT')
        res[key]["bind"] = rep.get("bind")
        if side == "L":
            drop.remove_last_built()           # the right arm is built on a fresh armature too (the mesh is unbound again)
    finish()
elif case in ("sculpt3k", "sculpt198k"):
    name = "Mirrored skin modifier mesh__0.001" if case == "sculpt3k" else "Mirrored skin modifier mesh.001__0.001"
    body = bpy.data.objects[name]
    other = [o for o in bpy.data.objects if o.type == 'MESH' and o != body]
    for o in other:
        o.hide_viewport = True
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    co = [body.matrix_world @ v.co for v in body.data.vertices]
    lo = Vector(map(min, *[tuple(w) for w in co])); hi = Vector(map(max, *[tuple(w) for w in co]))
    c = (lo + hi) / 2            # the bounding-box centre lies in the air beside the arm: the nearest surface vertex is the aim (as in the live test)
    p = min(co, key=lambda w: (w - c).length)
    view = HV.MatView("front", c, False)
    o, d = view.ray_at(view.project(p))
    t0 = time.perf_counter()
    st, rep = release_ray(o, d, defn, variant, max_radius=0.3)
    res["release_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    res["state"] = dict(kind=st["kind"], reason=st.get("reason"), search_ms=round(st["tube"].get("ms", 0), 1), patch=st["tube"].get("patch_verts"))
    if rep is not None:
        res["report"] = {k: rep[k] for k in rep if k not in ("bones",)}
        dg = bpy.context.evaluated_depsgraph_get()
        rig = bpy.data.objects[rep["armature"]]
        J = {n: p_ for n, p_, _s in st["tube"]["joints"]}
        res["joints_inside_mesh"] = {n: inside(dg, body, p_) for n, p_ in J.items()}
        res["joints_inside_mesh_union"] = {n: inside_union(dg, body, p_) for n, p_ in J.items()}          # round 4: the parity test calls the overlap of two shells "outside"
        res["deform_heads_inside"] = {b: inside(dg, body, rig.matrix_world @ rig.data.bones[b].head_local) for b in rep["deform_bones"][:3]}
        res["deform_heads_inside_union"] = {b: inside_union(dg, body, rig.matrix_world @ rig.data.bones[b].head_local) for b in rep["deform_bones"]}
        res["validate"] = validate(rig)["errors"]
        bpy.ops.object.mode_set(mode='OBJECT')
        # which vertices follow the part: weighted vertices against the patch and the mesh
        W1 = weights(body)
        nw = [i for i, w in enumerate(W1) if not any(v > 1e-4 for v in w.values())]
        co = [body.matrix_world @ v.co for v in body.data.vertices]
        res["weights"] = dict(vertices=len(co), unweighted=len(nw), patch=int(st["tube"]["acc"].sum()) if st["tube"].get("acc") is not None else None, patch_real=int(st["_prep"]["region"].sum()) if st["_prep"]["region"] is not None else None, proxy=st["tube"].get("proxy"),
                              unweighted_bbox_m=[[round(min(co[i][k] for i in nw), 2) for k in range(3)], [round(max(co[i][k] for i in nw), 2) for k in range(3)]] if nw else None,
                              patch_bbox_m=[[round(min(co[i][k] for i in range(len(co)) if st["_prep"]["region"][i]), 2) for k in range(3)], [round(max(co[i][k] for i in range(len(co)) if st["_prep"]["region"][i]), 2) for k in range(3)]])
    finish()
