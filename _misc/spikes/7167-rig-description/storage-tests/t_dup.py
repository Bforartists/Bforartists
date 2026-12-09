# Duplicate test, with diagnostics
import bpy, json, sys
argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[0]
res = {}
arm = bpy.data.armatures.new("T")
ob = bpy.data.objects.new("T", arm)
bpy.context.scene.collection.objects.link(ob)
bpy.context.view_layer.objects.active = ob
ob.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
for n, h, t in [("a", (0, 0, 0), (0, 0, 1)), ("b", (0, 0, 1), (0, 0, 2))]:
    eb = arm.edit_bones.new(n); eb.head, eb.tail = h, t
arm.edit_bones["b"].parent = arm.edit_bones["a"]
bpy.ops.object.mode_set(mode='POSE')
for b in arm.bones:
    b["bfa_id"] = "id_" + b.name
    ob.pose.bones[b.name]["bfa_id"] = "id_" + b.name
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.armature.select_all(action='DESELECT')
eb = arm.edit_bones["b"]
eb.select = True; eb.select_head = True; eb.select_tail = True
arm.edit_bones.active = eb
res["selected_before"] = [e.name for e in arm.edit_bones if e.select]
res["op"] = list(bpy.ops.armature.duplicate())
res["names_in_edit"] = [e.name for e in arm.edit_bones]
bpy.ops.object.mode_set(mode='OBJECT')
res["bones"] = {b.name: {"bone": b.get("bfa_id"), "pose": ob.pose.bones[b.name].get("bfa_id")} for b in arm.bones}
# Join: two armatures with the same ids
arm2 = arm.copy(); ob2 = bpy.data.objects.new("T2", arm2)
bpy.context.scene.collection.objects.link(ob2)
for o in bpy.context.scene.objects: o.select_set(True)
bpy.context.view_layer.objects.active = ob
res["join_op"] = list(bpy.ops.object.join())
res["after_join"] = {b.name: {"bone": b.get("bfa_id"), "pose": ob.pose.bones[b.name].get("bfa_id")} for b in ob.data.bones}
with open(OUT, "w") as f:
    json.dump(res, f, indent=1)
