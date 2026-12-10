"""E4: for the start 'HIP-Spine X 20, IK spine, IK legs' (16.55 mm feet in every map variant): how far is each IK foot target from
the real foot (beyond reach?), and what does the rig alone do when TORSO-Spine is lowered 0.05 H. Own code only, no kit."""
import bpy, math, sys, json
import numpy as np
from mathutils import Matrix
out = sys.argv[sys.argv.index("--") + 1]
ob = bpy.data.objects['CLOUD RIG BIPED Light']; pb = ob.pose.bones; vl = bpy.context.view_layer
H = 1.788
def hw(n, tail=False):
    M = np.array(ob.matrix_world); v = pb[n].tail if tail else pb[n].head; return M[:3, :3] @ np.array(v) + M[:3, 3]
def zero():
    for p in pb: p.location = (0, 0, 0); p.rotation_euler = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.scale = (1, 1, 1)
res = {}
for label, sp, ops in (("rest IK legs", 1.0, []), ("HIP-Spine X 20, IK spine, IK legs", 1.0, [("HIP-Spine", 0, 20)]), ("HIP-Spine X 20, FK spine, IK legs", 0.0, [("HIP-Spine", 0, 20)])):
    zero(); pb['Properties']['Spine_ik'] = sp
    for k in ('ik_left_arm', 'ik_right_arm', 'ik_left_leg', 'ik_right_leg'): pb['Properties'][k] = 1.0
    for c, a, d in ops:
        e = [0, 0, 0]; e[a] = math.radians(d); pb[c].rotation_euler = e
    vl.update(); r = {}
    for s in ("L", "R"):
        f = hw("DEF-Foot." + s); t = hw("IK-M-Foot." + s); tc = hw("IK-Foot." + s)
        r[s] = dict(foot_to_IK_Foot_control_mm=float(np.linalg.norm(f - tc) * 1e3), foot_to_IK_M_Foot_mm=float(np.linalg.norm(f - t) * 1e3))
    f0 = {s: hw("DEF-Foot." + s) for s in ("L", "R")}
    pb["TORSO-Spine"].location = (0, 0, 0); vl.update()
    # lower the body: TORSO-Spine local Z is world -Y, local Y is world up (rest axes): move along local Y by -0.05 H
    pb["TORSO-Spine"].location = (0, -0.05 * H, 0); vl.update()
    r["feet_moved_by_rig_alone_mm"] = {s: float(np.linalg.norm(hw("DEF-Foot." + s) - f0[s]) * 1e3) for s in ("L", "R")}
    r["torso_head_moved_mm"] = float(np.linalg.norm(np.array(pb["TORSO-Spine"].location)) * 1e3)
    res[label] = r; print(label, json.dumps(r))
json.dump(res, open(out, "w"), indent=1)
