"""Checks for the cost-experiment variants (bendy segments, parent switch, tweaks).
  bforartists -b --factory-startup <variant.blend> --python test_variants.py -- <kind> <armature> <out.json>
  kind: arm_bendy | leg_bendy | arm_twist (reference: twist bones) | leg_twist | parent_switch | tweaks
"""
import bpy
import sys
import json
import math
from mathutils import Vector, Quaternion

KIND, ARM, OUT = sys.argv[sys.argv.index("--") + 1:][:3]
rig = bpy.data.objects[ARM]
pb = rig.pose.bones
vl = bpy.context.view_layer
res = {"kind": KIND}


def upd():
    rig.update_tag()
    vl.update()


def reset():
    for p in pb:
        p.location = (0, 0, 0)
        p.rotation_euler = (0, 0, 0)
        p.rotation_quaternion = (1, 0, 0, 0)
        p.scale = (1, 1, 1)


def twist_about_y(q):
    return math.degrees(2 * math.atan2(q.y, q.w))


def set_ik(v):
    for p in pb:
        if "ik" in p.keys():
            p["ik"] = v
    upd()


def Wh(n):
    return rig.matrix_world @ pb[n].head


if KIND in ("arm_bendy", "arm_twist", "leg_bendy", "leg_twist"):
    set_ik(0.0)
    reset()
    arm = KIND.startswith("arm")
    # drive the last bone about the segment axis by 30 deg (FK): hand about its own Y; for the leg the shin twist comes from the foot's Z
    if arm:
        pb["fk_hand"].rotation_euler = (0, math.radians(30), 0)
        seg, nxt, up, upnext = "DEF-forearm", "DEF-hand", "DEF-upper_arm", "DEF-forearm"
        tw_lower = "DEF-forearm.twist"
        tw_upper = "DEF-upper_arm.twist"
    else:
        pb["fk_foot"].rotation_euler = (0, 0, math.radians(30))
        seg, nxt, up, upnext = "DEF-shin", "DEF-foot", "DEF-thigh", "DEF-shin"
        tw_lower = "DEF-shin.twist"
        tw_upper = "DEF-thigh.twist"
    upd()
    out = {}
    if KIND.endswith("bendy"):
        b = pb[seg]
        n = b.bone.bbone_segments
        out["segments"] = n
        out["twist_deg_per_segment_from_start_to_end_of_" + seg] = [round(twist_about_y(b.bbone_segment_matrix(i, rest=False).to_quaternion()), 2) for i in range(n)]
        out["segment_matrix_note"] = "bone-local matrix of each B-Bone segment; twist = rotation about the bone's own Y axis (swing-twist)"
        # upper segment: elbow flexed FK turns about its hinge, twist about the axis comes from forearm Y rotation
        reset()
        pb["fk_forearm" if arm else "fk_shin"].rotation_euler = (0, math.radians(30), 0)
        upd()
        b2 = pb[up]
        out["upper_twist_deg_per_segment_when_next_bone_turned_30_about_its_Y"] = [round(twist_about_y(b2.bbone_segment_matrix(i, rest=False).to_quaternion()), 2) for i in range(b2.bone.bbone_segments)]
    else:
        # the lower-half bone's own rotation about its axis relative to the first half
        def rel_twist(a, bname):
            d = pb[a].matrix.inverted() @ pb[bname].matrix
            r = pb[a].bone.matrix_local.inverted() @ pb[bname].bone.matrix_local
            q = (r.inverted() @ d).to_quaternion()
            return round(twist_about_y(q), 2)
        out["twist_deg_first_half_then_lower_half_of_" + seg] = [0.0, rel_twist(seg, tw_lower)]
        reset()
        pb["fk_forearm" if arm else "fk_shin"].rotation_euler = (0, math.radians(30), 0)
        upd()
        out["upper_twist_lower_half_rel_to_first_half_when_next_bone_turned_30_about_its_Y"] = rel_twist(up, tw_upper)
    res["twist"] = out
    reset()
    set_ik(1.0)

