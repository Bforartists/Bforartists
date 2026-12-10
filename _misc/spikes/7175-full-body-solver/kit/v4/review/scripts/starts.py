"""Review starts: poses an animator could make with the Rigify light biped's own controls. Written for this review (not the kit's starts).
World axes of this file: X = character's left (+X), -Y = forward (the character faces -Y), Z = up."""
import math
import numpy as np
from mathutils import Vector, Quaternion, Matrix
from rvlib import R, PB, sc, rot, loc, scl, prop, mode_all, zero


def _M(c): return np.array(R.Mw[:3, :3]) @ np.array(PB[c].matrix)[:3, :3]


def rotw(c, axis_w, deg):
    """turn control c by deg about a world axis (through its own head)"""
    R.vl.update(); M = _M(c); M = M / np.linalg.norm(M, axis=0)
    v = M.T @ (np.array(axis_w, float) / np.linalg.norm(axis_w)); rot(c, tuple(v), deg)


def locw(c, vec_w):
    """move control c by a world vector (metres), as grabbing it in the viewport does"""
    R.vl.update(); p = PB[c]; M = np.array(p.matrix); B = np.array(p.matrix_basis); base = M @ np.linalg.inv(B)
    rb = base[:3, :3]; rl = rb if R.bones[c].use_local_location else rb @ R.R3[c].T
    v = np.linalg.inv(np.array(R.Mw[:3, :3])) @ np.array(vec_w, float)
    loc(c, np.linalg.solve(rl, v))


def aa(c): PB[c].rotation_mode = 'AXIS_ANGLE'


def sw(limb, v):
    s = R.limbs[limb]["switch"]; PB[s["bone"]][s["prop"]] = float(v)


def pole_on(limb, on=1):
    e = R.limbs[limb]["ik"]["pole"]["enable"]; cur = PB[e["bone"]][e["prop"]]; PB[e["bone"]][e["prop"]] = type(cur)(on)


FWD = (0, -1, 0); UP = (0, 0, 1); LAT = (1, 0, 0)


def st_rest_fk(): mode_all("fk")
def st_rest_ik(): mode_all("ik")


def st_clean_fk():
    mode_all("fk")
    locw("torso", (0, 0, -0.04)); rotw("upper_arm_fk.L", FWD, 20); rotw("forearm_fk.L", LAT, -30); rotw("thigh_fk.L", LAT, 20); rotw("shin_fk.L", LAT, -25)
    rotw("spine_fk.002", LAT, 8); rotw("neck", LAT, 5); rotw("upper_arm_fk.R", FWD, -15)


def st_clean_ik():
    mode_all("ik")
    locw("torso", (0, 0, -0.08)); locw("foot_ik.L", (0, -0.10, 0)); locw("hand_ik.L", (0, -0.15, 0.10)); locw("hand_ik.R", (0, -0.05, 0.05))


def st_A_fk_mixed():
    """FK limbs; body control moved and turned; FK controls moved AND turned; an unlisted body control turned; Euler head past 180"""
    mode_all("fk")
    locw("torso", (0.03, -0.04, -0.06)); rotw("torso", UP, 35); rotw("torso", LAT, 12)
    rotw("hips", LAT, -10)
    locw("spine_fk.001", (0, -0.02, 0.025)); rotw("spine_fk.001", LAT, 15); rotw("spine_fk.003", UP, 20)
    locw("neck", (0.01, 0, 0)); rot("head", "Z", 190); rot("head", "X", 20)
    rot("shoulder.L", "Z", 15); locw("shoulder.L", (0, 0, 0.02))
    rotw("upper_arm_fk.L", FWD, 50); rotw("upper_arm_fk.L", LAT, 30); locw("upper_arm_fk.L", (0.02, 0, 0.015))
    rotw("forearm_fk.L", LAT, 60); rot("hand_fk.L", "Y", 45); rotw("hand_fk.L", LAT, 20)
    rotw("upper_arm_fk.R", FWD, -40); rotw("forearm_fk.R", UP, 40); locw("forearm_fk.R", (0, -0.02, 0))
    rotw("thigh_fk.L", LAT, 35); rotw("shin_fk.L", LAT, -50); rotw("foot_fk.L", LAT, 15)
    rotw("thigh_fk.R", LAT, -15); rotw("thigh_fk.R", UP, 10); rotw("shin_fk.R", LAT, -20); rotw("toe_fk.R", LAT, 20); rot("foot_fk.R", "Y", 20)


