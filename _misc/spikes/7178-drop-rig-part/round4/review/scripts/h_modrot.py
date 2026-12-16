# SPDX-License-Identifier: GPL-2.0-or-later
"""Review, headless (no GPU): the finder and the build on transformed and modified meshes, on the light biped (T pose).
  case "rot": the object turned 90 deg about Z and scaled 1.3 (the mesh data unchanged): Spine, Arm L on its shoulder socket; joint errors against the
              unturned result carried through the same transform.
  case "datarot": the mesh DATA turned 90 deg about Z (the character faces +X in its own frame; object transform identity): Spine, Arm.
  case "mirror": the left half of the mesh deleted and a Mirror modifier added (X axis): Spine, Arm on each side (one side exists only in the
              evaluated mesh), the weights after the bind, a pose of the mirrored arm.
  case "proxybind": FORCE_BIND="proxy" for an Arm on the light biped, which has a Subdivision modifier (evaluated vertex count differs from the base mesh).
-- args: <case> <out json>"""
import bpy, sys, os, json, math, traceback
import numpy as np
from mathutils import Vector, Matrix
HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.join(os.path.dirname(HERE), "work")
sys.path.insert(0, W)
sys.dont_write_bytecode = True
ARGS = sys.argv[sys.argv.index("--") + 1:]
CASE, OUT = ARGS[0], ARGS[1]
from bfa_rigging import drop
body = bpy.data.objects["BIPED Light"]
scene = bpy.context.scene
DEF = {k: drop.read_definition_from_file(os.path.join(W, "bfa_rigging", "parts.blend"), "Part " + k.capitalize()) for k in ("arm", "leg", "spine")}
res = dict(case=CASE)


def dg():
    return bpy.context.evaluated_depsgraph_get()


def drop_at(part, aim, d):
    st = drop.make_state(dg(), scene, DEF[part], DEF[part]["default"], aim - d * 3.0, d, max_radius=0.12)
    return st


def joints(st):
    return {n: Vector(p) for n, p, _s in (st.get("tube") or {}).get("joints", [])}


def build(st, part):
    rep = drop.build_from_state(bpy.context, st, DEF[part])
    drop._caches.clear()
    return rep


def run_flow(M, front):
    """spine at the chest, arm L on its socket; M maps the unturned body's world points to this body's world points; front = view direction"""
    out = {}
    chest = M @ (Vector((4.5, 0, 1.15)))
    st = drop_at("spine", chest, front)
    out["spine"] = dict(kind=st.get("kind"), reason=st.get("reason"), sockets={n: [round(c, 3) for c in p] for n, p, _k, _s, _e in (st.get("tube") or {}).get("socket_points", [])})
    if st.get("kind") != "ok":
        return out
    build(st, "spine")
    S = {s["bone"]: s for s in drop.find_sockets(scene, "limb_root,leg_root")}
    out["socket_names"] = sorted(S)
    for side, x in (("L", 0.55), ("R", -0.55)):
        aim = M @ Vector((4.5 + x, 0, 1.41))
        st = drop_at("arm", aim, front)
        j = joints(st)
        out["arm_" + side] = dict(kind=st.get("kind"), reason=st.get("reason"), socket=(st["sockets"][st["socket_index"]]["bone"] if st.get("socket_index") is not None else None),
                                  attach=(st.get("attach") or {}).get("bone"), joints={n: [round(c, 3) for c in p] for n, p in j.items()})
        if st.get("kind") == "ok":
            try:
                rep = build(st, "arm")
                out["arm_" + side]["built"] = rep["part_collection"]
                out["arm_" + side]["bind"] = (rep.get("bind") or {}).get("mode")
            except Exception as ex:
                out["arm_" + side]["build_error"] = str(ex)[:200]
    return out


