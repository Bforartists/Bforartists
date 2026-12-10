"""Prepare working copies: FK file (ik_fk_switch = 1 on the four IK controls) and IK file (stored state, 0). Saves into rig/. Nothing else is changed."""
import bpy, sys
out = sys.argv[sys.argv.index("--") + 1]
rig = bpy.data.objects["MX RIG BIPED Light"]
for n in ("Ctrl_Hand_IK_Left", "Ctrl_Hand_IK_Right", "Ctrl_Foot_IK_Left", "Ctrl_Foot_IK_Right"):
    print(n, "was", rig.pose.bones[n]["ik_fk_switch"]); rig.pose.bones[n]["ik_fk_switch"] = 1.0
bpy.context.scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=out, check_existing=False, compress=False)
print("SAVED", out)
