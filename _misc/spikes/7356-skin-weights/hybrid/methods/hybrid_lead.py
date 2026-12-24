# What it is: variant B of hybrid_filter.py (issue #7356, PLAN.md): also keeps every bone the volume gives any weight.
# Must never: differ from hybrid_filter.py in anything else.
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hybrid_filter


def compute_weights(mesh_obj, arm_obj, options=None):
    return hybrid_filter.compute_weights(mesh_obj, arm_obj, options, variant="lead")
