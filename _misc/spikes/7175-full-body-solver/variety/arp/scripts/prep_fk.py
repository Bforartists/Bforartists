"""VAR: prepare the working copy: the four limb switches (ik_fk_switch on c_hand_ik.l/.r, c_foot_ik.l/.r) from 0.0 (IK, as the file was generated) to 1.0 (FK). Nothing else is changed. Saves to rig/arp_light_fk.blend."""
import bpy, sys, json
A = sys.argv[sys.argv.index("--") + 1:]
ob = bpy.data.objects["ARP RIG BIPED Light"]; log = []
bpy.context.view_layer.update()
def mesh_sig():
    dg = bpy.context.evaluated_depsgraph_get(); m = bpy.data.objects["ARP BIPED Light"].evaluated_get(dg); return [tuple(v.co) for v in m.data.vertices]
a = mesh_sig()
for b in ("c_hand_ik.l", "c_hand_ik.r", "c_foot_ik.l", "c_foot_ik.r"):
    log.append((b, ob.pose.bones[b]["ik_fk_switch"], 1.0)); ob.pose.bones[b]["ik_fk_switch"] = 1.0
bpy.context.view_layer.update(); b_ = mesh_sig()
import numpy as np
print("MESH_CHANGE_mm", float(np.abs(np.array(a) - np.array(b_)).max() * 1e3), log)
bpy.context.scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=A[0], copy=False)
