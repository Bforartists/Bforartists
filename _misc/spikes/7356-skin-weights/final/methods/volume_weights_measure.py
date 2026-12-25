# What it is: "With Volume Weights" with radii = "measure" (issue #7356): the joint rings are measured again on every
#   run, whatever the bones say. For rigs whose builder wrote its own envelope radii, or that were rescaled.
# Must never: differ from volume_weights in anything else. It cannot keep a ring dragged by hand.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import volume_weights


def compute_weights(mesh_obj, arm_obj, options=None):
    return volume_weights.compute_weights(mesh_obj, arm_obj, dict(dict(options or {}), radii="measure"))
