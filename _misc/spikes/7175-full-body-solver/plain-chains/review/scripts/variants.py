"""Subject variants made in memory from the tester's subject files (the files are opened read-only and never saved)."""
from rvlib import *

AJ = lambda s: "mixamorig:" + s
FEET = dict(footL=[AJ("LeftFoot"), AJ("LeftToeBase"), AJ("LeftToe_End"), AJ("LeftToe_End") + ".tip"],
            footR=[AJ("RightFoot"), AJ("RightToeBase"), AJ("RightToe_End"), AJ("RightToe_End") + ".tip"])
FEET_ORIENT = [AJ("LeftFoot"), AJ("RightFoot")]
FOOT_JOINTS = FEET["footL"] + FEET["footR"]
LARM = [AJ(n) for n in ("LeftShoulder", "LeftArm", "LeftForeArm", "LeftHand")] + [AJ("LeftHand") + ".tip"]


def set_active(ob):
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)


def prep(variant):
    """apply a variant to the open subject. Returns the factor from 'base armature space' to the variant's armature space."""
    arm = arm_ob(); f = 1.0
    if variant in ("base", "strict"): pass
    elif variant == "eul":
        for pb in arm.pose.bones: pb.rotation_mode = 'XYZ'
    elif variant == "s2": arm.scale = (2, 2, 2)
    elif variant == "s001": arm.scale = (0.01, 0.01, 0.01)
    elif variant == "nuz": arm.scale = (1.0, 1.0, 1.3)
    elif variant == "nux": arm.scale = (1.3, 1.0, 1.0)
    elif variant == "imp":
        # import style (FBX from a cm-based tool): bones 100x longer in armature space, object scale 0.01; the world size stays the same
        mw = [o.matrix_world.copy() for o in mesh_obs()]
        set_active(arm); bpy.ops.object.mode_set(mode='EDIT')
        for eb in arm.data.edit_bones:
            eb.head = eb.head * 100.0; eb.tail = eb.tail * 100.0
        bpy.ops.object.mode_set(mode='OBJECT')
        arm.scale = (0.01, 0.01, 0.01); upd()
        for o, m in zip(mesh_obs(), mw): o.matrix_world = m
        f = 100.0
    else: raise ValueError(variant)
    upd()
    return f


def to_world(R, p_base, f):
    """a point given in the base subject's armature space -> world, for the variant"""
    Mw = np.array(R.ob.matrix_world); return Mw[:3, :3] @ (np.asarray(p_base, float) * f) + Mw[:3, 3]


def world_scale(R):
    return float(np.cbrt(abs(np.linalg.det(np.array(R.ob.matrix_world)[:3, :3]))))
