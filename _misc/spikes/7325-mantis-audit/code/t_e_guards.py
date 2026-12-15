# SPDX-License-Identifier: GPL-3.0-or-later
# E (after review): the three guards of the bridge. 1) the name of the new rig is taken -> a free name, the old armature keeps its bones;
# 2) Apply refuses when the armature holds a bone the part does not own; 3) a recipe part into an armature that holds a graph part is refused.
import os, sys, json
W = os.environ["MANTIS_WORK"]
sys.path.insert(0, os.path.join(W, "bridge")); sys.path.insert(0, os.path.join(W, "code")); sys.dont_write_bytecode = True
import bpy
from mathutils import Vector
import mantis_boot
mantis_boot.enable(verbose=False)
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "src", "mesh__biped_light.blend"))
import bfa_rigging
from bfa_rigging import build as B, graphbuild, drop, ops
drop.register(); ops.register()
body = bpy.data.objects["BIPED Light"]
ref = json.load(open(os.path.join(W, "blend", "src", "ref_light.json")))
J = {k: body.matrix_world @ Vector(v) for k, v in ref["L"].items() if v}
lm = {k: J[k] for k in ("shoulder", "elbow", "wrist", "hand_tip")}
R = {}
# 1 name taken: an armature of that name with 3 bones stands there
arm0 = bpy.data.armatures.new("Stand"); o0 = bpy.data.objects.new("BIPED Light Rig", arm0); bpy.context.scene.collection.objects.link(o0)
bpy.context.view_layer.objects.active = o0; bpy.ops.object.mode_set(mode='EDIT')
for i in range(3):
    e = arm0.edit_bones.new("stand%d" % i); e.head = (0, 0, i); e.tail = (0, 0, i + 0.5)
bpy.ops.object.mode_set(mode='OBJECT')
rec = graphbuild.graph_recipe_for({"part": "arm"})
rep = B.build_part(rec, lm, armature=None, side="L", mesh=body, variant="arm", seed=1, mask_radius=0.15, name="BIPED Light Rig")
R["name_taken"] = dict(new_rig=rep["armature"], old_bones_kept=len(bpy.data.objects["BIPED Light Rig"].data.bones))
rig = bpy.data.objects[rep["armature"]]
# 2 a foreign bone, then Apply
bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT')
e = rig.data.edit_bones.new("hand_made"); e.head = (0, 0, 0); e.tail = (0, 0.1, 0)
bpy.ops.object.mode_set(mode='OBJECT')
coll = rig.data.collections_all["Arm.L"]
try:
    B.rebuild_part(rig, coll, lm); R["foreign_bone_apply"] = "NOT refused"
except RuntimeError as ex:
    R["foreign_bone_apply"] = "refused: " + str(ex)[:120]
R["hand_made_kept"] = "hand_made" in rig.data.bones
bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT'); rig.data.edit_bones.remove(rig.data.edit_bones["hand_made"]); bpy.ops.object.mode_set(mode='OBJECT')
# rebuild returns only own deform bones
rr = B.rebuild_part(rig, rig.data.collections_all["Arm.L"], lm)
R["apply_deform_bones"] = rr["deform_bones"]
# 3 recipe part into the graph armature
try:
    B.build_part(B.load_recipe("arm"), lm, armature=rig, side="R", mesh=None, variant="arm", seed=2, name="x"); R["recipe_into_graph"] = "NOT refused"
except RuntimeError as ex:
    R["recipe_into_graph"] = "refused: " + str(ex)[:120]
json.dump(R, open(sys.argv[sys.argv.index("--") + 1], "w"), indent=1)
print("GUARDS", json.dumps(R))
