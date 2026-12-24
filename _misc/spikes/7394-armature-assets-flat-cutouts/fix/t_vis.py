# SPDX-License-Identifier: GPL-2.0-or-later
"""Fix round: an arm and a leg built by the same recipe with the first-round add-on and with this one; everything is written out. -> run_bfa.sh - fix/t_vis.py <name>"""
import sys, os, json
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
name = sys.argv[sys.argv.index("--") + 1]
sys.path.insert(0, os.path.join(W, "baseline_r1") if name == "old" else W)
sys.dont_write_bytecode = True
import bpy
from mathutils import Vector
import bfa_rigging
from bfa_rigging import build
bpy.ops.wm.read_factory_settings(use_empty=True)
P = dict(shoulder=(0.2, 0, 1.4), elbow=(0.45, 0.03, 1.2), wrist=(0.65, 0, 1.0), hand_tip=(0.75, 0, 0.9), hip=(0.1, 0, 0.9), knee=(0.12, -0.03, 0.5), ankle=(0.13, 0, 0.1), toe_tip=(0.13, -0.2, 0.03))
rep = build.build_part("arm", {k: Vector(v) for k, v in P.items()}, variant="arm", seed=1)
rig = bpy.data.objects[rep["armature"]]
build.build_part("leg", {k: Vector(v) for k, v in P.items()}, variant="leg", seed=2, armature=rig)
arm = rig.data
r = lambda m: [round(x, 4) + 0.0 for row in m for x in row]
out = dict(bones={b.name: [r(b.matrix_local), round(b.length, 5), b.parent.name if b.parent else None, sorted(c.name for c in b.collections), b.use_deform] for b in arm.bones},
           constraints={p.name: [[c.type, c.name, getattr(c, "subtarget", ""), round(c.influence, 3)] for c in p.constraints] for p in rig.pose.bones},
           collections={c.name: c.is_visible for c in arm.collections_all},
           hidden=sorted(p.name for p in rig.pose.bones if p.hide),
           drivers=sorted([f.data_path, f.driver.expression, f.driver.type] for f in rig.animation_data.drivers))
poses = {}
for k, v in (("ik", 1.0), ("half", 0.5), ("fk", 0.0)):
    for b in ("ik_hand.L", "ik_foot.L"):
        rig.pose.bones[b]["ik"] = v
        rig.pose.bones[b].location = (0.05, 0.04, 0.02)
    for b in ("fk_upper_arm.L", "fk_thigh.L"):
        rig.pose.bones[b].rotation_euler = (0.3, 0, 0.2)
    rig.update_tag(); bpy.context.view_layer.update()
    poses[k] = {p.name: r(p.matrix) for p in rig.pose.bones}
    poses[k + "_hidden"] = sorted(p.name for p in rig.pose.bones if p.hide)
out["poses"] = poses
json.dump(out, open(os.path.join(W, "results", "vis_%s.json" % name), "w"), indent=1)
print("RES built", name)
