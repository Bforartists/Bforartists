"""Foot roll off (only that option changed): toe deform bone at rest and with FK-Toes turned 30 deg, against the file's rig."""
import bpy, sys, os, math
from mathutils import Quaternion
sys.path.insert(0, os.path.dirname(__file__))
import rv_common as C
C.enable_addon()
meta = C.find_meta()


def state(R, ik):
    P = R.pose.bones
    for pb in P:
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
    P["Properties"]["ik_left_leg"] = float(ik)
    R.update_tag(); bpy.context.view_layer.update()
    rest = P["DEF-Toes.L"].matrix.copy()
    t = P["FK-Toes.L"]
    if t.rotation_mode == 'QUATERNION':
        t.rotation_quaternion = Quaternion((1, 0, 0), math.radians(30))
    else:
        t.rotation_euler = (math.radians(30), 0, 0)
    R.update_tag(); bpy.context.view_layer.update()
    posed = P["DEF-Toes.L"].matrix.copy()
    return rest, posed, R.data.bones["DEF-Toes.L"].matrix_local.copy(), t.rotation_mode, R.data.bones["FK-Toes.L"].matrix_local.copy()


def ang(A, B):
    d = A.to_quaternion().rotation_difference(B.to_quaternion()).angle
    return round(math.degrees(min(d, 2 * math.pi - d)), 3)


out = {}
R = C.find_rig()
a = {ik: state(R, ik) for ik in (0, 1)}
meta.pose.bones["Thigh.L"].cloudrig_component.params.leg.use_foot_roll = False
C.press_generate(meta)
R = C.find_rig()
b = {ik: state(R, ik) for ik in (0, 1)}
for ik in (0, 1):
    out["ik%d" % ik] = {"file_rig_toe_rest_err_deg": ang(a[ik][0], a[ik][2]), "new_rig_toe_rest_err_deg": ang(b[ik][0], b[ik][2]),
                        "toe_posed_file_vs_new_deg": ang(a[ik][1], b[ik][1]),
                        "toe_tail_posed_file_vs_new_mm": round(((a[ik][1] @ __import__('mathutils').Vector((0, R.data.bones['DEF-Toes.L'].length, 0, 1))).to_3d() - (b[ik][1] @ __import__('mathutils').Vector((0, R.data.bones['DEF-Toes.L'].length, 0, 1))).to_3d()).length * 1000, 2),
                        "fk_toes_rest_axes_angle_file_vs_new_deg": ang(a[ik][4], b[ik][4]), "rot_mode": [a[ik][3], b[ik][3]]}
print(out)
C.dump(out, C.args()[0])
