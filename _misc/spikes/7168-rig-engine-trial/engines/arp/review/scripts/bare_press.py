"""Match to Rig after a reference edit with no Bone.select stand-in and no viewport override. -- <armature> <ref bone> <out>"""
import bpy, os, importlib.util
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("rv", os.path.join(here, "rv_common.py"))
rv = importlib.util.module_from_spec(spec); spec.loader.exec_module(rv)
A = rv.argv(); rig = bpy.data.objects[A[0]]; RB = A[1]
rv.enable_arp()
h0 = {b.name: (rig.matrix_world @ b.head_local).copy() for b in rig.data.bones if b.use_deform}
vl = bpy.context.view_layer
for o in vl.objects: o.select_set(False)
rig.select_set(True); vl.objects.active = rig
res = {"has_Bone_select": hasattr(bpy.types.Bone, "select")}
bpy.ops.object.mode_set(mode='EDIT')
b = rig.data.edit_bones[RB]; d = (b.tail - b.head) * 0.1
kids = b.children_recursive; old = {k.name: (k.head.copy(), k.tail.copy()) for k in kids}
b.tail = b.tail + d
for k in kids:
    k.head = old[k.name][0] + d; k.tail = old[k.name][1] + d
bpy.ops.object.mode_set(mode='OBJECT')
try:
    res["press"] = str(bpy.ops.arp.match_to_rig())
except Exception as e:
    res["press"] = repr(e)[-300:]
bpy.context.preferences.edit.use_global_undo = True
if bpy.context.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
h1 = {b.name: (rig.matrix_world @ b.head_local) for b in rig.data.bones if b.use_deform}
res["rest_joint_move_mm_max"] = round(max((h1[k] - h0[k]).length for k in h0 if k in h1) * 1000, 2)
rv.dump(res, A[2])
print("BARE", res)
