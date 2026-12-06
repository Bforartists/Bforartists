"""Review 3 (bodymech): own coupling probe. Rotate each trunk control 10 deg about its local X and Z (quaternion), report per deform spine bone
the rotation angle and the head shift (mm scaled with K from argv), and where the control pivots relative to the hips joint. Nothing saved.
Run via kw.py: -- <abs path> <key> <K>"""
import bpy, sys, os, math
import numpy as np
P2 = r"C:\3D_Stuff\bfa_spikes\7175-full-body-solver\p2"; sys.path.insert(0, P2)
from rigio import open_rig, find_armature
a = sys.argv[sys.argv.index("--") + 1:]
key, K = a[0], float(a[1])
open_rig(key); rig = find_armature(); pb = rig.pose.bones; bones = rig.data.bones; vl = bpy.context.view_layer
for limb in ("upper_arm_parent", "thigh_parent"):
    for s in "LR": pb[limb + "." + s]["IK_FK"] = 1.0
vl.update()
names = ["DEF-spine", "DEF-spine.001", "DEF-spine.002", "DEF-spine.003", "DEF-spine.004", "DEF-spine.005", "DEF-spine.006", "DEF-shoulder.L", "DEF-thigh.L"]
rest = {n: np.array(bones[n].matrix_local)[:3, :3] for n in names}
def ang(n):
    R = np.array(pb[n].matrix)[:3, :3] @ rest[n].T
    return math.degrees(math.acos(max(-1, min(1, (np.trace(R) - 1) / 2))))
h0 = {n: np.array(pb[n].head) for n in names}
hj = np.array(bones["DEF-spine"].head_local)
for c in ("torso", "hips", "chest", "neck", "head", "tweak_spine.001", "tweak_spine.002", "tweak_spine.003"):
    print("PIVOT %-16s head %s  distance to hips joint %.1f mm, to spine2 joint %.1f mm" % (c, np.round(np.array(bones[c].head_local), 3),
          np.linalg.norm(np.array(bones[c].head_local) - hj) * K * 1e3, np.linalg.norm(np.array(bones[c].head_local) - np.array(bones["DEF-spine.002"].head_local)) * K * 1e3))
for c in ("torso", "hips", "chest", "neck", "head"):
    p = pb[c]
    for ax in (0, 2):
        q = [math.cos(math.radians(5)), 0, 0, 0]; q[1 + ax] = math.sin(math.radians(5))
        p.rotation_quaternion = q; vl.update()
        print("GAIN %-6s %s: " % (c, "XYZ"[ax]) + "  ".join("%s %.1fdeg/%.0fmm" % (n.replace("DEF-", ""), ang(n), np.linalg.norm(np.array(pb[n].head) - h0[n]) * K * 1e3) for n in names), flush=True)
        p.rotation_quaternion = (1, 0, 0, 0); vl.update()
# stretch from a location residual: move chest / head / hips by 10 mm (scaled) along each axis, bone length changes
L0 = {b.name: bones[b.name].length for b in bones if b.use_deform}
for c in ("hips", "chest", "head", "neck", "torso", "tweak_spine.002"):
    for ax in range(3):
        v = [0, 0, 0]; v[ax] = 0.010 / K; pb[c].location = v; vl.update()
        d = {n: (pb[n].length - L0[n]) * K * 1e3 for n in L0}
        top = sorted(d.items(), key=lambda x: -abs(x[1]))[:3]
        print("SLIDE %-16s 10mm along local %s -> largest deform length changes %s" % (c, "XYZ"[ax], [(n, round(x, 2)) for n, x in top]))
        pb[c].location = (0, 0, 0); vl.update()
