# SPDX-License-Identifier: GPL-2.0-or-later
"""The wizard's test rigs (brief 2.12) as plain armatures that are no assets yet: a copy of each is written to blend/wz_<name>.blend, with the places its joints belong
(armature space) in blend/wz_<name>.json. The truth of the #7324 parts is the joints of their own contract; of the reviewer's rigs, the joints their live tests settled on."""
import os, json
import bpy
from mathutils import Vector
from tcommon import W

# name -> (source blend, template, bone ends of the joints or None for "from the contract")
RIGS = {
    "arm": ("test_part_arm.blend", "arm", None),
    "tail": ("test_part_tail.blend", "tail", None),
    "leg": ("test_part_leg_rigify.blend", "leg", None),
    "hindleg": ("rv_live_dog.blend", "leg", [("DEF-thigh.L", "head"), ("DEF-thigh.L", "tail"), ("DEF-shin.L", "tail"), ("DEF-meta.L", "tail"), ("DEF-toe.L", "tail")]),
    "wing": ("rv_live_wing.blend", "chain", [("DEF-wing_inner.L", "head"), ("DEF-wing_inner.L", "tail"), ("DEF-wing_outer.L", "tail")]),
    "neck": ("rv_live_neck.blend", "chain", [("DEF-neck_01", "head"), ("DEF-neck_01", "tail"), ("DEF-neck_02", "tail"), ("DEF-head", "tail")]),
    "insect": (None, "chain", [("DEF-coxa", "head"), ("DEF-coxa", "tail"), ("DEF-femur", "tail"), ("DEF-tibia", "tail"), ("DEF-tarsus_1", "tail"), ("DEF-tarsus_2", "tail"), ("DEF-claw", "tail")]),
}
INSECT = [(0.0, 0.0, 0.9), (0.25, 0.0, 1.05), (0.6, 0.0, 1.55), (0.95, 0.0, 0.85), (1.12, 0.0, 0.35), (1.38, 0.0, 0.3), (1.5, 0.0, 0.05)]
SEGMENTS = ("coxa", "femur", "tibia", "tarsus_1", "tarsus_2", "claw")


def make_insect():
    """an insect leg: six deform bones in a zigzag (five bends), a control beside each (not on the chain) that the bone copies, a foot target and a root"""
    bpy.ops.wm.read_homefile(use_empty=True)
    arm = bpy.data.armatures.new("Insect Leg")
    ob = bpy.data.objects.new("Insect Leg", arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    P = [Vector(p) for p in INSECT]
    root = arm.edit_bones.new("root")
    root.head, root.tail, root.use_deform = (-0.3, 0, 0.9), (-0.05, 0, 0.9), False
    prev, cprev = root, root
    for i, s in enumerate(SEGMENTS):
        b = arm.edit_bones.new("DEF-" + s)
        b.head, b.tail = P[i], P[i + 1]
        b.parent, b.use_connect = prev, i > 0
        c = arm.edit_bones.new("CTRL-" + s)
        c.head, c.tail = P[i] + Vector((0, 0.12, 0)), P[i + 1] + Vector((0, 0.12, 0))
        c.parent, c.use_deform = cprev, False
        prev, cprev = b, c
    t = arm.edit_bones.new("foot_target")
    t.head, t.tail, t.use_deform = P[-1], P[-1] + Vector((0, 0, -0.1)), False
    t.parent = root
    bpy.ops.object.mode_set(mode='OBJECT')
    for s in SEGMENTS:
        con = ob.pose.bones["DEF-" + s].constraints.new('COPY_ROTATION')
        con.target, con.subtarget = ob, "CTRL-" + s
    return ob


def make(name):
    src, _tpl, ends = RIGS[name]
    if src is None:
        rig = make_insect()
    else:
        bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", src))
        rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE']
        rig = max(rigs, key=lambda o: len(o.data.bones))
    if ends is None:
        c = json.loads(rig["bfa_rigging_part"])
        ends = [(j["bone"], j["end"]) for j in c["variants"][0]["joints"]]
    truth = [list(rig.data.bones[b].head_local if e == "head" else rig.data.bones[b].tail_local) for b, e in ends]
    for k in ("bfa_rigging_part", "bfa_rigging_part_version"):
        if k in rig:
            del rig[k]
    if rig.asset_data is not None:
        rig.asset_clear()
    path = os.path.join(W, "blend", "wz_%s.blend" % name)
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True, copy=True)
    with open(path[:-6] + ".json", "w") as f:
        json.dump(dict(rig=rig.name, truth=truth, template=RIGS[name][1]), f)
    return path


def open_rig(name):
    path = make(name)
    bpy.ops.wm.open_mainfile(filepath=path)
    info = json.load(open(path[:-6] + ".json"))
    rig = bpy.data.objects[info["rig"]]
    bpy.context.view_layer.objects.active = rig
    truth = [Vector(p) for p in info["truth"]]
    return rig, truth, info["template"], len(truth)
