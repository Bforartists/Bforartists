# SPDX-License-Identifier: GPL-3.0-or-later
# Review of #7325, item 5: traces the mesh-follow difference of BRIDGE.md section 3 (graph rig: 76 far vertices up to 34 mm under the
# IK hand move; recipe rig: 10, up to 10.9 mm). Opens a saved bridge file (no add-on needed), repeats the builder's probe (same move, same
# near/far definitions as live_lib.pose_probe), and then separates the causes:
#   bones  - how far the elbow and the upper arm move under the same hand move; where the IK pole stands
#   weights- which deform bones the far vertices that move are weighted to
#   counterfactual - the graph rig's pole put where the recipe puts it (0.55 x limb length from the elbow, along the bend), probe again
#   run.sh bfa r_trace_follow.py <bridge blend> -- <out.json> [pole_fix]
import os, sys, json, math
sys.dont_write_bytecode = True
import bpy
import numpy as np
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
OUT = args[0]
ctx = bpy.context
rig = bpy.data.objects["BIPED Light Rig"]
body = bpy.data.objects["BIPED Light"]
A = rig.data
DEFS = sorted(n for n in A.bones.keys() if n.startswith("DEF-") and n.endswith(".L"))
ALLDEF = sorted(b.name for b in A.bones if b.use_deform)
DEFS_MAIN = {"DEF-upper_arm.L", "DEF-forearm.L", "DEF-hand.L"}
MOVE = Vector((0.0, -0.05, -0.12))
R = {"file": os.path.basename(bpy.data.filepath), "bones": [b.name for b in A.bones], "defs": DEFS}
if rig.animation_data:
    rig.animation_data.action = None
for pb in rig.pose.bones:
    pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
if "ik" in rig.pose.bones["ik_hand.L"]:
    rig.pose.bones["ik_hand.L"]["ik"] = 1.0
ctx.view_layer.update()


def mesh_world():
    ev = body.evaluated_get(ctx.evaluated_depsgraph_get()); me = ev.to_mesh()
    c = np.array([tuple(body.matrix_world @ v.co) for v in me.vertices]); ev.to_mesh_clear(); return c


def ik_info():
    out = []
    for pb in rig.pose.bones:
        for c in pb.constraints:
            if c.type == 'IK':
                out.append(dict(bone=pb.name, target=c.subtarget, pole=c.pole_subtarget, pole_angle_deg=round(math.degrees(c.pole_angle), 2), chain=c.chain_count,
                                stretch=c.use_stretch, tail=c.use_tail, iterations=c.iterations, rotation=c.use_rotation))
    elbow = rig.matrix_world @ A.bones["DEF-forearm.L"].head_local
    pole = rig.matrix_world @ A.bones["ik_arm_pole.L"].head_local
    sh = rig.matrix_world @ A.bones["DEF-upper_arm.L"].head_local
    wr = rig.matrix_world @ A.bones["DEF-hand.L"].head_local
    L = (elbow - sh).length + (wr - elbow).length
    limits = {pb.name: dict(lock=(pb.lock_ik_x, pb.lock_ik_y, pb.lock_ik_z), limit_x=pb.use_ik_limit_x, stretch=round(pb.ik_stretch, 3))
              for pb in rig.pose.bones if pb.name.startswith(("mch_ik", "ik_forearm", "ik_upper"))}
    return dict(ik=out, pole_to_elbow_mm=round(1000 * (pole - elbow).length, 1), limb_length_mm=round(1000 * L, 1),
                pole_over_limb=round((pole - elbow).length / L, 3), ik_bone_settings=limits)