try:
    if CASE == "rot":
        ref = run_flow(Matrix.Identity(4), Vector((0, 1, 0)))
        res["unturned"] = ref
        # reset: remove what was built, turn the object
        for o in [o for o in bpy.data.objects if o.type == 'ARMATURE']:
            bpy.data.objects.remove(o)
        for m in [m for m in body.modifiers if m.type == 'ARMATURE']:
            body.modifiers.remove(m)
        body.vertex_groups.clear()
        body.parent = None
        M0 = body.matrix_world.copy()
        body.rotation_euler = (0, 0, math.radians(90))
        body.scale = (1.3, 1.3, 1.3)
        bpy.context.view_layer.update()
        M = body.matrix_world @ M0.inverted()
        front = (M.to_3x3() @ Vector((0, 1, 0))).normalized()
        res["turned"] = run_flow(M, front)
        # joint errors: turned result against the unturned result carried through M
        errs = {}
        for side in ("L", "R"):
            a, b = res["unturned"].get("arm_" + side, {}).get("joints", {}), res["turned"].get("arm_" + side, {}).get("joints", {})
            for n in a:
                if n in b:
                    errs["%s.%s" % (n, side)] = round(((M @ Vector(a[n])) - Vector(b[n])).length * 1000 / 1.3, 1)
        res["arm_joint_diff_mm_unscaled"] = errs
        sa, sb = res["unturned"]["spine"].get("sockets", {}), res["turned"]["spine"].get("sockets", {})
        res["socket_diff_mm_unscaled"] = {n: round(((M @ Vector(sa[n])) - Vector(sb[n])).length * 1000 / 1.3, 1) for n in sa if n in sb}
    elif CASE == "datarot":
        R = Matrix.Rotation(math.radians(90), 4, 'Z')
        c = body.matrix_world.translation.copy()
        body.data.transform(R)
        body.data.update()
        bpy.context.view_layer.update()
        M = Matrix.Translation(c) @ R @ Matrix.Translation(-c)
        front = (R.to_3x3() @ Vector((0, 1, 0))).normalized()
        res["data_turned"] = run_flow(M, front)
    elif CASE == "mirror":
        import bmesh
        bm = bmesh.new(); bm.from_mesh(body.data)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.x < -1e-4], context='VERTS')
        for v in bm.verts:
            if abs(v.co.x) <= 1e-4:
                v.co.x = 0.0
        bm.to_mesh(body.data); bm.free()
        mm = body.modifiers.new("Mirror", 'MIRROR')
        bpy.ops.object.select_all(action='DESELECT') if False else None
        # the Mirror before the Subdivision, as an artist would stack them
        bpy.context.view_layer.objects.active = body
        while body.modifiers.find("Mirror") > 0:
            bpy.ops.object.modifier_move_up(modifier="Mirror")
        bpy.context.view_layer.update()
        res["base_verts"] = len(body.data.vertices)
        res["modifiers"] = [m.type for m in body.modifiers]
        res["flow"] = run_flow(Matrix.Identity(4), Vector((0, 1, 0)))
        rig = bpy.data.objects.get("BIPED Light Rig")
        if rig is not None:
            res["modifiers_after"] = [m.type for m in body.modifiers]
            res["groups"] = sorted(g.name for g in body.vertex_groups)
            # pose each arm's IK hand and see how far the evaluated mesh moves on each side
            for side, sg in (("L", 1), ("R", -1)):
                pb = rig.pose.bones.get("ik_hand." + side)
                if pb is None:
                    continue
                ev = body.evaluated_get(dg()); me = ev.to_mesh(); c0 = np.array([tuple(body.matrix_world @ v.co) for v in me.vertices]); ev.to_mesh_clear()
                pb.location = (0.0, 0.0, 0.0)
                pb.location = pb.matrix.to_3x3().inverted() @ Vector((0, 0, 0.2))
                bpy.context.view_layer.update()
                ev = body.evaluated_get(dg()); me = ev.to_mesh(); c1 = np.array([tuple(body.matrix_world @ v.co) for v in me.vertices]); ev.to_mesh_clear()
                pb.location = (0, 0, 0); bpy.context.view_layer.update()
                mv = np.linalg.norm(c1 - c0, axis=1) * 1000
                sel_side = (c0[:, 0] - 4.5) * sg > 0.45          # the arm of that side
                res["pose_ik_hand_" + side] = dict(arm_vertices=int(sel_side.sum()), moved_over_5mm=int((mv[sel_side] > 5).sum()), other_side_moved=int((mv[~sel_side & ((c0[:, 0] - 4.5) * sg < -0.45)] > 5).sum()))
    elif CASE == "proxybind":
        drop.FORCE_BIND = "proxy"
        res["flow"] = run_flow(Matrix.Identity(4), Vector((0, 1, 0)))
except Exception:
    res["error"] = traceback.format_exc()
json.dump(res, open(OUT, "w"), indent=1, default=str)
print("RESULT", json.dumps(res, default=str)[:3000])