def st_B_ik_mixed():
    """IK limbs; crouch with the body control moved and turned; chest and hips controls turned; IK hands and feet moved and turned; arm pole on"""
    mode_all("ik")
    locw("torso", (0.02, 0.03, -0.12)); rotw("torso", UP, -40); rotw("torso", FWD, 10)
    rot("chest", "X", 15); rot("chest", "Z", -10); rotw("hips", LAT, 10); rotw("spine_fk.002", LAT, 12); rot("head", "Y", 25)
    locw("foot_ik.L", (0, -0.12, 0.05)); rotw("foot_ik.L", LAT, 25)
    locw("foot_ik.R", (0.03, 0.05, 0)); rotw("foot_ik.R", UP, 30)
    locw("hand_ik.L", (0.10, -0.25, 0.30)); rotw("hand_ik.L", FWD, 60)
    locw("hand_ik.R", (-0.05, -0.20, -0.10)); rotw("hand_ik.R", LAT, -40)
    pole_on("arm_L"); locw("upper_arm_ik_target.L", (0, 0.10, 0))


def st_C_inbetween():
    """B plus in-between switch values, FK posed differently from IK"""
    st_B_ik_mixed()
    rotw("upper_arm_fk.L", LAT, 40); rotw("forearm_fk.L", LAT, 50); rotw("thigh_fk.R", LAT, 30); rotw("shin_fk.R", LAT, -30)
    sw("arm_L", 0.5); sw("leg_R", 0.3)


def st_D_scaled_fk():
    """FK; scale on the body control, non-uniform scale on a parent of written controls, lengths scaled"""
    mode_all("fk")
    scl("torso", (1.1, 1.1, 1.1))
    scl("upper_arm_fk.L", (1.3, 1.0, 0.8)); rotw("upper_arm_fk.L", FWD, 30); rotw("forearm_fk.L", LAT, -45)
    scl("thigh_fk.R", (1.0, 1.15, 1.0)); rotw("thigh_fk.R", LAT, 15); rotw("shin_fk.R", LAT, -30)
    scl("spine_fk.001", (1.2, 1.2, 1.2)); scl("hand_fk.R", (1.5, 1.5, 1.5)); scl("head", (1.0, 1.3, 1.0))


def st_D2_scaled_ik():
    mode_all("ik")
    scl("torso", (0.9, 0.9, 0.9)); locw("torso", (0, 0, -0.05)); scl("foot_ik.L", (1.3, 1.3, 1.3)); scl("hand_ik.R", (1.0, 1.4, 1.0)); locw("hand_ik.R", (0, -0.15, 0.15))


def st_E_turns():
    """FK; turns past 180 and 360 deg written into the channels; axis-angle on a written control"""
    mode_all("fk")
    rot("torso", (0, 0, 1), 400)                    # quaternion channel past 360 (w < 0)
    rot("head", "Z", 380); rot("head", "X", -200)
    rot("shoulder.R", "Y", 270)
    aa("upper_arm_fk.L"); rot("upper_arm_fk.L", "X", 250)
    aa("forearm_fk.R"); rot("forearm_fk.R", "X", 40)
    rot("spine_fk.003", (0, 1, 0), 200)


def st_F_ik_turn_crouch():
    mode_all("ik")
    rotw("torso", UP, 90); locw("torso", (0, 0, -0.15)); rotw("hips", UP, -20)


STATIC = dict(rest_fk=st_rest_fk, rest_ik=st_rest_ik, clean_fk=st_clean_fk, clean_ik=st_clean_ik, A_fk_mixed=st_A_fk_mixed, B_ik_mixed=st_B_ik_mixed,
              C_inbetween=st_C_inbetween, D_scaled_fk=st_D_scaled_fk, D2_scaled_ik=st_D2_scaled_ik, E_turns=st_E_turns, F_ik_turn_crouch=st_F_ik_turn_crouch)
CLEAN = ("rest_fk", "rest_ik", "clean_fk", "clean_ik")


def apply_static(name):
    R.clear_animation(); zero(); sc.frame_set(1); STATIC[name](); R.vl.update()


# ---------------- keyed starts ----------------
KF = (1, 9, 17, 25, 33)
FRAMES = list(range(1, 38))


def _key(c, frame):
    p = PB[c]; rp = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(p.rotation_mode, "rotation_euler")
    for dp in ("location", rp, "scale"): p.keyframe_insert(data_path=dp, frame=frame, group=c)


def _keyprop(b, k, frame): PB[b].keyframe_insert(data_path='["%s"]' % k, frame=frame, group=b)


def k_euler_spin():
    mode_all("fk")
    for i, f in enumerate(KF):
        sc.frame_set(f)
        PB["head"].rotation_euler = (math.radians(10 * i), 0, math.radians(150 * i))
        PB["shoulder.L"].rotation_euler = (0, math.radians(120 * i), math.radians(5 * i))
        PB["torso"].location = (0.01 * i, 0, -0.01 * i)
        PB["torso"].rotation_quaternion = Quaternion((0, 0, 1), math.radians(8 * i))
        PB["upper_arm_fk.L"].rotation_quaternion = Quaternion((1, 0, 0), math.radians(15 * i))
        for c in ("head", "shoulder.L", "torso", "upper_arm_fk.L"): _key(c, f)
    return [17, 21, 13]


