# What it is: the same method with the joint rings switched off, to tell the ring's effect from the core's
# (issue #7356). A test switch only; it must never be shipped or change anything else.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ring_heat


def compute_weights(mesh_obj, arm_obj, options=None):
    return ring_heat.compute_weights(mesh_obj, arm_obj, dict(options or {}, ring=False))
