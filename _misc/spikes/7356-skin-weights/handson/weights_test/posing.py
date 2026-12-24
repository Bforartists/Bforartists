# Weights Test (issue #7356): the bench's test poses on a plain deform skeleton.
# Must never: pose a control rig (its controls would fight the pose), or change rest bones.
import bpy
import numpy as np
from mathutils import Matrix

from . import common as C

# button label -> the bench pose names whose moves are added together
BUTTONS = {
    "biped": [("Elbow 90", ["elbow90"]), ("Knee 90", ["knee90"]), ("Fist", ["fingers90"]),
              ("Twist", ["spine_twist90"]), ("Arms Up", ["arm_up90", "arm_up90 R"]), ("Hip 90", ["hip90"]),
              ("Crouch", ["stress_crouch"]), ("Kick", ["stress_kick"])],
    "hand": [("Fist", ["stress_fist"]), ("Fingers", ["fingers90"]), ("One Finger", ["only_middle"]),
             ("Alternate", ["stress_alternate"]), ("Wrist 90", ["wrist90"])],
    "quad": [("Elbow", ["front_knee90"]), ("Knee", ["rear_knee90"]), ("Neck", ["neck_down90"]),
             ("Tail", ["tail_up90"]), ("Sit", ["stress_sit"]), ("Run", ["stress_run"])],
    "wing": [("Wing Up", ["wing_up90"]), ("Elbow", ["wing_elbow90"]), ("Fold", ["stress_fold"])],
}


def kind_of(arm):
    names = {b.name for b in arm.data.bones}
    for kind, need in (("wing", "DEF-wing.01.L"), ("quad", "DEF-front_thigh.L"), ("biped", "DEF-thigh.L"),
                       ("hand", "DEF-f_index.01.L")):
        if need in names:
            return kind
    return None


def buttons(arm):
    """The pose buttons that move something on this skeleton (a biped may have no fingers)."""
    kind = kind_of(arm)
    if kind is None:
        return []
    have = {b.name for b in arm.data.bones}
    poses = C.bench()["poses"].poses_for(kind)
    return [(label, names) for label, names in BUTTONS[kind]
            if any(have & set(op[1]) for n in names for op in poses[n.removesuffix(" R")])]


def is_control_rig(arm):
    return any(pb.constraints for pb in arm.pose.bones) or bool(
        arm.data.animation_data and arm.data.animation_data.drivers)


def bone_list(arm):
    """The deform bones in the bench's form, parents first."""
    mw = arm.matrix_world
    deform = [b for b in arm.data.bones if b.use_deform]
    out = []
    for b in sorted(deform, key=lambda b: len(b.parent_recursive)):
        parent = next((p.name for p in b.parent_recursive if p.use_deform), None)
        out.append({"name": b.name, "head": list(mw @ b.head_local), "tail": list(mw @ b.tail_local),
                    "z_axis": list((mw.to_3x3() @ b.matrix_local.to_3x3().col[2]).normalized()), "parent": parent})
    return out


def apply(arm, pose_names):
    """Put the armature into the sum of these bench poses. Returns how many bones were turned."""
    PS = C.bench()["poses"]
    kind = kind_of(arm)
    poses = PS.poses_for(kind)
    ops = []
    for name in pose_names:
        if name.endswith(" R"):          # the bench only lists the left arm; mirror it
            ops += [(what, [n.replace(".L", ".R") for n in bones], to, deg)
                    for what, bones, to, deg in poses[name[:-2]]]
        else:
            ops += poses[name]
    bones = bone_list(arm)
    height = max(b["tail"][2] for b in bones) - min(b["head"][2] for b in bones)
    moves = dict(zip((b["name"] for b in bones), PS.transforms(bones, ops, height / 1.8)))
    a = arm.matrix_world.copy()
    want = {}
    for b in sorted(arm.data.bones, key=lambda b: len(b.parent_recursive)):
        rest = b.matrix_local
        if b.name in moves:
            want[b.name] = a.inverted() @ Matrix(moves[b.name].tolist()) @ a @ rest
        elif b.parent:
            want[b.name] = want[b.parent.name] @ b.parent.matrix_local.inverted() @ rest
        else:
            want[b.name] = rest.copy()
        if b.parent:
            basis = rest.inverted() @ b.parent.matrix_local @ want[b.parent.name].inverted() @ want[b.name]
        else:
            basis = rest.inverted() @ want[b.name]
        arm.pose.bones[b.name].matrix_basis = basis
    arm.data.pose_position = 'POSE'
    return sum(len(op[1]) for op in ops)


class WTEST_OT_pose(bpy.types.Operator):
    bl_idname = "wtest.pose"
    bl_label = "Test Pose"
    bl_options = {'REGISTER', 'UNDO'}

    pose: bpy.props.StringProperty()

    @classmethod
    def description(cls, context, properties):
        return "Put the test skeleton into this test pose. Replaces the current pose"

    def execute(self, context):
        arm = C.target_arm(context)
        if arm is None:
            self.report({'ERROR'}, "Pick an armature")
            return {'CANCELLED'}
        if is_control_rig(arm):
            self.report({'WARNING'}, "This is a control rig: pose it with its own controls")
            return {'CANCELLED'}
        kind = kind_of(arm)
        entry = dict(BUTTONS.get(kind, [])).get(self.pose)
        if entry is None:
            self.report({'WARNING'}, "This skeleton does not use the test bone names: pose it yourself")
            return {'CANCELLED'}
        apply(arm, entry)
        context.view_layer.update()
        return {'FINISHED'}


class WTEST_OT_pose_reset(bpy.types.Operator):
    bl_idname = "wtest.pose_reset"
    bl_label = "Reset Pose"
    bl_description = "Put every bone of the armature back to rest"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        arm = C.target_arm(context)
        if arm is None:
            self.report({'ERROR'}, "Pick an armature")
            return {'CANCELLED'}
        for pb in arm.pose.bones:
            pb.matrix_basis = Matrix()
        context.view_layer.update()
        return {'FINISHED'}


def register():
    bpy.utils.register_class(WTEST_OT_pose)
    bpy.utils.register_class(WTEST_OT_pose_reset)


def unregister():
    bpy.utils.unregister_class(WTEST_OT_pose_reset)
    bpy.utils.unregister_class(WTEST_OT_pose)
