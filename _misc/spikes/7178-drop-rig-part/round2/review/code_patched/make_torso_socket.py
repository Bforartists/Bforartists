"""blend/torso_socket.blend: the torso stand of round #7179 (spine + left arm, rig description) with the FULL light biped mesh bound to it
(automatic weights from the stand's deform bones), and a socket for the right arm on spine_3. The left arm is kept.
 -- <out blend>"""
import bpy, sys, os, json
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
out = sys.argv[sys.argv.index("--") + 1]
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
old = [o for o in bpy.data.objects if o.type == 'MESH']
for o in old:
    bpy.data.objects.remove(o)
with bpy.data.libraries.load(os.path.join(ROOT, "blend", "mesh__biped_light.blend"), link=False) as (src, dst):
    dst.objects = [n for n in src.objects if n == "BIPED Light"]
body = dst.objects[0]
bpy.context.scene.collection.objects.link(body)
body.matrix_world = rig.matrix_world.copy()          # the rig stands in the body's frame (rig-local = mesh-local)
bpy.context.view_layer.update()
for o in bpy.context.view_layer.objects:
    o.select_set(False)
body.select_set(True); rig.select_set(True)
bpy.context.view_layer.objects.active = rig
with bpy.context.temp_override(active_object=rig, object=rig, selected_objects=[body, rig], selected_editable_objects=[body, rig]):
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
sb = rig.data.bones["spine_3"]
left = Vector(json.load(open(os.path.join(ROOT, "blend", "ref_light.json")))["L"]["shoulder"])
right = Vector((-left.x, left.y, left.z))             # mirrored from the left arm's shoulder
sb["bfa_rig_socket"] = "limb_root"
sb["bfa_rig_socket_side"] = "R"
sb["bfa_rig_socket_offset"] = list(sb.matrix_local.inverted() @ right)
print("TORSO_SOCKET groups", len(body.vertex_groups), "offset", list(sb["bfa_rig_socket_offset"]), "verts", len(body.data.vertices))
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
