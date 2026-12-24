# SPDX-License-Identifier: GPL-2.0-or-later
"""A 3D rig (arms, legs, spine) built with the add-on in RV_ADDON, posed at random with IK 1, 0, 0.4; matrices written unrounded; saved for the link test.  run.sh - my/hide_build.py -- <tag>"""
import sys, os, json; sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["RV_ADDON"])
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
from mathutils import Vector
import bfa_rigging
from bfa_rigging import build
tag = sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True)
rng = np.random.default_rng(5)
P = {}
for s, side in ((1, "L"), (-1, "R")):
    P[side] = {k: Vector((s * x, y, z)) for k, (x, y, z) in dict(shoulder=(.19, .01, 1.42), elbow=(.46, .05, 1.38), wrist=(.71, .01, 1.33), hand_tip=(.88, 0, 1.31), hip=(.1, 0, .93), knee=(.12, -.04, .5), ankle=(.13, .02, .09), toe_tip=(.15, -.19, .02)).items()}
rig = None
for part in ("arm", "leg"):
    for side in "LR":
        rep = build.build_part(part, P[side], variant=part, seed=1, **({} if rig is None else dict(armature=rig)))
        rig = bpy.data.objects[rep["armature"]]
out = dict(rest={b.name: [x for r in b.matrix_local for x in r] for b in rig.data.bones}, cons={p.name: [(c.type, c.name) for c in p.constraints] for p in rig.pose.bones}, coll={c.name: c.is_visible for c in rig.data.collections_all},
           drv=sorted((f.data_path, f.driver.expression) for f in rig.animation_data.drivers if not f.data_path.endswith(".hide")), nhide=sum(f.data_path.endswith(".hide") for f in rig.animation_data.drivers))
for ik in (1.0, 0.0, 0.4):
    for trial in range(3):
        for p in rig.pose.bones:
            if p.name.startswith(("fk_", "ik_")) :
                p.rotation_mode = 'XYZ'; p.rotation_euler = rng.uniform(-.4, .4, 3)
                if p.name.startswith("ik_"): p.location = rng.uniform(-.1, .1, 3)
            if "ik" in p.keys(): p["ik"] = ik
        rig.update_tag(); bpy.context.view_layer.update()
        out["pose%g_%d" % (ik, trial)] = {p.name: [x for r in p.matrix for x in r] for p in rig.pose.bones}
    out["shown%g" % ik] = sorted(p.name for p in rig.pose.bones if not p.hide and {"FK", "IK"} & {c.name for c in p.bone.collections})
json.dump(out, open(os.path.join(R, "results", "hide_%s.json" % tag), "w"))
for p in rig.pose.bones:
    if "ik" in p.keys(): p["ik"] = 1.0
if tag == "new":
    print("RES collections of ik_hand.L", [c.name for c in rig.data.bones["ik_hand.L"].collections], "fk_hand.L", [c.name for c in rig.data.bones["fk_hand.L"].collections], [(c.name, c.is_visible, c.parent and c.parent.name) for c in rig.data.collections_all])
col = bpy.data.collections.new("CH"); bpy.context.scene.collection.children.link(col); col.objects.link(rig)
for c in rig.users_collection:
    if c != col: c.objects.unlink(rig)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(R, "results", "rig_%s.blend" % tag))
