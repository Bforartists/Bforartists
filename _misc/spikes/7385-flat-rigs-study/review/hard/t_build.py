# SPDX-License-Identifier: GPL-2.0-or-later
"""Build on the harder characters, from the guess as it is: does the attach leave the drawing where it was, which parts of the limb follow which bone in an FK pose,
what else moves, does anything leave the plane, what happened to the old parents and rigs. -> results/hard_build.json, posed files in posed/"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlib import *
register()
os.makedirs(os.path.join(R, "posed" + os.environ.get("RV_TAG", "")), exist_ok=True)
CASES = ARGS or ["base", "square", "irregular", "pivot_both", "overlap_barely", "alpha_soft", "plane_scaled", "plane_rotated", "plane_empties", "ground_xy", "side_yz", "size_017", "size_17", "size_170", "backdrop",
                 "sleeve", "rigged", "stout", "gp_base", "gp_closed_nofill", "gp_details", "gp_lines_fills", "gp_cross", "gp_frames", "gp_layer_move", "gp_layer_parented", "gp_weighted", "gp_hard"]
out = []
for case in CASES:
    T = open_case(case); d = defn("Part Arm"); n = Vector(T["normal"])
    J = {k: Vector(v) for k, v in T["joints"]["arm.L"].items()}
    drop_at = ("elbow", "wrist") if case == "sleeve" else ("shoulder", "elbow")
    row = dict(case=case)
    try:
        st = state(d, "arm", *ray(J[drop_at[0]].lerp(J[drop_at[1]], 0.5), n, T))
        row["guess"] = (st.get("guess") or {}).get("kind")
        if not st.get("flat"):
            row["result"] = "no flat guess: %s" % st.get("reason"); raise StopIteration
        p0 = points()
        old = {o.name: (o.parent.name, o.parent_type, o.parent_bone) for o in bpy.data.objects if o.parent}
        rep, rig = build(st, d)
        row["attach"] = rep.get("flat_attach")
        p1 = points()
        u = 1000 / T["size"]
        row["moved_by_attach_mm"] = round(max(np.linalg.norm(p1[k] - p0[k], axis=1).max() for k in p0) * u, 3)
        row["moved_which"] = sorted(k for k in p0 if np.linalg.norm(p1[k] - p0[k], axis=1).max() * u > 0.1)
        row["lost_parents"] = sorted("%s: %s -> %s" % (k, v[0], bpy.data.objects[k].parent.name if bpy.data.objects[k].parent else None) for k, v in old.items() if bpy.data.objects[k].parent is None or bpy.data.objects[k].parent.name != v[0])
        set_ik(rig, 0)
        sfx = ".L" if "fk_upper_arm.L" in rig.pose.bones else ".R"
        row["side_named"] = sfx
        for b, deg in (("fk_upper_arm", 35), ("fk_forearm", 45), ("fk_hand", 20)):
            turn(rig, b + sfx, deg, n)
        p2 = points()
        segs = flat._segment_bones(rig, rep["deform_bones"], [q for _n, q, _s in st["tube"]["joints"]])
        D = {}
        for nm, b in zip(NAMES["arm"], segs):
            pb = rig.pose.bones[b]
            D[nm] = np.array((rig.matrix_world @ pb.matrix) @ (rig.matrix_world @ pb.bone.matrix_local).inverted())
        fol, still, wrong, other = [], [], [], []
        nn = np.array(n)
        for k in p1:
            base = k.split("#")[0]
            mv = np.linalg.norm(p2[k] - p1[k], axis=1).max() * u
            nm = {"sleeve": "upper_arm", "cuff": "forearm"}.get(base.split(".")[0], base.split(".")[0])
            if case == "gp_lines_fills":            # two layers for the whole body: which piece a stroke is follows from its place in the drawing order
                nm, base = MH.ORDER[int(k.split("#")[1])].split(".")[0], MH.ORDER[int(k.split("#")[1])]
            if case == "gp_cross" and base in ("Sleeve.L", "Skin.L"):
                (still if mv < 1 else fol).append("%s moved %.0f" % (k, mv)); continue
            if base.endswith(".L") and nm in D:
                want = p1[k] @ D[nm][:3, :3].T + D[nm][:3, 3]
                e = np.linalg.norm(p2[k] - want, axis=1).max() * u
                (still if mv < 1 else fol if e < 1 else wrong).append(k if e < 1 or mv < 1 else "%s off %.0f mm" % (k, e))
            elif mv > 0.5:
                other.append("%s moved %.0f mm" % (k, mv))
        row.update(follow=fol, left_behind=still, follow_wrong=wrong, others_moved=other, out_of_plane_mm=round(max(np.abs((p2[k] - p1[k]) @ nn).max() for k in p1) * u, 3))
        if case == "gp_frames":                    # the other drawing of the same layers
            bpy.context.scene.frame_set(1); q2 = points()
            for pb in rig.pose.bones: pb.matrix_basis.identity()
            bpy.context.view_layer.update(); q1 = points()
            row["frame_1_moves_mm"] = {k: round(np.linalg.norm(q2[k] - q1[k], axis=1).max() * u) for k in q1 if k.split("#")[0] in ("upper_arm.L", "forearm.L", "hand.L")}
        row["result"] = "ok" if not (still or wrong or other) and row["moved_by_attach_mm"] < 0.5 else "problem"
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(R, "posed" + os.environ.get("RV_TAG", ""), case + ".blend"), compress=True, copy=True)
        json.dump({k: v.tolist() for k, v in points().items()}, open(os.path.join(R, "posed" + os.environ.get("RV_TAG", ""), case + ".json"), "w"))
    except StopIteration:
        pass
    except Exception as ex:
        row["result"] = "exception"; row["error"] = repr(ex); row["trace"] = traceback.format_exc()
    out.append(row)
    print("RES", case, {k: v for k, v in row.items() if k not in ("case", "trace", "attach")}, "| attach:", (row.get("attach") or {}).get("how") or {k: (v.get("bones"), v["how"]) for k, v in (row.get("attach") or {}).items()} if row.get("attach") else None, flush=True)
dump("hard_build.json" if not ARGS else "hard_build_part.json", out)
