"""Review R3b: why does FK->IK fail on a (nearly) straight elbow? Bforartists headless.
  <program> -b -Y --factory-startup <arm_noscript.blend> --python r3b_straight_probe.py -- <code dir> <out.json>
For FK elbow bends 0, 0.5, 1, 3, 10, 30 deg: after the snap, the elbow angle of the IK chain against FK, the wrist and elbow
position errors, the bend-plane angle between FK and IK, and which branch of the pole rule ran (k length).
"""
import bpy, sys, json, math
from mathutils import Matrix, Vector, Euler
argv = sys.argv[sys.argv.index("--") + 1:]
sys.path.insert(0, argv[0])
import bfa_rig_ops as ops
ops.register()
R = math.radians
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
pb = rig.pose.bones
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='POSE')


def upd():
    rig.update_tag(); bpy.context.view_layer.update()


def reset():
    for p in pb:
        p.location = (0, 0, 0); p.rotation_euler = (0, 0, 0)
    pb["ik_hand.L"]["ik"] = 0.0; pb["ik_hand.L"]["parent"] = 0
    upd()


def straight(bend):
    ua, fa = pb["fk_upper_arm.L"], pb["fk_forearm.L"]
    Rrel = rig.data.bones["fk_upper_arm.L"].matrix_local.to_3x3().inverted() @ rig.data.bones["fk_forearm.L"].matrix_local.to_3x3()
    D = (Rrel @ Vector((0, 1, 0))).rotation_difference(Vector((0, 1, 0))).to_matrix()
    M = (ua.matrix.to_3x3() @ D @ Rrel @ Matrix.Rotation(R(bend), 3, 'X')).to_4x4()
    M.translation = fa.matrix.translation
    fa.matrix = M
    upd()


def ang(a, b):
    return math.degrees(a.angle(b)) if a.length > 1e-9 and b.length > 1e-9 else -1


def plane(sh, el, wr):
    ax = (wr - sh).normalized()
    k = (el - sh) - ax * (el - sh).dot(ax)
    return k, ax


out = {}
for world in ("identity_rotation", "object_turned_90"):
    if world == "object_turned_90":
        rig.matrix_world = Matrix.Translation(rig.matrix_world.translation) @ Matrix.Rotation(R(90), 4, 'Z')
    for bend in (0.0, 0.5, 1.0, 3.0, 10.0, 30.0):
        reset()
        pb["fk_upper_arm.L"].rotation_euler = (R(20), 0, R(10)); upd()
        straight(bend)
        fsh, fel, fwr = pb["fk_upper_arm.L"].head.copy(), pb["fk_forearm.L"].head.copy(), pb["fk_hand.L"].head.copy()
        kf, ax = plane(fsh, fel, fwr)
        fa_m = pb["DEF-forearm.L"].matrix.copy()
        ua_m = pb["DEF-upper_arm.L"].matrix.copy()
        rig.data.bones.active = rig.data.bones["ik_hand.L"]
        with bpy.context.temp_override(object=rig, active_object=rig, active_pose_bone=pb["ik_hand.L"]):
            bpy.ops.bfa_rig.snap_fk_to_ik()
        pole_after = (rig.matrix_world @ pb["ik_arm_pole.L"].head)
        pb["ik_hand.L"]["ik"] = 1.0; upd()
        ish, iel, iwr = pb["ik_upper_arm.L"].head.copy(), pb["ik_forearm.L"].head.copy(), pb["ik_forearm.L"].tail.copy()
        ki, _ = plane(ish, iel, iwr)
        fk_elbow = 180 - ang(fel - fsh, fwr - fel)
        ik_elbow = 180 - ang(iel - ish, iwr - iel)
        q = ua_m.to_quaternion().rotation_difference(pb["DEF-upper_arm.L"].matrix.to_quaternion()).angle
        q2 = fa_m.to_quaternion().rotation_difference(pb["DEF-forearm.L"].matrix.to_quaternion()).angle
        # where the pole ended, measured as the angle about the shoulder-wrist axis against the FK bend direction
        pw = rig.matrix_world.inverted() @ pole_after
        kp = (pw - fsh) - ax * (pw - fsh).dot(ax)
        r = {"fk_k_length_mm": kf.length * 1000, "fallback_branch_ran": kf.length * 1 < 1e-6 or (rig.matrix_world.to_3x3() @ kf).length < 1e-6,
             "fk_elbow_bend_deg": round(180 - (180 - fk_elbow), 4) if fk_elbow >= 0 else None,
             "fk_bend_deg": round(ang(fel - fsh, fwr - fel), 4), "ik_bend_deg": round(ang(iel - ish, iwr - iel), 4),
             "wrist_err_mm": round((iwr - fwr).length * 1000, 4), "elbow_err_mm": round((iel - fel).length * 1000, 4),
             "pole_vs_fk_bend_dir_deg": round(ang(kp, kf), 3), "ik_plane_vs_fk_plane_deg": round(ang(ki, kf), 3),
             "DEF_upper_arm_rot_err_deg": round(math.degrees(q), 4), "DEF_forearm_rot_err_deg": round(math.degrees(q2), 4)}
        out["%s bend %s" % (world, bend)] = r
        print("R3b", world, bend, r)
json.dump(out, open(argv[1], "w"), indent=1)
