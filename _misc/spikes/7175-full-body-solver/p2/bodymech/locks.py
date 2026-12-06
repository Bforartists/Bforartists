import bpy, sys, os
P2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, P2)
from rigio import open_rig, find_armature
a = sys.argv[sys.argv.index("--") + 1:]
open_rig(a[0]); rig = find_armature(); pb = rig.pose.bones
for n in ["torso","hips","chest","neck","head","shoulder.L","upper_arm_fk.L","forearm_fk.L","hand_fk.L","thigh_fk.L","shin_fk.L","foot_fk.L","toe.L","tweak_spine","upper_arm_tweak.L"]:
    p = pb[n]; print("LK %-18s mode %-10s lockrot %s lockloc %s lockscale %s ik_lock_rot %s limits %s" % (n, p.rotation_mode, "".join("x" if v else "." for v in p.lock_rotation), "".join("x" if v else "." for v in p.lock_location), "".join("x" if v else "." for v in p.lock_scale), (p.lock_ik_x, p.lock_ik_y, p.lock_ik_z), [c.type for c in p.constraints]))
