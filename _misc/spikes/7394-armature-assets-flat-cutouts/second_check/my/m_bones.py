# SPDX-License-Identifier: GPL-2.0-or-later
"""After Build on a flat character: which collections and bones show, and which of them stay behind when the IK hand control moves."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlib import *
T = open_case("chibi")
v = lambda l, i: Vector(list(T["joints"][l].values())[i])
for limb in ("arm.L", "leg.L"):
    st = state(limb[:3], *ray(v(limb, 1).lerp(v(limb, 2), .5), T)); rep, rig = build(st, limb[:3], True, T, limb)
rig = bpy.data.objects["Character Rig"]
say("mode after build", bpy.context.mode)
bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode="POSE")
for c in rig.data.collections_all: say("collection", c.name, "parent", c.parent.name if c.parent else None, "visible", c.is_visible_effectively, "bones", len(c.bones), [b.name for b in c.bones][:14])
vis = [b for b in rig.data.bones if not b.hide and any(c.is_visible_effectively for c in b.collections)]
rest = {b.name: rig.pose.bones[b.name].head.copy() for b in rig.data.bones}; tail = {b.name: rig.pose.bones[b.name].tail.copy() for b in rig.data.bones}
hand = next(b.name for b in rig.data.bones if "ik_hand" in b.name.lower()); pb = rig.pose.bones[hand]; pb.matrix = Matrix.Translation((.03, 0, .12)) @ pb.matrix; bpy.context.view_layer.update()
for b in vis:
    p = rig.pose.bones[b.name]; say("visible bone", b.name, "deform", b.use_deform, "shape", bool(p.custom_shape), "hide_select", b.hide_select, "tail moved %.0f mm" % ((p.tail - tail[b.name]).length * 1000), "len %.3f" % p.length, p.bone.display_type if hasattr(p.bone, "display_type") else "")
say("ik props", {p.name: dict((k, p[k]) for k in p.keys()) for p in rig.pose.bones if p.keys()})
