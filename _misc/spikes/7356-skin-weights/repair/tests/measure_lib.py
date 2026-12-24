# Issue #7356: posed position of two weight sets at a 90 degree bend. Read-only helper.
import math
import numpy as np
from mathutils import Matrix
from common import deform_names

# ------------------------------------------------ posed position at a 90 degree bend

JOINTS = {
    "biped_light": ["DEF-forearm.L", "DEF-shin.L", "DEF-upper_arm.L", "DEF-thigh.L", "DEF-spine.006"],
    "biped_heavy": ["DEF-forearm.L", "DEF-shin.L", "DEF-upper_arm.L", "DEF-thigh.L", "DEF-spine.006"],
    "hand_realistic": ["DEF-f_index.01.L", "DEF-f_index.02.L", "DEF-thumb.02.L", "DEF-f_middle.02.L"],
    "quad_dog": ["DEF-front_shin.L", "DEF-shin.L", "DEF-front_thigh.L", "DEF-thigh.L"],
    "head_stylized": ["DEF-jaw", "DEF-head", "DEF-spine.006"],
}


def joint_list(subject, arm):
    have = [n for n in JOINTS[subject] if n in arm.data.bones]
    if have:
        return have
    # Name lists differ per rig: take the deform bones that carry the most others.
    bones = sorted(arm.data.bones, key=lambda b: -len(b.children_recursive))
    return [b.name for b in bones if b.parent and b.children_recursive][:5]


def bend(points, W, arm, joint):
    names = deform_names(arm)
    b = arm.data.bones[joint]
    moving = [names.index(x.name) for x in [b] + list(b.children_recursive) if x.name in names]
    head = np.array((arm.matrix_world @ b.head_local)[:])
    axis = (arm.matrix_world.to_3x3() @ b.matrix_local.to_3x3().col[0]).normalized()
    R = np.array(Matrix.Rotation(math.pi / 2, 3, axis))
    total = W.sum(1)
    share = np.where(total > 0, W[:, moving].sum(1) / np.where(total > 0, total, 1), 0)
    return points + share[:, None] * ((points - head) @ R.T + head - points)


def posed_diff(points, Wa, Wb, arm, joints):
    """Largest and mean distance between the two posed shapes, in percent of the character's size."""
    size = float(np.ptp(points, axis=0).max())
    worst, means = 0.0, []
    for j in joints:
        d = np.linalg.norm(bend(points, Wa, arm, j) - bend(points, Wb, arm, j), axis=1)
        worst = max(worst, float(d.max()))
        means.append(float(d.mean()))
    return [round(100 * worst / size, 4), round(100 * float(np.mean(means)) / size, 5)]


