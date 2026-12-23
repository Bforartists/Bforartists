# SPDX-License-Identifier: GPL-2.0-or-later
"""C: attaching flat targets to the built arm and posing it in the plane. For each case: does each piece follow its bone, does the depth stay, does the drawing order
stay. The posed file is saved for plain_check.py (reopen in plain Blender). -> results/c_attach.json, results/posed_<case>.blend / .json"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flatlib import *
from mathutils import Matrix
from bfa_rigging import drop, adjust as A, flat, build as B
ensure_addon()

CASES = [("image", "flat_image", "auto"), ("mesh", "flat_mesh", "auto"), ("image_onepiece", "flat_image_onepiece", "auto"), ("mesh_onepiece", "flat_mesh_onepiece", "auto"),
         ("gp_layer_parent", "flat_gp", "auto"), ("gp_weights_per_layer", "flat_gp", "weights"), ("gp_onearm", "flat_gp_onearm", "auto"), ("gp_onepiece", "flat_gp_onepiece", "auto")]


def world_points(names):
    """{key: [world points]}: meshes by object name, Grease Pencil by layer name"""
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    for ob in bpy.data.objects:
        if ob.type == 'MESH' and ob.name in names:
            ev = ob.evaluated_get(dg)
            me = ev.to_mesh()
            out[ob.name] = [ev.matrix_world @ v.co for v in me.vertices]
            ev.to_mesh_clear()
        elif ob.type == 'GREASEPENCIL':
            ev = ob.evaluated_get(dg)
            for layer in ev.data.layers:
                dr = layer.frames[0].drawing
                M = ev.matrix_world @ layer.matrix_local
                if layer.parent is not None and layer.parent_bone:          # a layer hung from a bone is drawn at object x bone (head) x stored inverse x layer
                    r_ = layer.parent.evaluated_get(dg)
                    M = ev.matrix_world @ (ev.matrix_world.inverted() @ r_.matrix_world @ r_.pose.bones[layer.parent_bone].matrix) @ layer.matrix_parent_inverse @ layer.matrix_local
                out[layer.name] = [M @ Vector(p.position) for s in dr.strokes for p in s.points]
    return out


def rotate_world(rig, name, deg):
    """turn a pose bone about the view axis through its head, as R in a front view does"""
    pb = rig.pose.bones[name]
    bpy.context.view_layer.update()
    h = rig.matrix_world @ pb.head
    R = Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, 'Y') @ Matrix.Translation(-h)
    pb.matrix = rig.matrix_world.inverted() @ R @ rig.matrix_world @ pb.matrix
    bpy.context.view_layer.update()


def reset(rig):
    for pb in rig.pose.bones:
        pb.matrix_basis.identity()
    bpy.context.view_layer.update()


def set_ik(rig, v):
    for pb in rig.pose.bones:
        if "ik" in pb.keys():
            pb["ik"] = float(v)
    rig.update_tag()
    bpy.context.scene.frame_set(bpy.context.scene.frame_current)
    bpy.context.view_layer.update()


def bone_delta(rig, name):
    pb = rig.pose.bones[name]
    return (rig.matrix_world @ pb.matrix) @ (rig.matrix_world @ pb.bone.matrix_local).inverted()


def edge_stretch(name, rest, posed, visible_only=False):
    ob = bpy.data.objects[name]
    me = ob.data
    edges = list(me.edges)
    if visible_only:          # a picture's grid also covers the empty part of the rectangle: count only edges whose two ends are on visible pixels
        am = flat.alpha_mask(flat.image_of(ob))
        uv = {}
        for loop in me.loops:
            uv[loop.vertex_index] = me.uv_layers.active.uv[loop.index].vector
        h, w = am.shape
        vis = {i: bool(am[min(h - 1, max(0, int(u.y * h))), min(w - 1, max(0, int(u.x * w)))]) for i, u in uv.items()}
        edges = [e for e in edges if vis[e.vertices[0]] and vis[e.vertices[1]]]
    r = [(posed[name][a] - posed[name][b]).length / max((rest[name][a] - rest[name][b]).length, 1e-9) for a, b in (e.vertices for e in edges)]
    return dict(edges=len(r), over_1_5x=sum(1 for x in r if x > 1.5), under_half=sum(1 for x in r if x < 0.5), worst=round(max(r), 2))


def build(fname, mode):
    open_file(fname)
    flat.clear()
    drop._caches.clear()
    drop._highlights.clear()
    T = truth_of(fname)
    defn = definition("Part Arm")
    p = point_between(T, "arm.L", "shoulder", "elbow", 0.5)
    o, d = front_ray(p)
    st = drop.make_state(bpy.context.evaluated_depsgraph_get(), bpy.context.scene, defn, "arm", o, d)
    assert st.get("flat"), st.get("reason")
    meshes = [ob.name for ob in bpy.data.objects if ob.type == 'MESH']
    before = world_points(meshes)
    keep = flat.attach_gp
    if mode == "weights":
        flat.attach_gp = lambda rig, deform, joints, pieces, mode="auto": keep(rig, deform, joints, pieces, mode="weights")
    A.begin_drop(bpy.context, st, defn)
    A.apply_session(bpy.context)
    rep = A.ADJ["last_report"]
    A.end_session(bpy.context)
    flat.attach_gp = keep
    return bpy.data.objects[rep["armature"]], st, rep, meshes, before


rows = []
for label, fname, mode in CASES:
    rig, st, rep, meshes, before = build(fname, mode)
    att = rep.get("flat_attach") or {}
    rest = world_points(meshes)
    pieces = st["flat"]["pieces"]
    keys = [k[0] if k else n for n, k in pieces]
    all_keys = sorted(rest)
    chain_keys = sorted(set(keys))
    row = dict(case=label, file=fname, attach=att, moved_by_attach_mm=round(max((p - q).length for k in all_keys for p, q in zip(before[k], rest[k])) * 1000, 4),
               modifiers={o.name: [m.type for m in o.modifiers] for o in bpy.data.objects if o.modifiers}, layer_parents={})
    for ob in bpy.data.objects:
        if ob.type == 'GREASEPENCIL':
            row["layer_parents"] = {l.name: l.parent_bone for l in ob.data.layers if l.parent}
    order0 = [o.name for o in bpy.data.objects] if not any(o.type == 'GREASEPENCIL' for o in bpy.data.objects) else None
    for pose in ("fk", "ik"):
        reset(rig)
        set_ik(rig, 0 if pose == "fk" else 1)
        if pose == "fk":
            rotate_world(rig, "fk_upper_arm.L", -35)
            rotate_world(rig, "fk_forearm.L", -45)
            rotate_world(rig, "fk_hand.L", -20)
        else:
            pb = rig.pose.bones["ik_hand.L"]
            m = pb.matrix.copy()
            m.translation = rig.matrix_world.inverted() @ (rig.matrix_world @ m.translation + Vector((-0.12, 0.0, 0.22)))
            pb.matrix = m
            bpy.context.view_layer.update()
        posed = world_points(meshes)
        r = dict()
        r["moved_mm"] = {k: round(max((a - b).length for a, b in zip(posed[k], rest[k])) * 1000, 1) for k in chain_keys}
        r["others_moved_mm"] = round(max([max((a - b).length for a, b in zip(posed[k], rest[k])) for k in all_keys if k not in chain_keys] or [0]) * 1000, 4)
        r["out_of_plane_mm"] = round(max(abs(a.y - b.y) for k in chain_keys for a, b in zip(posed[k], rest[k])) * 1000, 3)
        bones_y = [abs((rig.matrix_world @ rig.pose.bones[n].tail).y - (rig.matrix_world @ rig.data.bones[n].tail_local).y) for n in rep["deform_bones"]]
        r["bones_out_of_plane_mm"] = round(max(bones_y) * 1000, 3)
        # rigid follow: the piece against its own bone's motion
        follow = {}
        if att and isinstance(att, dict) and all(isinstance(v, dict) for v in att.values()):
            for name, a in att.items():
                if a.get("how") == "bone parent":
                    D = bone_delta(rig, a["bones"][0])
                    follow[name] = round(max((D @ q - p).length for q, p in zip(rest[name], posed[name])) * 1000, 3)
        elif att.get("how") == "layer parent":
            for lname, bone in att["layers"].items():
                D = bone_delta(rig, bone)
                follow[lname] = round(max((D @ q - p).length for q, p in zip(rest[lname], posed[lname])) * 1000, 3)
        elif att.get("how") == "weights, one bone per stroke":
            segs = flat._segment_bones(rig, rep["deform_bones"], [p for _n, p, _s in st["tube"]["joints"]])
            gp = next(o for o in bpy.data.objects if o.type == 'GREASEPENCIL')
            off = {}
            for i, (_o, k) in enumerate(pieces):
                lname, si = k
                dr = gp.data.layers[lname].frames[0].drawing
                start = sum(len(dr.strokes[j].points) for j in range(si))
                D = bone_delta(rig, segs[i])
                follow["%s#%d" % (lname, si)] = round(max((D @ rest[lname][start + j] - posed[lname][start + j]).length for j in range(len(dr.strokes[si].points))) * 1000, 3)
        r["piece_vs_its_bone_mm"] = follow
        if "onepiece" in label:
            if label.startswith("gp"):
                pts0, pts1 = rest["arm.L"], posed["arm.L"]
                rr = [(pts1[i] - pts1[i - 1]).length / max((pts0[i] - pts0[i - 1]).length, 1e-9) for i in range(1, len(pts0))]
                r["stroke_segments"] = dict(n=len(rr), over_1_5x=sum(1 for x in rr if x > 1.5), under_half=sum(1 for x in rr if x < 0.5), worst=round(max(rr), 2))
            else:
                r["edge_stretch"] = edge_stretch("arm.L", rest, posed)
                if label.startswith("image"):
                    r["edge_stretch_visible"] = edge_stretch("arm.L", rest, posed, visible_only=True)
        row[pose] = r
        if pose == "fk":
            # the posed state for the plain Blender check: saved with the pose, the positions beside it
            blend = os.path.join(W, "results", "posed_%s.blend" % label)
            bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True, copy=True)
            json.dump({k: [list(v) for v in posed[k]] for k in all_keys}, open(os.path.join(W, "results", "posed_%s.json" % label), "w"))
    gp = next((o for o in bpy.data.objects if o.type == 'GREASEPENCIL'), None)
    if gp is not None:
        row["gp_depth_order"] = gp.data.stroke_depth_order
        row["gp_layers"] = [l.name for l in gp.data.layers]
    else:
        chain = chain_keys
        y = {k: round(float(sum(v.y for v in rest[k]) / len(rest[k])) * 1000, 2) for k in chain}
        row["piece_depth_mm"] = y
    rows.append(row)
    print("RES", label, "attach", att.get("how") or {k: v["how"] for k, v in att.items()}, "| moved by attach", row["moved_by_attach_mm"])
    for pose in ("fk", "ik"):
        print("RES   ", pose, row[pose])
save("c_attach.json", rows)
