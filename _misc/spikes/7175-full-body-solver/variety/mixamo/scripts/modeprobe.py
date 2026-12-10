import sys, os
CODE = os.environ["PUPPET_CODE"]
for p in (CODE + "/solver", CODE): sys.path.insert(0, p)
import bpy, puppet as pp
R = pp.Rig(sys.argv[sys.argv.index("--") + 1], os.environ["TEMP"])
print("MODES at load", {ln: R.limb_mode_found(ln) for ln in R.limbs})
rig = bpy.data.objects["MX RIG BIPED Light"]
print("SWITCH", {n: rig.pose.bones[n]["ik_fk_switch"] for n in ("Ctrl_Hand_IK_Left", "Ctrl_Foot_IK_Left")})
R.clear_animation(); R.reset_pose("keep"); R.vl.update()
print("MODES after reset keep", {ln: R.limb_mode_found(ln) for ln in R.limbs})
print("plan keep", sorted(set(it[1] for it in R.plan("keep"))), [it[0] for it in R.plan("keep")][:30])
