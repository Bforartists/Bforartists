"""keyed starts for t_keyed.py and the diagnosis scripts (own code)"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *

KF = [1, 11, 21, 31, 41]; FR = list(range(1, 42))
OBL = Vector((0.3, 0.5, 0.81)).normalized()


def up_axis(c):
    """index of the local axis of control c that points most along world up (rest)"""
    M = np.array(ob.data.bones[c].matrix_local)[:3, :3]; return int(np.argmax(np.abs(UP @ M)))


def key_series(c, kind, axis, angles, frames=KF, interp=None):
    """key control c at frames with the angles (deg). kind: euler (channel typed), quat, axis (axis-angle) about axis (index or vector)"""
    p = PB[c]
    if kind == "quat": p.rotation_mode = 'QUATERNION'
    if kind == "axis": p.rotation_mode = 'AXIS_ANGLE'
    base_e = list(p.rotation_euler)
    for f, a in zip(frames, angles):
        if kind == "euler":
            e = list(base_e); e[axis] += math.radians(a); p.rotation_euler = e
        else:
            v = Vector([1.0 if i == axis else 0.0 for i in range(3)]) if isinstance(axis, int) else Vector(axis)
            if kind == "quat": p.rotation_quaternion = Quaternion(v, math.radians(a))
            else: p.rotation_axis_angle = (math.radians(a), *v)
        key_ctl(c, f, "rot")


def build(case):
    """returns nothing; leaves the rig at frame 1 with the animation of the case"""
    zero()
    if case.startswith("euler_fk"):          # arm windmill, head turning, body turning around, all Euler XYZ (the rig's own mode)
        set_limbs(1, 1)
        key_series("c_arm_fk.r", "euler", 0, [0, 125, 245, 365, 485])      # not 120/240: a relative turn of exactly 180 deg at a sampled frame is a dual-quaternion skinning singularity (see REVIEW)
        key_series("c_head.x", "euler", 1, [0, 40, 80, 120, 160])
        key_series(BODY, "euler", 1, [0, 120, 240, 360, 480])
    elif case.startswith("euler_ik"):        # IK: body turning around with both feet targets turning about up, hand target twisting
        set_limbs(0, 0)
        key_series(BODY, "euler", 1, [150, 190, 230, 270, 310])
        for s in "lr": key_series("c_foot_ik." + s, "euler", up_axis("c_foot_ik." + s), [150, 190, 230, 270, 310])
        key_series("c_hand_ik.r", "euler", 1, [0, 125, 245, 365, 485])
    elif case.startswith("quat"):            # the same arm windmill and a head turn, controls switched to quaternion in memory, oblique axis
        set_limbs(1, 1)
        key_series("c_arm_fk.r", "quat", OBL, [0, 125, 245, 365, 485])
        key_series("c_head.x", "quat", OBL, [0, 40, 80, 120, 160])
        key_series(BODY, "quat", 1, [0, 120, 240, 360, 480])
    elif case.startswith("axis"):
        set_limbs(1, 1)
        key_series("c_arm_fk.r", "axis", OBL, [0, 125, 245, 365, 485])
        key_series("c_head.x", "axis", OBL, [0, 40, 80, 120, 160])
        key_series(BODY, "axis", 1, [0, 120, 240, 360, 480])
    elif case.startswith("partial"):         # controls keyed on some channels only
        set_limbs(1, 1)
        for f, a in zip(KF, [0, 30, 0, -30, 0]):
            p = PB["c_spine_02.x"]; e = list(p.rotation_euler); e[2] = math.radians(a); p.rotation_euler = e; key_ctl("c_spine_02.x", f, "rot", index=2)
            p = PB["c_head.x"]; e = list(p.rotation_euler); e[0] = math.radians(a * 0.5); p.rotation_euler = e; key_ctl("c_head.x", f, "rot", index=0)
            p = PB["c_root.x"]; p.location = (0, a * 0.001, 0); key_ctl("c_root.x", f, "location", index=1)
            p = PB["c_arm_fk.r"]; e = list(p.rotation_euler); e[0] = math.radians(200 + 2 * a); p.rotation_euler = e; key_ctl("c_arm_fk.r", f, "rot", index=0)
    elif case.startswith("combo"):           # dirty static parts (location moved, body turned and tilted, legs IK) plus a keyed FK arm windmill and a keyed spine
        set_limbs(1, 0)
        loc_world("c_spine_02.x", 0.03 * FWD); loc_world("c_root.x", 0.02 * LAT); rot(BODY, 1, 35); rot(BODY, 0, 10)
        loc_world("c_foot_ik.l", 0.06 * H * FWD); loc_world(BODY, -0.03 * H * UP)
        key_series("c_arm_fk.r", "euler", 0, [0, 125, 245, 365, 485])
        key_series("c_spine_01.x", "euler", 0, [0, 15, 0, -15, 0])
    elif case.startswith("nla"):             # the Euler FK animation pushed into an NLA strip, no active action
        build("euler_fk"); ad = ob.animation_data; act = ad.action
        tr = ad.nla_tracks.new(); st = tr.strips.new(act.name, 1, act); ad.action = None
    if case.endswith("_lin"): set_interp('LINEAR')
    if case.endswith("_const"): set_interp('CONSTANT')
    sc.frame_set(1); upd()


