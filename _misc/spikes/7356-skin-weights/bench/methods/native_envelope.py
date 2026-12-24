"""Reference method: today's "With Envelope Weights", wrapped in the bench contract (issue #7356).

Uses the bones' envelope radii as the rig file has them (scaled with the character in size variants).
"""
import native_auto


def compute_weights(mesh_obj, arm_obj, options=None):
    return native_auto.run(mesh_obj, arm_obj, 'ARMATURE_ENVELOPE', "With Envelope Weights")