if KIND == "parent_switch":
    set_ik(1.0)
    reset()
    upd()
    # body control moved 0.1 m up and forward; IK foot parent 0 (root) vs 1 (body)
    out = {}
    pb["body"].location = (0, -0.1, 0.1)
    upd()
    pb["ik_foot"]["parent"] = 0
    upd()
    a0 = Wh("DEF-foot")
    pb["ik_foot"]["parent"] = 1
    upd()
    a1 = Wh("DEF-foot")
    out["foot_pop_on_switch_without_keeping_transform_mm"] = round((a1 - a0).length * 1000, 1)
    # keep transform: before switching write the control's current visual matrix back after the switch
    pb["ik_foot"]["parent"] = 0
    upd()
    M = pb["ik_foot"].matrix.copy()
    pb["ik_foot"]["parent"] = 1
    upd()
    out["foot_pop_with_plain_matrix_copy_after_switch_mm"] = None
    pb["ik_foot"].matrix = M
    upd()
    out["foot_pop_with_plain_matrix_copy_after_switch_mm"] = round((Wh("DEF-foot") - a0).length * 1000, 3)
    # keep transform that knows the constraint: basis = rest^-1 * T^-1 * wanted, T = sum of weight * (target pose * target rest^-1)
    pb["ik_foot"]["parent"] = 0
    pb["ik_foot"].matrix_basis = pb["ik_foot"].matrix_basis.Identity(4)
    upd()
    M = pb["ik_foot"].matrix.copy()
    pb["ik_foot"]["parent"] = 1
    upd()
    c = pb["ik_foot"].constraints["parent_switch"]
    from mathutils import Matrix
    T = Matrix.Identity(4) * 0
    for t in c.targets:
        T += t.weight * (pb[t.subtarget].matrix @ rig.data.bones[t.subtarget].matrix_local.inverted())
    pb["ik_foot"].matrix_basis = rig.data.bones["ik_foot"].matrix_local.inverted() @ T.inverted() @ M
    upd()
    out["foot_pop_with_constraint_aware_copy_after_switch_mm"] = round((Wh("DEF-foot") - a0).length * 1000, 3)
    pb["ik_foot"].matrix_basis = pb["ik_foot"].matrix_basis.Identity(4)
    upd()
    # follow: body moved further, foot follows when parent = 1 and stays when parent = 0
    pb["body"].location = (0, -0.1, 0.2)
    upd()
    out["foot_follows_body_when_parent_1_mm_for_0.1_m_body_move"] = round((Wh("DEF-foot") - a0).length * 1000, 1)
    pb["ik_foot"]["parent"] = 0
    upd()
    out["foot_follows_body_when_parent_0_mm_for_0.1_m_body_move"] = round((Wh("DEF-foot") - a0).length * 1000, 1)
    # one slider value: with the two weights driven, is the sum always 1
    pb["ik_foot"]["parent"] = 0.5
    upd()
    c = pb["ik_foot"].constraints["parent_switch"]
    out["weights_at_parent_0.5"] = [round(t.weight, 3) for t in c.targets]
    res["parent_switch"] = out
    reset()

if KIND == "tweaks":
    set_ik(1.0)
    reset()
    upd()
    base = {n: pb[n].matrix.copy() for n in ("DEF-thigh", "DEF-thigh.twist", "DEF-shin", "DEF-shin.twist", "DEF-foot", "DEF-toe")}
    pb["tw_knee"].location = (0, -0.05, 0)
    upd()
    out = {}
    out["knee_tweak_moved_forward_50mm__mm_moved"] = {n: round((pb[n].matrix.translation - base[n].translation).length * 1000, 2) for n in base}
    out["knee_tweak_moved__tail_of_DEF-thigh.twist_mm"] = round((pb["DEF-thigh.twist"].tail - base["DEF-thigh.twist"] @ Vector((0, pb["DEF-thigh.twist"].bone.length, 0))).length * 1000, 2)
    pb["tw_knee"].location = (0, 0, 0)
    pb["tw_ankle"].location = (0, -0.05, 0)
    upd()
    out["ankle_tweak_moved_forward_50mm__mm_moved"] = {n: round((pb[n].matrix.translation - base[n].translation).length * 1000, 2) for n in base}
    out["ankle_tweak_moved__tail_of_DEF-shin.twist_mm"] = round((pb["DEF-shin.twist"].tail - base["DEF-shin.twist"] @ Vector((0, pb["DEF-shin.twist"].bone.length, 0))).length * 1000, 2)
    res["tweaks"] = out
    reset()
    # does the mesh follow: evaluated vertex nearest the knee moves
    mo = [o for o in bpy.data.objects if o.type == 'MESH'][0]
    dg = vl.depsgraph
    knee = rig.matrix_world @ rig.data.bones["DEF-shin"].head_local
    upd()
    ev0 = [v.co.copy() for v in mo.evaluated_get(dg).data.vertices]
    pb["tw_knee"].location = (0, -0.05, 0)
    upd()
    ev1 = [v.co.copy() for v in mo.evaluated_get(dg).data.vertices]
    idx = min(range(len(ev0)), key=lambda i: (ev0[i] - knee).length)
    res["tweaks"]["mesh_vertex_nearest_knee_moved_mm_for_50mm_tweak"] = round((ev1[idx] - ev0[idx]).length * 1000, 2)
    res["tweaks"]["mesh_max_vertex_moved_mm"] = round(max((a - b).length for a, b in zip(ev0, ev1)) * 1000, 2)

json.dump(res, open(OUT, "w"), indent=1)
print("VARIANT DONE", OUT)
