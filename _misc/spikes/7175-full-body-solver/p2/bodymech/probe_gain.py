"""Probe: rotate one control by 10 degrees about its local X (and Z) and report how much each deform bone of the spine/legs/arms/neck/head rotates
(angle of the rotation between its rest and posed armature-space orientation) and how far its head moves (in rig units). Pose restored."""
import bpy, sys, os, math
import numpy as np
from mathutils import Quaternion, Matrix
P2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, P2)
from rigio import open_rig, find_armature
a = sys.argv[sys.argv.index("--") + 1:]
open_rig(a[0]); rig = find_armature(); pb = rig.pose.bones; vl = bpy.context.view_layer
for limb in ("upper_arm_parent", "thigh_parent"):
    for s in "LR": pb[limb + "." + s]["IK_FK"] = 1.0
vl.update()
names = ["DEF-spine", "DEF-spine.001", "DEF-spine.002", "DEF-spine.003", "DEF-spine.004", "DEF-spine.006", "DEF-shoulder.L", "DEF-upper_arm.L", "DEF-thigh.L", "DEF-foot.L", "DEF-toe.L"]
rest = {n: np.array(rig.data.bones[n].matrix_local) for n in names}
def ang(n):
    M = np.array(pb[n].matrix); R = M[:3, :3] @ rest[n][:3, :3].T
    return math.degrees(math.acos(max(-1, min(1, (np.trace(R) - 1) / 2))))
def heads(): return {n: np.array(pb[n].head) for n in names}
h0 = heads()
for c in a[1:]:
    for axis in (0, 2):
        pb[c].rotation_mode = 'XYZ'; e = [0, 0, 0]; e[axis] = math.radians(10); pb[c].rotation_euler = e; vl.update()
        h = heads()
        print("GAIN %-16s axis %s -> " % (c, "XYZ"[axis]) + "  ".join("%s %.1fdeg/%.2f" % (n.replace("DEF-", ""), ang(n), np.linalg.norm(h[n] - h0[n])) for n in names), flush=True)
        pb[c].rotation_euler = (0, 0, 0); vl.update()