def k_quat_spin():
    mode_all("ik")
    ax = Vector((0.3, 0.5, 0.81)).normalized()
    for i, f in enumerate(KF):
        sc.frame_set(f)
        PB["torso"].rotation_quaternion = Quaternion((0, 1, 0), math.radians(120 * i))     # torso Y is its own long axis here; a spin past 360 at the end
        PB["torso"].location = (0, 0.0, -0.02 * i)
        PB["foot_ik.L"].location = (0, 0.03 * i, 0.0)
        PB["hand_ik.R"].rotation_quaternion = Quaternion(ax, math.radians(100 * i))
        PB["hand_ik.R"].location = (0.0, 0.02 * i, 0.03 * i)
        for c in ("torso", "foot_ik.L", "hand_ik.R"): _key(c, f)
    return [17, 25, 21]


def k_axis_angle():
    mode_all("fk")
    aa("upper_arm_fk.L"); aa("forearm_fk.L")
    for i, f in enumerate(KF):
        sc.frame_set(f)
        PB["upper_arm_fk.L"].rotation_axis_angle = (math.radians(120 * i), 1, 0, 0)
        PB["forearm_fk.L"].rotation_axis_angle = (math.radians(20 * i), 1, 0, 0)
        PB["torso"].location = (0, 0, -0.01 * i)
        for c in ("upper_arm_fk.L", "forearm_fk.L", "torso"): _key(c, f)
    return [17, 21, 25]


def k_mixed_fk():
    mode_all("fk")
    vals = [0, 1, 2, 1.5, 0.5]
    for i, f in enumerate(KF):
        sc.frame_set(f); v = vals[i]
        PB["torso"].rotation_quaternion = Quaternion((0, 1, 0), math.radians(30 * v)); PB["torso"].location = (0.02 * v, 0.0, -0.03 * v)
        PB["spine_fk.001"].location = (0, 0.02 * v, 0.01 * v); PB["spine_fk.001"].rotation_quaternion = Quaternion((1, 0, 0), math.radians(10 * v))
        PB["shoulder.L"].rotation_euler = (math.radians(5 * v), math.radians(100 * v), 0)
        PB["upper_arm_fk.L"].rotation_quaternion = Quaternion((0.2, 0.3, 1), math.radians(40 * v)); PB["upper_arm_fk.L"].location = (0.01 * v, 0, 0)
        PB["forearm_fk.L"].rotation_quaternion = Quaternion((1, 0, 0), math.radians(35 * v)); PB["forearm_fk.L"].scale = (1, 1 + 0.05 * v, 1)
        PB["thigh_fk.R"].rotation_quaternion = Quaternion((1, 0, 0), math.radians(-20 * v)); PB["shin_fk.R"].rotation_quaternion = Quaternion((1, 0, 0), math.radians(30 * v))
        PB["hips"].rotation_quaternion = Quaternion((1, 0, 0), math.radians(8 * v))
        for c in ("torso", "spine_fk.001", "shoulder.L", "upper_arm_fk.L", "forearm_fk.L", "thigh_fk.R", "shin_fk.R", "hips"): _key(c, f)
    return [17, 13, 9]


def k_switch_blend():
    mode_all("ik")
    for i, f in enumerate(KF):
        sc.frame_set(f)
        PB["upper_arm_parent.L"]["IK_FK"] = i / 4.0; _keyprop("upper_arm_parent.L", "IK_FK", f)
        PB["upper_arm_fk.L"].rotation_quaternion = Quaternion((1, 0, 0), math.radians(-30 - 5 * i)); PB["forearm_fk.L"].rotation_quaternion = Quaternion((1, 0, 0), math.radians(40))
        PB["hand_ik.L"].location = (0.05, -0.2, 0.1 + 0.02 * i)
        PB["torso"].rotation_quaternion = Quaternion((0, 1, 0), math.radians(10 * i)); PB["torso"].location = (0, 0, -0.02 * i)
        for c in ("upper_arm_fk.L", "forearm_fk.L", "hand_ik.L", "torso"): _key(c, f)
    return [17, 13]


KEYED = dict(K_euler_spin=k_euler_spin, K_quat_spin=k_quat_spin, K_axis_angle=k_axis_angle, K_mixed_fk=k_mixed_fk, K_switch_blend=k_switch_blend)


def apply_keyed(name):
    R.clear_animation(); zero(); sc.frame_set(1)
    fr = KEYED[name](); R.vl.update(); return fr
