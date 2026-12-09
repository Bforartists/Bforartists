"""Generate the Rigify human, add a rigid stand-in mesh weighted to the deform bones, save to rigs/rigify_human.blend (own file on D:)."""
import bpy, sys, os, addon_utils
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import standin_mesh
addon_utils.enable("rigify", default_set=True, persistent=False)
bpy.ops.object.armature_human_metarig_add()
meta = bpy.data.objects["metarig"]; bpy.context.view_layer.objects.active = meta; meta.select_set(True)
bpy.ops.pose.rigify_generate()
rig = bpy.data.objects["rig"]
bpy.data.objects.remove(meta)
ob, nv, nf, nb = standin_mesh.build_mesh(rig, 3000, rigid=True)
print("rigid mesh", nv, nf, nb)
bpy.ops.wm.save_as_mainfile(filepath="D:/bfa_spikes_work/7171-measure/rigs/rigify_human.blend")
print("saved")
