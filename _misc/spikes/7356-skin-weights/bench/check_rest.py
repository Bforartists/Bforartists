"""Check of the plain skeletons against the original Rigify rigs at rest (issue #7356). Saves nothing in the rigs.

Per case base: how far the plain bones are from where the original rig's deform bones actually sit
(evaluated pose), how far the original bound mesh sits from its stored shape, and whether the plain
armature, rebuilt in Blender, has the same heads and tails.
"""
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Vector
from benchlib import cases as C, skeleton as SK

out = {}
for name in C.BASES + ["body_male_face"]:
    subject = C.CASES[name][0]
    rig, meshes = SK.open_rig(subject)
    bones, offset = SK.extract(rig, subject, subject.startswith("head") or name == "body_male_face")
    body = max(meshes, key=lambda o: len(o.data.vertices))
    dg = bpy.context.evaluated_depsgraph_get()
    pose = rig.evaluated_get(dg).pose.bones
    mw = rig.matrix_world
    gap = []
    for b in bones:
        ends = [mw @ pose[b["name"]].head - Vector(offset), mw @ pose[b["name"]].tail - Vector(offset)]
        mine = [Vector(b["head"]), Vector(b["tail"])]
        direct = max((ends[0] - mine[0]).length, (ends[1] - mine[1]).length)
        turned = max((ends[0] - mine[1]).length, (ends[1] - mine[0]).length)
        gap.append((min(direct, turned), b["name"]))
    for m in body.modifiers:
        if m.type != 'ARMATURE':
            m.show_viewport = False
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(dg)
    me = ev.to_mesh()
    mesh_gap = None
    if len(me.vertices) == len(body.data.vertices):
        mesh_gap = max((ev.matrix_world @ a.co - body.matrix_world @ b.co).length
                       for a, b in zip(me.vertices, body.data.vertices))
    ev.to_mesh_clear()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    arm = SK.build_armature(bones)
    built = max(max((arm.data.bones[b["name"]].head_local - Vector(b["head"])).length,
                    (arm.data.bones[b["name"]].tail_local - Vector(b["tail"])).length) for b in bones)
    worst = max(gap)
    out[name] = {"deform_bones": len(bones), "bone_gap_max_mm": 1000 * worst[0], "bone_gap_worst": worst[1],
                 "bone_gap_median_mm": 1000 * float(np.median([g for g, _ in gap])),
                 "original_mesh_rest_offset_max_mm": None if mesh_gap is None else 1000 * mesh_gap,
                 "rebuilt_armature_gap_max_mm": 1000 * built}
    print("REST", name, json.dumps(out[name]), flush=True)
with open(sys.argv[sys.argv.index("--") + 1], "w") as f:
    json.dump(out, f, indent=1)