def probe(label):
    """the builder's probe (live_lib.pose_probe), plus the bone motion and the weights of the far vertices that move"""
    P = mesh_world()
    Mw = rig.matrix_world
    names = [b.name for b in A.bones if b.use_deform]
    Ah = np.array([tuple(Mw @ A.bones[n].head_local) for n in names]); Bt = np.array([tuple(Mw @ A.bones[n].tail_local) for n in names])
    AB = Bt - Ah
    t = np.clip(((P[:, None, :] - Ah[None]) * AB[None]).sum(axis=2) / np.maximum((AB * AB).sum(axis=1), 1e-12)[None], 0.0, 1.0)
    D = np.linalg.norm(P[:, None, :] - (Ah[None] + t[..., None] * AB[None]), axis=2)
    mine = np.array([n in DEFS for n in names])
    d_mine = D[:, mine].min(axis=1)
    d_other = D[:, ~mine].min(axis=1) if (~mine).any() else np.full(len(P), 9.0)
    is_near = (d_mine <= 0.08) & (d_mine <= d_other)
    is_far = d_mine >= 0.30
    pb = rig.pose.bones["ik_hand.L"]
    heads0 = {n: Mw @ rig.pose.bones[n].head for n in ALLDEF}
    tails0 = {n: Mw @ rig.pose.bones[n].tail for n in ALLDEF}
    pb.location = Vector(pb.location) + (pb.matrix.to_3x3().inverted() @ rig.matrix_world.to_3x3().inverted() @ MOVE)
    rig.update_tag(); ctx.view_layer.update()
    P1 = mesh_world()
    mv = np.linalg.norm(P1 - P, axis=1) * 1000
    bones_moved = {n: dict(head_mm=round(1000 * ((Mw @ rig.pose.bones[n].head) - heads0[n]).length, 1),
                           tail_mm=round(1000 * ((Mw @ rig.pose.bones[n].tail) - tails0[n]).length, 1)) for n in ALLDEF}
    up = rig.pose.bones["DEF-upper_arm.L"]
    up_rot = math.degrees((Mw.to_3x3() @ up.matrix.to_3x3()).to_quaternion().rotation_difference((Mw.to_3x3() @ A.bones["DEF-upper_arm.L"].matrix_local.to_3x3()).to_quaternion()).angle)
    pb.location = (0, 0, 0)
    rig.update_tag(); ctx.view_layer.update()
    far_idx = np.nonzero(is_far & (mv > 1.0))[0]
    gname = {g.index: g.name for g in body.vertex_groups}
    wsum = {}
    for i in far_idx:
        for g in body.data.vertices[int(i)].groups:
            if g.weight > 1e-4:
                wsum[gname[g.group]] = wsum.get(gname[g.group], 0.0) + g.weight
    far_all = np.nonzero(is_far)[0]
    far_weighted_to_arm = int(sum(1 for i in far_all if any(gname[g.group] in DEFS and g.weight > 1e-4 for g in body.data.vertices[int(i)].groups)))
    far_max_arm_weight = float(max([0.0] + [g.weight for i in far_all for g in body.data.vertices[int(i)].groups if gname[g.group] in DEFS]))
    return dict(label=label, near_vertices=int(is_near.sum()), near_followed_over_5mm=int((mv[is_near] > 5).sum()), near_max_mm=round(float(mv[is_near].max()), 1),
                far_vertices=int(is_far.sum()), far_moved_over_1mm=int(len(far_idx)), far_max_mm=round(float(mv[is_far].max()), 1),
                far_moved_weight_sums={k: round(v, 3) for k, v in sorted(wsum.items(), key=lambda kv: -kv[1])},
                far_vertices_with_any_arm_weight=far_weighted_to_arm, far_max_arm_weight=round(far_max_arm_weight, 4),
                def_bones_moved=bones_moved, upper_arm_turn_deg=round(up_rot, 2))


R["ik_before"] = ik_info()
R["probe"] = probe("as built")
if len(args) > 1 and args[1] == "pole_fix":
    # counterfactual: the pole where the recipe puts it: elbow + unit bend direction x 0.55 x limb length
    Mi = rig.matrix_world.inverted()
    sh = A.bones["DEF-upper_arm.L"].head_local.copy(); el = A.bones["DEF-forearm.L"].head_local.copy(); wr = A.bones["DEF-hand.L"].head_local.copy()
    axis = (wr - sh).normalized()
    bend = ((el - sh) - axis * (el - sh).dot(axis)).normalized()
    L = (el - sh).length + (wr - el).length
    ctx.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    eb = A.edit_bones["ik_arm_pole.L"]
    ln = eb.length
    d = eb.tail - eb.head
    eb.head = el + bend * 0.55 * L
    eb.tail = eb.head + d
    bpy.ops.object.mode_set(mode='OBJECT')
    # the pole angle stays as Mantis fitted it: with the pole moved along the same bend direction the rest solution is unchanged
    ctx.view_layer.update()
    rest_err = max(((rig.matrix_world @ rig.pose.bones[n].head) - (rig.matrix_world @ A.bones[n].head_local)).length for n in DEFS) * 1000
    R["pole_fix_rest_error_mm"] = round(rest_err, 3)
    R["ik_after_fix"] = ik_info()
    R["probe_pole_fixed"] = probe("pole moved to 0.55 x limb length")
json.dump(R, open(OUT, "w"), indent=1, default=str)
print("TRACE DONE", json.dumps(R["probe"])[:300])
