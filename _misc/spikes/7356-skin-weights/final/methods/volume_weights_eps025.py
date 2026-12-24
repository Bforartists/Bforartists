# What it is: second bench variant of "With Volume Weights" (issue #7356): the same method with wall_eps = 0.25.
# Must never: differ from volume_weights in anything else.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import volume_weights


def compute_weights(mesh_obj, arm_obj, options=None):
    return volume_weights.compute_weights(mesh_obj, arm_obj, dict(dict(options or {}), wall_eps=0.25))
