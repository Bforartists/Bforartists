# What it is: the review's tests expect the ring prototype's names; this maps them onto the merged method (#7356).
# Must never: hold logic of its own.
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "methods"))
import controls, volume_weights


def Session(meshes, arm, options=None):
    return controls.Session(meshes, arm, dict(volume_weights.DEFAULTS, **(options or {})))


compute_weights = volume_weights.compute_weights
