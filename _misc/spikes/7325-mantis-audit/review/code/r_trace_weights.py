# SPDX-License-Identifier: GPL-3.0-or-later
# Review of #7325, item 5: is the mesh-follow difference of the graph rig its WEIGHTS or its BONES? A weight swap between the two rigs
# saved after the same live drop, drag and Apply (same mesh, same 666 vertices).
#   run.sh bfa r_trace_weights.py <blend> -- dump <weights.json>                 write the arm and hold weights of the mesh
#   run.sh bfa r_trace_weights.py <blend> -- probe <out.json> [<weights.json>]  probe as built, then (optional) with the other rig's weights
# Name map for the swap: the recipe's twist bones fold into the bone above them (graph -> recipe: the graph bone's weight is given to
# the recipe bone of the same name, twist 0).
import os, sys, json
sys.dont_write_bytecode = True
import bpy
import numpy as np
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
MODE, OUT = args[0], args[1]
ctx = bpy.context
rig = bpy.data.objects["BIPED Light Rig"]
body = bpy.data.objects["BIPED Light"]
A = rig.data
MAP = {"DEF-upper_arm.twist.L": "DEF-upper_arm.L", "DEF-forearm.twist.L": "DEF-forearm.L"}


def weights():
    gname = {g.index: g.name for g in body.vertex_groups}
    return [{gname[g.group]: g.weight for g in v.groups if g.weight > 1e-6 and (gname[g.group].startswith("DEF-"))} for v in body.data.vertices]


def set_weights(W):
    names = set(n for w in W for n in w)
    for g in list(body.vertex_groups):
        if g.name.startswith("DEF-"):
            body.vertex_groups.remove(g)
    deform = set(b.name for b in A.bones if b.use_deform)
    for i, w in enumerate(W):
        acc = {}
        for n, x in w.items():
            n2 = MAP.get(n, n)
            if n2 not in deform:            # recipe -> graph: twist folded above; graph -> recipe: only same names
                continue
            acc[n2] = acc.get(n2, 0.0) + x
        for n, x in acc.items():
            vg = body.vertex_groups.get(n) or body.vertex_groups.new(name=n)
            vg.add([i], x, 'REPLACE')


def mesh_world():
    ev = body.evaluated_get(ctx.evaluated_depsgraph_get()); me = ev.to_mesh()
    c = np.array([tuple(body.matrix_world @ v.co) for v in me.vertices]); ev.to_mesh_clear(); return c


def probe(label, bone="ik_hand.L", move=Vector((0.0, -0.05, -0.12)), rot=None):
    if rig.animation_data:
        rig.animation_data.action = None
    for pb in rig.pose.bones:
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0)
    rig.pose.bones["ik_hand.L"]["ik"] = 1.0 if rot is None else 0.0
    rig.update_tag(); ctx.view_layer.update()
    P = mesh_world()
    Mw = rig.matrix_world
    DEFS = [n for n in A.bones.keys() if n.startswith("DEF-") and n.endswith(".L")]
    names = [b.name for b in A.bones if b.use_deform]
    Ah = np.array([tuple(Mw @ A.bones[n].head_local) for n in names]); Bt = np.array([tuple(Mw @ A.bones[n].tail_local) for n in names])
    AB = Bt - Ah
    t = np.clip(((P[:, None, :] - Ah[None]) * AB[None]).sum(axis=2) / np.maximum((AB * AB).sum(axis=1), 1e-12)[None], 0.0, 1.0)
    D = np.linalg.norm(P[:, None, :] - (Ah[None] + t[..., None] * AB[None]), axis=2)
    mine = np.array([n in DEFS for n in names])
    d_mine = D[:, mine].min(axis=1)
    is_far = d_mine >= 0.30
    pb = rig.pose.bones[bone]
    if rot is None:
        pb.location = Vector(pb.location) + (pb.matrix.to_3x3().inverted() @ rig.matrix_world.to_3x3().inverted() @ move)
    else:
        pb.rotation_mode = 'XYZ'; pb.rotation_euler = rot
    rig.update_tag(); ctx.view_layer.update()
    mv = np.linalg.norm(mesh_world() - P, axis=1) * 1000
    pb.location = (0, 0, 0); pb.rotation_euler = (0, 0, 0)
    rig.pose.bones["ik_hand.L"]["ik"] = 1.0
    rig.update_tag(); ctx.view_layer.update()
    W = weights()
    arm_w = np.array([sum(x for n, x in w.items() if n in DEFS) for w in W])
    return dict(label=label, probe=bone, far_vertices=int(is_far.sum()), far_moved_over_1mm=int((mv[is_far] > 1).sum()), far_max_mm=round(float(mv[is_far].max()), 1),
                far_with_arm_weight=int((is_far & (arm_w > 1e-4)).sum()), far_arm_weight_max=round(float(arm_w[is_far].max()), 4),
                vertices_with_arm_weight=int((arm_w > 1e-4).sum()))


if MODE == "dump":
    json.dump(weights(), open(OUT, "w"))
    print("DUMPED")
else:
    R = {"file": os.path.basename(bpy.data.filepath), "as_built_ik": probe("as built"), "as_built_fk": probe("as built", "fk_forearm.L", rot=(0.9, 0, 0))}
    if len(args) > 2:
        set_weights(json.load(open(args[2])))
        R["swapped_ik"] = probe("with the other rig's weights")
        R["swapped_fk"] = probe("with the other rig's weights", "fk_forearm.L", rot=(0.9, 0, 0))
    json.dump(R, open(OUT, "w"), indent=1)
    print("PROBED", json.dumps(R)[:600])
